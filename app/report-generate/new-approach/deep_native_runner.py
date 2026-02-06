"""
Deep-native runner (Scheme A: generic agent baseline).

This runner is intentionally different from `deep_agent_runner.py`:
  - The Deep Agent does its own planning (TODOs) and routes work to subagents via Deep Agents' native `task` tool.
  - We only provide small, atomic project tools (context + controlled python execution + user-data inspection).
  - Filesystem access is scoped to a single experiment directory via FilesystemBackend(root_dir=task_dir).

Outputs remain evaluation-compatible under:
  new-approach/experiments/task_YYYYMMDD_HHMMSS/
    - context.json   (must include at least main_task/subtasks/codes)
    - code_output/final_report.md
"""

from __future__ import annotations

import inspect
import json
import os
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

from agents.logger_utils import get_agent_logger
from agents.user_data_inspect import UserDataInspectAgent


class DeepNativeRunner:
    def __init__(
        self,
        *,
        model_name: Optional[str] = None,
        log_file: str = "deep_native.log",
    ) -> None:
        self.model_name = model_name or os.getenv("DEEP_AGENT_MODEL", "gpt-5")
        self.log_file = log_file
        self.log_path: Optional[str] = None
        self.trace_path: Optional[str] = None
        self.trace_text_path: Optional[str] = None
        self._trace_seq: int = 0
        self._subagent_stack: List[Dict[str, Any]] = []
        self.logger = None

    def log(self, msg: str, level: str = "info") -> None:
        print(msg)
        if self.log_path:
            if self.logger is None:
                self.logger = get_agent_logger(
                    "DeepNativeRunner",
                    os.path.dirname(self.log_path),
                    os.path.basename(self.log_path),
                )
            getattr(self.logger, level)(msg)

    def _trace(self, event: str, payload: Dict[str, Any]) -> None:
        """
        Append a structured trace event into task_dir/log/deep_native_trace.jsonl.

        Intended for debugging Deep Agents behavior:
          - which subagents were invoked (via `task` tool calls)
          - which tools were called and with what args
          - what plan (subtasks / todos) was produced
        """
        if not self.trace_path:
            return
        self._trace_seq += 1
        record = {
            "seq": self._trace_seq,
            "ts": time.time(),
            "ts_iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
            "event": event,
            **(payload or {}),
        }
        try:
            with open(self.trace_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        except Exception:
            # Never let tracing break the pipeline.
            pass

    def _trace_text(self, line: str) -> None:
        """
        Append a human-readable trace line into task_dir/log/deep_native_trace.txt.
        """
        if not self.trace_text_path:
            return
        try:
            with open(self.trace_text_path, "a", encoding="utf-8") as f:
                f.write(line.rstrip() + "\n")
        except Exception:
            pass

    def _truncate(self, obj: Any, *, max_chars: int = 2000) -> str:
        s = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, default=str)
        if len(s) <= max_chars:
            return s
        return s[: max_chars - 12] + "...(truncated)"

    def _message_to_dict(self, msg: Any) -> Dict[str, Any]:
        """
        Convert a LangChain/LangGraph message (or dict-like) into a JSON-serializable dict.
        """
        if isinstance(msg, dict):
            msg_type = msg.get("type") or msg.get("role") or "unknown"
            name = msg.get("name")
            content = msg.get("content")
            tool_calls = msg.get("tool_calls")
            tool_call_id = msg.get("tool_call_id")
        else:
            msg_type = getattr(msg, "type", None) or "unknown"
            name = getattr(msg, "name", None)
            content = getattr(msg, "content", None)
            tool_calls = getattr(msg, "tool_calls", None)
            tool_call_id = getattr(msg, "tool_call_id", None)
            if tool_calls is None:
                additional_kwargs = getattr(msg, "additional_kwargs", None)
                if isinstance(additional_kwargs, dict):
                    tool_calls = additional_kwargs.get("tool_calls")

        def _tool_call_to_dict(tc: Any) -> Dict[str, Any]:
            if isinstance(tc, dict):
                return tc
            if hasattr(tc, "model_dump"):
                try:
                    return tc.model_dump()
                except Exception:
                    pass
            out: Dict[str, Any] = {}
            for k in ("name", "args", "id", "type"):
                if hasattr(tc, k):
                    out[k] = getattr(tc, k)
            if out:
                return out
            return {"repr": repr(tc)}

        tool_calls_list = None
        if tool_calls is not None:
            try:
                tool_calls_list = [_tool_call_to_dict(tc) for tc in list(tool_calls)]
            except Exception:
                tool_calls_list = [{"repr": repr(tool_calls)}]

        return {
            "type": msg_type,
            "name": name,
            "tool_call_id": tool_call_id,
            "content": self._truncate(content, max_chars=20000) if content is not None else None,
            "tool_calls": tool_calls_list,
        }

    def _extract_messages(self, state_or_result: Any) -> Optional[List[Any]]:
        if isinstance(state_or_result, dict):
            msgs = state_or_result.get("messages")
            if isinstance(msgs, list):
                return msgs
        if hasattr(state_or_result, "messages"):
            msgs = getattr(state_or_result, "messages")
            if isinstance(msgs, list):
                return msgs
        return None

    def _trace_tool_calls_from_message_dict(self, msg_d: Dict[str, Any]) -> None:
        tool_calls = msg_d.get("tool_calls") or []
        if not isinstance(tool_calls, list):
            return
        actor = msg_d.get("name") or msg_d.get("type")
        current_subagent = self._subagent_stack[-1].get("subagent") if self._subagent_stack else None

        for tc in tool_calls:
            if not isinstance(tc, dict):
                continue
            tool_name = tc.get("name") or tc.get("tool") or tc.get("function", {}).get("name")
            call_id = tc.get("id") or tc.get("tool_call_id") or tc.get("function", {}).get("id")
            raw_args = tc.get("args") or tc.get("arguments") or tc.get("function", {}).get("arguments")
            args: Any = raw_args
            if isinstance(raw_args, str):
                try:
                    args = json.loads(raw_args)
                except Exception:
                    args = raw_args
            self._trace("tool_call", {"from": actor, "subagent": current_subagent, "tool": tool_name, "call_id": call_id, "args": args})
            self._trace_text(
                f"[TOOL_CALL] subagent={current_subagent or '-'} from={actor} tool={tool_name} args={self._truncate(args, max_chars=600)}"
            )

            if tool_name == "task":
                subagent_name = None
                if isinstance(args, dict):
                    for key in ("subagent", "name", "agent", "assistant", "sub_agent"):
                        if key in args and isinstance(args.get(key), str):
                            subagent_name = args.get(key)
                            break
                if call_id:
                    self._subagent_stack.append({"tool_call_id": call_id, "subagent": subagent_name})
                else:
                    self._subagent_stack.append({"tool_call_id": None, "subagent": subagent_name})
                self._trace("subagent_start", {"from": actor, "subagent": subagent_name, "call_id": call_id, "args": args})
                self._trace_text(f"[SUBAGENT_START] {subagent_name or 'unknown'} call_id={call_id} args={self._truncate(args, max_chars=600)}")
            elif tool_name == "write_todos":
                todos = args.get("todos") if isinstance(args, dict) else None
                self._trace("plan_write_todos", {"from": actor, "todos": todos})
                self._trace_text(f"[PLAN] write_todos={self._truncate(todos, max_chars=1200)}")
                if isinstance(todos, list):
                    for i, t in enumerate(todos, start=1):
                        self._trace_text(f"[TODO {i}] {self._truncate(t, max_chars=800)}")
            elif tool_name == "read_todos":
                self._trace("plan_read_todos", {"from": actor})

    def _trace_messages(self, messages: List[Any]) -> None:
        for msg in messages:
            msg_d = self._message_to_dict(msg)
            current_subagent = self._subagent_stack[-1].get("subagent") if self._subagent_stack else None
            msg_d_with_subagent = dict(msg_d)
            msg_d_with_subagent["subagent"] = current_subagent
            self._trace("message", msg_d_with_subagent)
            if msg_d.get("type") == "tool":
                tool_call_id = msg_d.get("tool_call_id")
                self._trace(
                    "tool_result",
                    {"subagent": current_subagent, "tool": msg_d.get("name"), "tool_call_id": tool_call_id, "content": msg_d.get("content")},
                )
                self._trace_text(
                    f"[TOOL_RESULT] subagent={current_subagent or '-'} tool={msg_d.get('name')} tool_call_id={tool_call_id} content={self._truncate(msg_d.get('content'), max_chars=600)}"
                )
                # If we're returning from a `task(...)` call, close the stack frame.
                if tool_call_id and self._subagent_stack and self._subagent_stack[-1].get("tool_call_id") == tool_call_id:
                    ended = self._subagent_stack.pop()
                    self._trace("subagent_end", {"subagent": ended.get("subagent"), "call_id": tool_call_id})
                    self._trace_text(f"[SUBAGENT_END] {ended.get('subagent') or 'unknown'} call_id={tool_call_id}")
                elif msg_d.get("name") == "task" and self._subagent_stack:
                    ended = self._subagent_stack.pop()
                    self._trace("subagent_end", {"subagent": ended.get("subagent"), "call_id": ended.get("tool_call_id")})
                    self._trace_text(f"[SUBAGENT_END] {ended.get('subagent') or 'unknown'} call_id={ended.get('tool_call_id')}")
            self._trace_tool_calls_from_message_dict(msg_d)

    def _invoke_with_trace(self, agent: Any, prompt: str) -> Any:
        self._trace("invoke_start", {"prompt": self._truncate(prompt, max_chars=8000)})
        # Prefer streaming so we can see step-by-step tool/subagent calls.
        if hasattr(agent, "stream"):
            try:
                last_len = 0
                final_state = None
                stream_fn = getattr(agent, "stream")
                try:
                    iterator = stream_fn({"messages": [{"role": "user", "content": prompt}]}, stream_mode="values")
                except TypeError:
                    iterator = stream_fn({"messages": [{"role": "user", "content": prompt}]})
                for state in iterator:
                    final_state = state
                    msgs = self._extract_messages(state)
                    if msgs and len(msgs) > last_len:
                        self._trace_messages(msgs[last_len:])
                        last_len = len(msgs)
                self._trace("invoke_end", {"mode": "stream"})
                if final_state is not None:
                    return final_state
                self._trace("stream_empty", {})
            except Exception as e:
                self._trace("stream_error", {"error": str(e)})

        result = self._invoke(agent, prompt)
        msgs = self._extract_messages(result)
        if msgs:
            self._trace_messages(msgs)
        self._trace("invoke_end", {"mode": "invoke", "result_type": str(type(result))})
        return result

    def _experiments_dir(self) -> str:
        return os.path.abspath(os.path.join(os.path.dirname(__file__), "experiments"))

    def _make_task_dir(self) -> str:
        base_dir = self._experiments_dir()
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        task_dir = os.path.join(base_dir, f"task_{timestamp}")
        os.makedirs(os.path.join(task_dir, "data"), exist_ok=True)
        os.makedirs(os.path.join(task_dir, "code"), exist_ok=True)
        os.makedirs(os.path.join(task_dir, "code_output"), exist_ok=True)
        os.makedirs(os.path.join(task_dir, "log"), exist_ok=True)
        return os.path.abspath(task_dir)

    def _ensure_task_dir(self, task_dir: str) -> str:
        abs_task_dir = os.path.abspath(task_dir)
        experiments_dir = self._experiments_dir()
        if not (abs_task_dir == experiments_dir or abs_task_dir.startswith(experiments_dir + os.sep)):
            raise ValueError(f"task_dir must be under experiments/: {abs_task_dir}")
        os.makedirs(os.path.join(abs_task_dir, "data"), exist_ok=True)
        os.makedirs(os.path.join(abs_task_dir, "code"), exist_ok=True)
        os.makedirs(os.path.join(abs_task_dir, "code_output"), exist_ok=True)
        os.makedirs(os.path.join(abs_task_dir, "log"), exist_ok=True)
        return abs_task_dir

    def _context_path(self, task_dir: str) -> str:
        return os.path.join(task_dir, "context.json")

    def _load_context(self, task_dir: str) -> Dict[str, Any]:
        path = self._context_path(task_dir)
        if not os.path.exists(path):
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_context(self, context: Dict[str, Any], task_dir: str) -> None:
        with open(self._context_path(task_dir), "w", encoding="utf-8") as f:
            json.dump(context, f, indent=2, ensure_ascii=False)
        self.log(f"Context saved to {self._context_path(task_dir)}")

    def _resolve_in_task_dir(self, task_dir: str, path: str) -> str:
        """
        Accept either:
          - OS-absolute paths under task_dir, or
          - "virtual" deepagents paths like "/code/foo.py" (relative to task_dir).
        """
        abs_task = os.path.abspath(task_dir)
        if os.path.isabs(path):
            if path == abs_task or path.startswith(abs_task + os.sep):
                abs_path = os.path.abspath(path)
            else:
                # Treat as deepagents virtual path.
                abs_path = os.path.abspath(os.path.join(abs_task, path.lstrip(os.sep)))
        else:
            abs_path = os.path.abspath(os.path.join(abs_task, path))
        if abs_path != abs_task and not abs_path.startswith(abs_task + os.sep):
            raise ValueError(f"Path escapes task_dir: {path}")
        return abs_path

    def _run_python_file(self, task_dir: str, script_path: str, *, timeout_sec: int) -> Dict[str, Any]:
        abs_task = os.path.abspath(task_dir)
        abs_script = self._resolve_in_task_dir(abs_task, script_path)
        if not os.path.exists(abs_script):
            return {"status": "error", "error": f"Script not found: {abs_script}"}
        self.log(f"Running script: {abs_script}")
        result = subprocess.run(
            [sys.executable, abs_script],
            cwd=abs_task,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        return {
            "status": "ok" if result.returncode == 0 else "error",
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "script_path": abs_script,
        }

    def _run_python_code(self, task_dir: str, code: str, *, timeout_sec: int) -> Dict[str, Any]:
        abs_task = os.path.abspath(task_dir)
        tmp_path = os.path.join(abs_task, "_tmp_script.py")
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(code)
        try:
            return self._run_python_file(abs_task, tmp_path, timeout_sec=timeout_sec)
        finally:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    def _ensure_deep_deps(self) -> Dict[str, Any]:
        try:
            from dotenv import load_dotenv  # type: ignore
            from deepagents import create_deep_agent  # type: ignore
            from deepagents.backends import FilesystemBackend  # type: ignore
            from langchain_core.tools import tool  # type: ignore
            from langchain_openai import ChatOpenAI  # type: ignore
        except Exception as e:
            raise ImportError(
                "Deep agent dependencies are not installed. "
                "Activate your conda env (e.g., `conda activate climate-agent`) and install: "
                "`pip install -r app/report-generate/new-approach/requirements.deep_agent.txt`."
            ) from e
        return {
            "load_dotenv": load_dotenv,
            "create_deep_agent": create_deep_agent,
            "FilesystemBackend": FilesystemBackend,
            "tool": tool,
            "ChatOpenAI": ChatOpenAI,
        }

    def _create_deep_agent(
        self,
        *,
        create_deep_agent: Any,
        model: Any,
        tools: list,
        system_prompt: str,
        backend: Any,
        subagents: Optional[List[Dict[str, Any]]] = None,
    ) -> Any:
        """
        Handle minor API differences across deepagents versions.
        """
        sig = inspect.signature(create_deep_agent)
        args = []
        kwargs: Dict[str, Any] = {}

        if "model" in sig.parameters:
            kwargs["model"] = model
        else:
            args.append(model)

        if "tools" in sig.parameters:
            kwargs["tools"] = tools
        else:
            args.append(tools)

        if "system_prompt" in sig.parameters:
            kwargs["system_prompt"] = system_prompt
        elif "instructions" in sig.parameters:
            kwargs["instructions"] = system_prompt

        if subagents is not None and "subagents" in sig.parameters:
            kwargs["subagents"] = subagents

        if "backend" in sig.parameters:
            kwargs["backend"] = backend
        elif "state_backend" in sig.parameters:
            kwargs["state_backend"] = backend

        if "include_default_tools" in sig.parameters:
            kwargs.setdefault("include_default_tools", True)

        return create_deep_agent(*args, **kwargs)

    def _invoke(self, agent: Any, prompt: str) -> Any:
        """
        Invoke the deep agent. Prefer the standard LangGraph message schema.
        """
        try:
            return agent.invoke({"messages": [{"role": "user", "content": prompt}]})
        except Exception:
            try:
                return agent.invoke({"input": prompt})
            except Exception:
                return agent.invoke(prompt)

    def run(
        self,
        main_task: str,
        *,
        task_dir: Optional[str] = None,
        no_context: bool = False,
    ) -> Optional[str]:
        # 1) Choose/create task dir + logging.
        if task_dir is None:
            task_dir = self._make_task_dir()
            self.log_path = os.path.join(task_dir, "log", self.log_file)
            self.trace_path = os.path.join(task_dir, "log", "deep_native_trace.jsonl")
            self.trace_text_path = os.path.join(task_dir, "log", "deep_native_trace.txt")
            with open(self.log_path, "w", encoding="utf-8") as f:
                f.write(f"Deep native runner started at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            self.log(f"Created task directory: {task_dir}")
            self._trace("run_start", {"task_dir": task_dir, "model": self.model_name, "main_task": self._truncate(main_task, max_chars=4000)})
            self._trace_text(f"[RUN_START] task_dir={task_dir} model={self.model_name}")
        else:
            task_dir = self._ensure_task_dir(task_dir)
            self.log_path = os.path.join(task_dir, "log", self.log_file)
            self.trace_path = os.path.join(task_dir, "log", "deep_native_trace.jsonl")
            self.trace_text_path = os.path.join(task_dir, "log", "deep_native_trace.txt")
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(f"Deep native runner resumed at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            self.log(f"Resuming in task directory: {task_dir}")
            self._trace("run_resume", {"task_dir": task_dir, "model": self.model_name})
            self._trace_text(f"[RUN_RESUME] task_dir={task_dir} model={self.model_name}")

        self.log(f"Trace files: {self.trace_path} | {self.trace_text_path}")
        self._subagent_stack = []

        # 2) Initialize minimal evaluation contract in context.json.
        context = self._load_context(task_dir) or {}
        context.setdefault("subtasks", [])
        context.setdefault("codes", {})
        context.setdefault("results", {})
        context["main_task"] = main_task
        context["no_context"] = bool(no_context)
        self._save_context(context, task_dir)
        self._trace("context_init", {"context_path": self._context_path(task_dir), "no_context": bool(no_context)})

        # 3) Deep Agent (scoped FS backend).
        deps = self._ensure_deep_deps()
        deps["load_dotenv"]()
        create_deep_agent = deps["create_deep_agent"]
        FilesystemBackend = deps["FilesystemBackend"]
        tool = deps["tool"]
        ChatOpenAI = deps["ChatOpenAI"]

        backend = FilesystemBackend(root_dir=task_dir)
        model = ChatOpenAI(model=self.model_name, temperature=0)

        expected_task_dir = task_dir

        def _require_task_dir(arg_task_dir: str) -> str:
            abs_arg = self._ensure_task_dir(arg_task_dir)
            if abs_arg != expected_task_dir:
                raise ValueError(f"Tool task_dir mismatch. Expected: {expected_task_dir} Got: {abs_arg}")
            return abs_arg

        def _deep_merge(base: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
            for k, v in patch.items():
                if isinstance(v, dict) and isinstance(base.get(k), dict):
                    _deep_merge(base[k], v)  # type: ignore[index]
                else:
                    base[k] = v
            return base

        @tool
        def init_task_dir(task_dir: str, main_task: str, no_context: bool = False) -> Dict[str, Any]:
            """Create the task folder structure and write an initial context.json."""
            self._trace("tool_start", {"tool": "init_task_dir", "task_dir": task_dir, "no_context": bool(no_context)})
            td = _require_task_dir(task_dir)
            os.makedirs(os.path.join(td, "data"), exist_ok=True)
            os.makedirs(os.path.join(td, "code"), exist_ok=True)
            os.makedirs(os.path.join(td, "code_output"), exist_ok=True)
            os.makedirs(os.path.join(td, "log"), exist_ok=True)
            ctx = self._load_context(td) or {}
            ctx.setdefault("subtasks", [])
            ctx.setdefault("codes", {})
            ctx.setdefault("results", {})
            ctx["main_task"] = main_task
            ctx["no_context"] = bool(no_context)
            self._save_context(ctx, td)
            out = {"status": "ok", "task_dir": td, "context_path": self._context_path(td)}
            self._trace("tool_end", {"tool": "init_task_dir", "output": out})
            self._trace_text(f"[TOOL] init_task_dir ok task_dir={td}")
            return out

        @tool
        def inspect_user_data(task_dir: str) -> Dict[str, Any]:
            """Inspect experiments/user_provided_data and write summaries to code_output/."""
            self._trace("tool_start", {"tool": "inspect_user_data", "task_dir": task_dir})
            td = _require_task_dir(task_dir)
            user_data_dir = os.path.join(self._experiments_dir(), "user_provided_data")
            agent = UserDataInspectAgent(
                user_data_dir=user_data_dir,
                output_dir=os.path.join(td, "code_output"),
            )
            summary = agent.inspect()
            ctx = self._load_context(td) or {}
            ctx["user_data_summary"] = summary.get("summary")
            ctx["user_data_summary_paths"] = {"markdown": summary.get("markdown"), "json": summary.get("json")}
            self._save_context(ctx, td)
            out = {"status": "ok", "user_data_summary_paths": ctx.get("user_data_summary_paths")}
            self._trace("tool_end", {"tool": "inspect_user_data", "output": out})
            self._trace_text(f"[TOOL] inspect_user_data ok paths={self._truncate(out.get('user_data_summary_paths'), max_chars=300)}")
            return out

        @tool
        def context_patch(task_dir: str, patch: Dict[str, Any]) -> Dict[str, Any]:
            """Merge a patch dict into context.json (deep-merge dictionaries, replace other values)."""
            self._trace("tool_start", {"tool": "context_patch", "task_dir": task_dir, "patch": patch})
            td = _require_task_dir(task_dir)
            ctx = self._load_context(td) or {}
            ctx.setdefault("subtasks", [])
            ctx.setdefault("codes", {})
            ctx.setdefault("results", {})
            ctx.setdefault("main_task", main_task)
            ctx.setdefault("no_context", False)
            _deep_merge(ctx, patch or {})
            self._save_context(ctx, td)
            if isinstance(patch, dict) and "subtasks" in patch:
                subtasks = patch.get("subtasks")
                self._trace("plan_subtasks", {"task_dir": td, "subtasks": subtasks})
                if isinstance(subtasks, list):
                    self._trace_text(f"[PLAN] subtasks_count={len(subtasks)}")
                    for i, st in enumerate(subtasks, start=1):
                        self._trace_text(f"[PLAN_TASK {i}] {self._truncate(st, max_chars=1200)}")
                else:
                    self._trace_text(f"[PLAN] subtasks={self._truncate(subtasks, max_chars=2000)}")
            out = {"status": "ok", "context_path": self._context_path(td)}
            self._trace("tool_end", {"tool": "context_patch", "output": out})
            return out

        @tool
        def register_code(task_dir: str, subtask_idx: int, path: str) -> Dict[str, Any]:
            """Register a Python file path into context.json['codes'][str(subtask_idx)]."""
            self._trace("tool_start", {"tool": "register_code", "task_dir": task_dir, "subtask_idx": int(subtask_idx), "path": path})
            td = _require_task_dir(task_dir)
            abs_path = self._resolve_in_task_dir(td, path)
            ctx = self._load_context(td) or {}
            ctx.setdefault("codes", {})[str(int(subtask_idx))] = abs_path
            self._save_context(ctx, td)
            out = {"status": "ok", "subtask_idx": int(subtask_idx), "code_path": abs_path}
            self._trace("tool_end", {"tool": "register_code", "output": out})
            self._trace_text(f"[TOOL] register_code idx={int(subtask_idx)} path={abs_path}")
            return out

        @tool
        def register_result(task_dir: str, subtask_idx: int, result: str) -> Dict[str, Any]:
            """Register a result/summary string into context.json['results'][str(subtask_idx)]."""
            self._trace("tool_start", {"tool": "register_result", "task_dir": task_dir, "subtask_idx": int(subtask_idx), "result_preview": self._truncate(result, max_chars=400)})
            td = _require_task_dir(task_dir)
            ctx = self._load_context(td) or {}
            ctx.setdefault("results", {})[str(int(subtask_idx))] = result
            self._save_context(ctx, td)
            out = {"status": "ok", "subtask_idx": int(subtask_idx)}
            self._trace("tool_end", {"tool": "register_result", "output": out})
            return out

        @tool
        def python_run(
            task_dir: str,
            *,
            path: Optional[str] = None,
            code: Optional[str] = None,
            timeout_sec: int = 6000,
        ) -> Dict[str, Any]:
            """
            Run Python either from an existing script path (under task_dir) or from a code string.
            Returns {returncode, stdout, stderr}.
            """
            self._trace(
                "tool_start",
                {
                    "tool": "python_run",
                    "task_dir": task_dir,
                    "path": path,
                    "has_code": code is not None,
                    "timeout_sec": int(timeout_sec),
                },
            )
            td = _require_task_dir(task_dir)
            if (path is None) == (code is None):
                out = {"status": "error", "error": "Provide exactly one of: path or code."}
                self._trace("tool_end", {"tool": "python_run", "output": out})
                return out
            if path is not None:
                out = self._run_python_file(td, path, timeout_sec=int(timeout_sec))
                self._trace("tool_end", {"tool": "python_run", "output": out})
                self._trace_text(f"[PYTHON_RUN] path={path} rc={out.get('returncode')} status={out.get('status')}")
                return out
            out = self._run_python_code(td, code or "", timeout_sec=int(timeout_sec))
            self._trace("tool_end", {"tool": "python_run", "output": out})
            self._trace_text(f"[PYTHON_RUN] code_len={len(code or '')} rc={out.get('returncode')} status={out.get('status')}")
            return out

        @tool
        def validate_contract(task_dir: str) -> Dict[str, Any]:
            """Validate that required outputs exist (context keys + final_report.md)."""
            self._trace("tool_start", {"tool": "validate_contract", "task_dir": task_dir})
            td = _require_task_dir(task_dir)
            ctx = self._load_context(td) or {}
            issues: List[str] = []
            for key in ("main_task", "subtasks", "codes"):
                if key not in ctx:
                    issues.append(f"Missing context key: {key}")
            final_report = os.path.join(td, "code_output", "final_report.md")
            if not os.path.exists(final_report) or os.path.getsize(final_report) == 0:
                issues.append("Missing or empty: code_output/final_report.md")
            # Basic sanity for registered code paths (optional, do not fail hard).
            codes = ctx.get("codes") if isinstance(ctx.get("codes"), dict) else {}
            for k, p in (codes or {}).items():
                if not isinstance(p, str):
                    issues.append(f"context.codes[{k}] is not a string path.")
                    continue
                try:
                    abs_p = self._resolve_in_task_dir(td, p)
                except Exception as e:
                    issues.append(f"context.codes[{k}] invalid path: {e}")
                    continue
                if not os.path.exists(abs_p):
                    issues.append(f"context.codes[{k}] file missing: {abs_p}")
            out = {
                "ok": len(issues) == 0,
                "issues": issues,
                "final_report_path": final_report if os.path.exists(final_report) else None,
            }
            self._trace("tool_end", {"tool": "validate_contract", "output": out})
            self._trace_text(f"[CONTRACT] ok={out.get('ok')} issues={out.get('issues')}")
            return out

        @tool
        def get_cds_datasets() -> Dict[str, Any]:
            """Return the curated CDS dataset list from agents/cds_datasets.json."""
            self._trace("tool_start", {"tool": "get_cds_datasets"})
            datasets_path = os.path.join(os.path.dirname(__file__), "agents", "cds_datasets.json")
            try:
                with open(datasets_path, "r", encoding="utf-8") as f:
                    datasets = json.load(f)
                out = {"status": "ok", "datasets": datasets}
                self._trace("tool_end", {"tool": "get_cds_datasets", "output": {"status": "ok", "num_datasets": len(datasets)}})
                return out
            except Exception as e:
                out = {"status": "error", "error": str(e)}
                self._trace("tool_end", {"tool": "get_cds_datasets", "output": out})
                return out

        def _infer_idx0(td: str, subtask_obj: Any) -> int:
            """
            Infer a 0-based subtask index for context['codes']/['results'] keys.

            Supports:
              - subtask['idx'] (0-based)
              - subtask['subtask_idx'] (assume 1-based unless 0)
              - fallback: append after the max existing numeric key
            """
            if isinstance(subtask_obj, dict):
                if "idx" in subtask_obj:
                    return int(subtask_obj["idx"])
                if "subtask_idx" in subtask_obj:
                    raw = int(subtask_obj["subtask_idx"])
                    return raw if raw == 0 else max(0, raw - 1)

            ctx = self._load_context(td) or {}
            codes = ctx.get("codes") if isinstance(ctx.get("codes"), dict) else {}
            numeric_keys = []
            for k in (codes or {}).keys():
                try:
                    numeric_keys.append(int(k))
                except Exception:
                    continue
            return (max(numeric_keys) + 1) if numeric_keys else 0

        def _subtask_text(subtask_obj: Any) -> str:
            if isinstance(subtask_obj, dict):
                for key in ("description", "goal", "subtask", "title"):
                    val = subtask_obj.get(key)
                    if isinstance(val, str) and val.strip():
                        return val.strip()
                try:
                    return json.dumps(subtask_obj, ensure_ascii=False)
                except Exception:
                    return str(subtask_obj)
            return str(subtask_obj)

        @tool
        def run_download_ecmwf(task_dir: str, subtask: Dict[str, Any], attempt: int) -> Dict[str, Any]:
            """
            Download ECMWF S2S data for a subtask (wrapper).

            Note: This uses the existing `ECMWFDownloadAgent` implementation (LLM-backed) to generate
            one or more candidate scripts, then executes them in a controlled way.
            """
            self._trace("tool_start", {"tool": "run_download_ecmwf", "task_dir": task_dir, "attempt": int(attempt), "subtask": subtask})
            td = _require_task_dir(task_dir)
            idx0 = _infer_idx0(td, subtask)
            desc = _subtask_text(subtask)
            try:
                from agents.ecmwf_download import ECMWFDownloadAgent  # type: ignore
            except Exception as e:
                out = {
                    "status": "error",
                    "error": (
                        f"Failed to import ECMWFDownloadAgent: {e}. "
                        "If you need ECMWF tools, install missing deps (commonly `selenium`). "
                        "Alternatively, write a manual download script and run it with python_run."
                    ),
                }
                self._trace("tool_end", {"tool": "run_download_ecmwf", "output": out})
                return out

            agent = ECMWFDownloadAgent(output_dir=os.path.join(td, "data"), token_usage_tracker=None)
            result = agent.run(desc, subtask_idx=idx0 + 1, orchestrator_attempt=int(attempt))
            result_data = result.get("result") or {}
            valid_code_files = result_data.get("valid_code_files")
            valid_code_samples = result_data.get("valid_code_samples")

            if valid_code_files:
                last_err = None
                for code_file, code in zip(valid_code_files, valid_code_samples):
                    exec_out = self._run_python_code(td, code, timeout_sec=6000)
                    if exec_out.get("status") == "ok":
                        ctx = self._load_context(td) or {}
                        ctx.setdefault("codes", {})[str(idx0)] = code_file
                        ctx.setdefault("results", {})[str(idx0)] = exec_out.get("stdout", "")
                        self._save_context(ctx, td)
                        out = {"status": "ok", "subtask_idx0": idx0, "code_path": code_file, "stdout": exec_out.get("stdout", "")}
                        self._trace("tool_end", {"tool": "run_download_ecmwf", "output": out})
                        self._trace_text(f"[DOWNLOAD_ECMWF] ok idx0={idx0} code_path={code_file}")
                        return out
                    last_err = exec_out.get("stderr") or str(exec_out)

                ctx = self._load_context(td) or {}
                ctx.setdefault("results", {})[str(idx0)] = f"ERROR:\n{last_err}"
                self._save_context(ctx, td)
                out = {"status": "error", "subtask_idx0": idx0, "error": last_err or "Download script failed."}
                self._trace("tool_end", {"tool": "run_download_ecmwf", "output": out})
                return out

            err = result.get("error") or "No valid download code generated."
            ctx = self._load_context(td) or {}
            ctx.setdefault("results", {})[str(idx0)] = f"ERROR:\n{err}"
            self._save_context(ctx, td)
            out = {"status": "error", "subtask_idx0": idx0, "error": err}
            self._trace("tool_end", {"tool": "run_download_ecmwf", "output": out})
            return out

        @tool
        def run_download_cds(task_dir: str, subtask: Dict[str, Any], attempt: int) -> Dict[str, Any]:
            """
            Download CDS data for a subtask (wrapper).

            Uses the existing `CDSAPIDownloadAgent` (LLM-backed) to generate candidate scripts,
            then executes them in a controlled way.
            """
            self._trace("tool_start", {"tool": "run_download_cds", "task_dir": task_dir, "attempt": int(attempt), "subtask": subtask})
            td = _require_task_dir(task_dir)
            idx0 = _infer_idx0(td, subtask)
            desc = _subtask_text(subtask)
            try:
                from agents.cdsapi_download_agent import CDSAPIDownloadAgent  # type: ignore
            except Exception as e:
                out = {"status": "error", "error": f"Failed to import CDSAPIDownloadAgent: {e}"}
                self._trace("tool_end", {"tool": "run_download_cds", "output": out})
                return out

            agent = CDSAPIDownloadAgent(output_dir=os.path.join(td, "data"), token_usage_tracker=None)
            result = agent.run(desc, subtask_idx=idx0 + 1, orchestrator_attempt=int(attempt))
            result_data = result.get("result") or {}
            valid_code_files = result_data.get("valid_code_files")
            valid_code_samples = result_data.get("valid_code_samples")

            if valid_code_files:
                last_err = None
                for code_file, code in zip(valid_code_files, valid_code_samples):
                    exec_out = self._run_python_code(td, code, timeout_sec=6000)
                    if exec_out.get("status") == "ok":
                        ctx = self._load_context(td) or {}
                        ctx.setdefault("codes", {})[str(idx0)] = code_file
                        ctx.setdefault("results", {})[str(idx0)] = exec_out.get("stdout", "")
                        self._save_context(ctx, td)
                        out = {"status": "ok", "subtask_idx0": idx0, "code_path": code_file, "stdout": exec_out.get("stdout", "")}
                        self._trace("tool_end", {"tool": "run_download_cds", "output": out})
                        self._trace_text(f"[DOWNLOAD_CDS] ok idx0={idx0} code_path={code_file}")
                        return out
                    last_err = exec_out.get("stderr") or str(exec_out)

                ctx = self._load_context(td) or {}
                ctx.setdefault("results", {})[str(idx0)] = f"ERROR:\n{last_err}"
                self._save_context(ctx, td)
                out = {"status": "error", "subtask_idx0": idx0, "error": last_err or "Download script failed."}
                self._trace("tool_end", {"tool": "run_download_cds", "output": out})
                return out

            err = result.get("error") or "No valid download code generated."
            ctx = self._load_context(td) or {}
            ctx.setdefault("results", {})[str(idx0)] = f"ERROR:\n{err}"
            self._save_context(ctx, td)
            out = {"status": "error", "subtask_idx0": idx0, "error": err}
            self._trace("tool_end", {"tool": "run_download_cds", "output": out})
            return out

        tools = [
            init_task_dir,
            inspect_user_data,
            context_patch,
            register_code,
            register_result,
            run_download_ecmwf,
            run_download_cds,
            python_run,
            validate_contract,
            get_cds_datasets,
        ]

        system_prompt = (
            "You are a general-purpose deep agent supervising a climate-report workflow.\n"
            "\n"
            "You operate inside a single experiment directory (a scoped filesystem backend).\n"
            "All filesystem tool paths are virtual and MUST start with '/'. For example:\n"
            "  - '/context.json'\n"
            "  - '/data/...'\n"
            "  - '/code/...'\n"
            "  - '/code_output/final_report.md'\n"
            "\n"
            "Hard requirements (evaluation contract):\n"
            "  1) Keep '/context.json' valid JSON containing at least keys: main_task, subtasks, codes.\n"
            "  2) Produce the final report at '/code_output/final_report.md' (non-empty).\n"
            "  3) Put downloaded data files in '/data/'. Put generated scripts in '/code/' (or '/data/' for download scripts).\n"
            "  4) Register key scripts into context.json['codes'] using register_code(subtask_idx=..., path=...).\n"
            "\n"
            "Process guidance:\n"
            "  - Use write_todos/read_todos for planning and progress tracking.\n"
            "  - Use the native `task` tool to delegate to subagents by name when useful.\n"
            "  - Do NOT use any shell/execute tool. Use python_run(...) to execute Python.\n"
            "  - For data acquisition, you may use run_download_cds/run_download_ecmwf when appropriate.\n"
            "  - Start by calling inspect_user_data(task_dir=...) to generate summaries if user data exists.\n"
            "  - Before finishing, call validate_contract(task_dir=...) and fix any issues until ok == true.\n"
        )

        subagents = [
            {
                "name": "planner",
                "description": "Create a structured plan and persist it into context.json and TODOs.",
                "system_prompt": (
                    "You are the Planner subagent.\n"
                    "Goal: turn the main task into a small list of concrete subtasks and persist them to context.json.\n"
                    "\n"
                    "Requirements:\n"
                    "  - Write a JSON-serializable list to context.json['subtasks'].\n"
                    "  - Each subtask should include: idx (0-based int), title, goal, expected_outputs.\n"
                    "  - Keep subtasks minimal and ordered.\n"
                    "\n"
                    "Use context_patch(task_dir=..., patch={...}) to persist subtasks.\n"
                ),
                "tools": [context_patch],
            },
            {
                "name": "downloader",
                "description": "Download required datasets into /data and record scripts/results in context.json.",
                "system_prompt": (
                    "You are the Downloader subagent.\n"
                    "Goal: ensure required input data exists under /data.\n"
                    "\n"
                    "Guidelines:\n"
                    "  - Prefer cdsapi for ERA5. Use get_cds_datasets() if you need dataset names.\n"
                    "  - You may use run_download_cds/run_download_ecmwf as wrappers, or write your own script.\n"
                    "  - Write download scripts under /data or /code and run them with python_run.\n"
                    "  - Save downloaded files into /data.\n"
                    "  - After writing a script, call register_code(subtask_idx=..., path=...).\n"
                    "  - Record a short outcome summary via register_result(subtask_idx=..., result=...).\n"
                ),
                "tools": [
                    run_download_cds,
                    run_download_ecmwf,
                    python_run,
                    register_code,
                    register_result,
                    get_cds_datasets,
                    context_patch,
                ],
            },
            {
                "name": "analyst",
                "description": "Perform analysis/processing; write scripts to /code and outputs to /code_output.",
                "system_prompt": (
                    "You are the Analyst subagent.\n"
                    "Goal: implement analysis code that reads from /data (or user-provided data summaries) and writes outputs to /code_output.\n"
                    "\n"
                    "Guidelines:\n"
                    "  - Write scripts under /code and run them with python_run.\n"
                    "  - Write figures/tables to /code_output and reference them in the final report.\n"
                    "  - Register key scripts and results in context.json via register_code/register_result.\n"
                ),
                "tools": [python_run, register_code, register_result, context_patch],
            },
            {
                "name": "reporter",
                "description": "Generate the final Markdown report at /code_output/final_report.md.",
                "system_prompt": (
                    "You are the Reporter subagent.\n"
                    "Goal: produce a clear, complete Markdown report at /code_output/final_report.md.\n"
                    "\n"
                    "Guidelines:\n"
                    "  - The report must be non-empty and reference any generated figures via relative paths.\n"
                    "  - You may write a Python script under /code to generate the report and plots, then run it with python_run.\n"
                    "  - Call validate_contract(task_dir=...) before handing control back.\n"
                ),
                "tools": [python_run, register_code, register_result, validate_contract, context_patch],
            },
        ]

        agent = self._create_deep_agent(
            create_deep_agent=create_deep_agent,
            model=model,
            tools=tools,
            system_prompt=system_prompt,
            backend=backend,
            subagents=subagents,
        )

        # 4) Let the deep agent drive planning + subagent delegation natively.
        user_prompt = (
            f"Main task:\n{main_task}\n\n"
            f"Task directory (OS path): {task_dir}\n"
            f"Contract reminder:\n"
            f"  - Keep {self._context_path(task_dir)} updated.\n"
            f"  - Final report must be at {os.path.join(task_dir, 'code_output', 'final_report.md')}\n\n"
            "Start now. Use write_todos + task delegation. When done, call validate_contract and ensure ok==true."
        )
        result = self._invoke_with_trace(agent, user_prompt)
        try:
            self.log(f"Deep agent finished. Raw result type: {type(result)}")
        except Exception:
            pass

        final_report = os.path.join(task_dir, "code_output", "final_report.md")
        try:
            final_context = self._load_context(task_dir) or {}
            self._trace(
                "run_end",
                {
                    "final_report_exists": os.path.exists(final_report),
                    "final_report_path": final_report,
                    "num_subtasks": len(final_context.get("subtasks", [])) if isinstance(final_context.get("subtasks"), list) else None,
                    "num_codes": len(final_context.get("codes", {})) if isinstance(final_context.get("codes"), dict) else None,
                },
            )
            self._trace_text(f"[RUN_END] final_report_exists={os.path.exists(final_report)} final_report={final_report}")
            subtasks = final_context.get("subtasks")
            if isinstance(subtasks, list) and subtasks:
                self._trace_text(f"[FINAL_PLAN] subtasks_count={len(subtasks)}")
                for i, st in enumerate(subtasks, start=1):
                    self._trace_text(f"[FINAL_TASK {i}] {self._truncate(st, max_chars=1200)}")
        except Exception:
            pass
        return final_report if os.path.exists(final_report) else None
