"""
Deep supervisor runner (tool-driven) for the new-approach workflow.

This module implements the "minimum-risk" deep-agent integration:
  - A deep supervisor agent orchestrates the workflow by calling a small, explicit tool set.
  - Each tool reuses the existing domain agents (Planning/Download/Programming/Visualization).
  - The filesystem backend is scoped to a single experiment task directory.
  - We do not expose a general shell/execute tool.

Outputs are written under:
  app/report-generate/new-approach/experiments/task_YYYYMMDD_HHMMSS/
"""

from __future__ import annotations

import inspect
import json
import os
import subprocess
import sys
import time
from typing import Any, Dict, Optional

from agents.cdsapi_download_agent import CDSAPIDownloadAgent
from agents.ecmwf_download import ECMWFDownloadAgent
from agents.logger_utils import get_agent_logger
from agents.planning import PlanningAgent
from agents.programming import LLMProgrammingAgent
from agents.token_usage import TokenUsageTracker
from agents.user_data_inspect import UserDataInspectAgent
from agents.visualization import LLMVisualizationAgent


class DeepSupervisorRunner:
    def __init__(
        self,
        *,
        model_name: Optional[str] = None,
        max_retrial: int = 3,
        log_file: str = "deep_supervisor.log",
    ) -> None:
        self.model_name = model_name or os.getenv("DEEP_AGENT_MODEL", "gpt-5")
        self.max_retrial = max_retrial
        self.log_file = log_file
        self.log_path: Optional[str] = None
        self.logger = None

    def log(self, msg: str, level: str = "info") -> None:
        print(msg)
        if self.log_path:
            if self.logger is None:
                self.logger = get_agent_logger(
                    "DeepSupervisorRunner",
                    os.path.dirname(self.log_path),
                    os.path.basename(self.log_path),
                )
            getattr(self.logger, level)(msg)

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

    def _run_python_code(self, code: str, *, cwd: str) -> tuple[int, str, str]:
        script_path = os.path.join(cwd, "_tmp_script.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)
        self.log(f"Running script: {script_path}")
        try:
            result = subprocess.run(
                [sys.executable, script_path],
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=6000,
            )
            return result.returncode, result.stdout, result.stderr
        finally:
            try:
                if os.path.exists(script_path):
                    os.remove(script_path)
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

    def _create_deep_agent_runner(
        self,
        *,
        create_deep_agent: Any,
        model: Any,
        tools: list,
        instructions: str,
        backend: Any,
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

        # Different deepagents versions may name this differently.
        if "instructions" in sig.parameters:
            kwargs["instructions"] = instructions
        elif "system_prompt" in sig.parameters:
            kwargs["system_prompt"] = instructions

        if "backend" in sig.parameters:
            kwargs["backend"] = backend
        elif "state_backend" in sig.parameters:
            kwargs["state_backend"] = backend

        # Prefer default tools for planning + filesystem; do not add any shell/execute tool here.
        if "include_default_tools" in sig.parameters:
            kwargs.setdefault("include_default_tools", True)

        return create_deep_agent(*args, **kwargs)

    def _invoke_for_tool(self, supervisor: Any, prompt: str) -> Dict[str, Any]:
        """
        Invoke the supervisor with a prompt that should trigger a single tool call.
        Returns the last ToolMessage content parsed as JSON (best-effort).
        """
        # deepagents returns a compiled LangGraph graph. Standard invocation format is:
        #   agent.invoke({"messages": [{"role": "user", "content": "..."}]})
        try:
            result = supervisor.invoke({"messages": [{"role": "user", "content": prompt}]})
        except Exception:
            # Fallbacks for older/alternative runnable interfaces.
            try:
                result = supervisor.invoke({"input": prompt})
            except Exception:
                result = supervisor.invoke(prompt)

        messages = None
        if isinstance(result, dict):
            messages = result.get("messages")
        if messages is None and hasattr(result, "messages"):
            messages = getattr(result, "messages")
        if messages is None and isinstance(result, list):
            messages = result
        if not messages:
            return {"status": "error", "error": "Supervisor returned no messages."}

        for msg in reversed(messages):
            msg_type = None
            content: Any = None
            if isinstance(msg, dict):
                msg_type = msg.get("type") or msg.get("role")
                content = msg.get("content")
            else:
                msg_type = getattr(msg, "type", None)
                content = getattr(msg, "content", "")

            if msg_type == "tool":
                if isinstance(content, dict):
                    return content
                if isinstance(content, str):
                    try:
                        return json.loads(content)
                    except Exception:
                        return {"status": "ok", "raw": content}
        return {"status": "error", "error": "No tool output found in supervisor response."}

    def run(
        self,
        main_task: str,
        *,
        start_from_idx: int = 0,
        task_dir: Optional[str] = None,
        no_context: bool = False,
    ) -> Optional[str]:
        # 1) Choose/create task dir + logging.
        if task_dir is None:
            task_dir = self._make_task_dir()
            self.log_path = os.path.join(task_dir, "log", self.log_file)
            with open(self.log_path, "w", encoding="utf-8") as f:
                f.write(f"Deep supervisor started at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            self.log(f"Created task directory: {task_dir}")
        else:
            task_dir = self._ensure_task_dir(task_dir)
            self.log_path = os.path.join(task_dir, "log", self.log_file)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(f"Deep supervisor resumed at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            self.log(f"Resuming in task directory: {task_dir}")

        # 2) Token usage tracker (reuse the legacy location).
        code_output_dir = os.path.join(task_dir, "code_output")
        os.makedirs(code_output_dir, exist_ok=True)
        token_usage_tracker = TokenUsageTracker(os.path.join(code_output_dir, "token_usage.json"))

        # 3) Deep supervisor (scoped FS backend).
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

        @tool
        def init_task_dir(task_dir: str, main_task: str, no_context: bool = False) -> Dict[str, Any]:
            """Create the task folder structure and write an initial context.json."""
            td = _require_task_dir(task_dir)
            context = self._load_context(td) if os.path.exists(self._context_path(td)) else {}
            context.setdefault("subtasks", [])
            context.setdefault("codes", {})
            context.setdefault("results", {})
            context["main_task"] = main_task
            context["no_context"] = bool(no_context)
            self._save_context(context, td)
            return {"status": "ok", "task_dir": td, "context_path": self._context_path(td)}

        @tool
        def inspect_user_data(task_dir: str) -> Dict[str, Any]:
            """Inspect experiments/user_provided_data and write summaries to code_output/."""
            td = _require_task_dir(task_dir)
            user_data_dir = os.path.join(self._experiments_dir(), "user_provided_data")
            agent = UserDataInspectAgent(
                user_data_dir=user_data_dir,
                output_dir=os.path.join(td, "code_output"),
            )
            summary = agent.inspect()
            context = self._load_context(td) or {}
            context["user_data_summary"] = summary
            self._save_context(context, td)
            return {"status": "ok", "user_data_summary": summary}

        @tool
        def generate_plan(task_dir: str) -> Dict[str, Any]:
            """Run PlanningAgent, persist subtasks into context.json, and return the plan."""
            td = _require_task_dir(task_dir)
            context = self._load_context(td) or {}
            main_task_text = context.get("main_task", "")
            token_usage_tracker.set_subtask_metadata(0, description="Planning", agent="planning_agent")

            planning_agent = PlanningAgent(token_usage_tracker=token_usage_tracker)
            plan_result = planning_agent.run(task=main_task_text)
            if plan_result.get("status") != "ok":
                err = plan_result.get("error") or "Planning failed."
                return {"status": "error", "error": err}

            plan_obj = plan_result.get("result")
            subtasks = plan_obj.get("plan", []) if isinstance(plan_obj, dict) else plan_obj
            if not isinstance(subtasks, list):
                return {"status": "error", "error": "Planning returned non-list subtasks."}

            # Attach a stable 1-based index for easier downstream tool calls.
            for i, st in enumerate(subtasks):
                if isinstance(st, dict):
                    st.setdefault("subtask_idx", i + 1)
                    token_usage_tracker.set_subtask_metadata(i + 1, description=st.get("description"), agent=st.get("agent"))

            context["subtasks"] = subtasks
            self._save_context(context, td)
            return {"status": "ok", "num_subtasks": len(subtasks), "subtasks": subtasks}

        def _subtask_index_0_based(subtask: Dict[str, Any]) -> int:
            idx_1 = subtask.get("subtask_idx")
            if idx_1 is None:
                raise ValueError("subtask.subtask_idx is required.")
            idx_1_int = int(idx_1)
            if idx_1_int <= 0:
                raise ValueError("subtask_idx must be 1-based positive integer.")
            return idx_1_int - 1

        @tool
        def run_download_ecmwf(task_dir: str, subtask: Dict[str, Any], attempt: int) -> Dict[str, Any]:
            """Run ECMWFDownloadAgent for one download subtask. Writes context.json updates."""
            td = _require_task_dir(task_dir)
            idx0 = _subtask_index_0_based(subtask)
            desc = subtask.get("description") or subtask.get("subtask") or ""
            subtask_idx = idx0 + 1

            agent = ECMWFDownloadAgent(output_dir=os.path.join(td, "data"), token_usage_tracker=token_usage_tracker)
            result = agent.run(desc, subtask_idx=subtask_idx, orchestrator_attempt=int(attempt))
            result_data = result.get("result") or {}
            valid_code_files = result_data.get("valid_code_files")
            valid_code_samples = result_data.get("valid_code_samples")

            if valid_code_files:
                last_err = None
                for code_file, code in zip(valid_code_files, valid_code_samples):
                    ret, out, err = self._run_python_code(code, cwd=td)
                    if ret == 0:
                        context = self._load_context(td) or {}
                        context.setdefault("codes", {})[str(idx0)] = code_file
                        context.setdefault("results", {})[str(idx0)] = out
                        self._save_context(context, td)
                        return {"status": "ok", "code_path": code_file, "stdout": out}
                    last_err = err
                context = self._load_context(td) or {}
                context.setdefault("results", {})[str(idx0)] = f"ERROR:\n{last_err}"
                self._save_context(context, td)
                return {"status": "error", "error": last_err or "Download script failed."}

            err = result.get("error") or "No valid download code generated."
            context = self._load_context(td) or {}
            context.setdefault("results", {})[str(idx0)] = f"ERROR:\n{err}"
            self._save_context(context, td)
            return {"status": "error", "error": err}

        @tool
        def run_download_cds(task_dir: str, subtask: Dict[str, Any], attempt: int) -> Dict[str, Any]:
            """Run CDSAPIDownloadAgent for one download subtask. Writes context.json updates."""
            td = _require_task_dir(task_dir)
            idx0 = _subtask_index_0_based(subtask)
            desc = subtask.get("description") or subtask.get("subtask") or ""
            subtask_idx = idx0 + 1

            agent = CDSAPIDownloadAgent(output_dir=os.path.join(td, "data"), token_usage_tracker=token_usage_tracker)
            result = agent.run(desc, subtask_idx=subtask_idx, orchestrator_attempt=int(attempt))
            result_data = result.get("result") or {}
            valid_code_files = result_data.get("valid_code_files")
            valid_code_samples = result_data.get("valid_code_samples")

            if valid_code_files:
                last_err = None
                for code_file, code in zip(valid_code_files, valid_code_samples):
                    ret, out, err = self._run_python_code(code, cwd=td)
                    if ret == 0:
                        context = self._load_context(td) or {}
                        context.setdefault("codes", {})[str(idx0)] = code_file
                        context.setdefault("results", {})[str(idx0)] = out
                        self._save_context(context, td)
                        return {"status": "ok", "code_path": code_file, "stdout": out}
                    last_err = err
                context = self._load_context(td) or {}
                context.setdefault("results", {})[str(idx0)] = f"ERROR:\n{last_err}"
                self._save_context(context, td)
                return {"status": "error", "error": last_err or "Download script failed."}

            err = result.get("error") or "No valid download code generated."
            context = self._load_context(td) or {}
            context.setdefault("results", {})[str(idx0)] = f"ERROR:\n{err}"
            self._save_context(context, td)
            return {"status": "error", "error": err}

        def _use_context(td: str) -> bool:
            context = self._load_context(td) or {}
            return not bool(context.get("no_context"))

        @tool
        def run_programming(task_dir: str, subtask: Dict[str, Any], attempt: int) -> Dict[str, Any]:
            """Run LLMProgrammingAgent for one analysis subtask."""
            td = _require_task_dir(task_dir)
            idx0 = _subtask_index_0_based(subtask)
            desc = subtask.get("description") or subtask.get("subtask") or ""
            subtask_idx = idx0 + 1
            context = self._load_context(td) or {}
            previous_code = None
            prev_code_path = (context.get("codes") or {}).get(str(idx0))
            if prev_code_path and os.path.exists(prev_code_path):
                try:
                    with open(prev_code_path, "r", encoding="utf-8") as f:
                        previous_code = f.read()
                except Exception:
                    previous_code = None
            error_message = subtask.get("last_error")

            agent = LLMProgrammingAgent(output_dir=td, token_usage_tracker=token_usage_tracker)
            result = agent.run(
                main_task=context.get("main_task", ""),
                subtask=desc,
                subtask_idx=subtask_idx,
                debug_mode=bool(error_message),
                error_message=error_message,
                previous_code=previous_code,
                orchestrator_attempt=int(attempt),
                use_context=_use_context(td),
            )
            context.setdefault("codes", {})[str(idx0)] = result.get("code_path")
            context.setdefault("results", {})[str(idx0)] = result.get("result")
            self._save_context(context, td)

            # Legacy-compatible: run the returned code again from task root to capture stdout.
            if result.get("code"):
                ret, out, err = self._run_python_code(result["code"], cwd=td)
                if ret == 0:
                    context.setdefault("results", {})[str(idx0)] = out
                    self._save_context(context, td)
                    return {"status": "ok", "code_path": result.get("code_path"), "stdout": out}
                context.setdefault("results", {})[str(idx0)] = f"ERROR:\n{err}"
                self._save_context(context, td)
                return {"status": "error", "error": err}

            return {"status": result.get("status") or "error", "code_path": result.get("code_path"), "result": result.get("result")}

        @tool
        def run_visualization(task_dir: str, subtask: Dict[str, Any], attempt: int) -> Dict[str, Any]:
            """Run LLMVisualizationAgent for the final-report subtask."""
            td = _require_task_dir(task_dir)
            idx0 = _subtask_index_0_based(subtask)
            desc = subtask.get("description") or subtask.get("subtask") or ""
            subtask_idx = idx0 + 1
            context = self._load_context(td) or {}
            error_message = subtask.get("last_error")
            previous_code = None
            prev_code_path = (context.get("codes") or {}).get(str(idx0))
            if prev_code_path and os.path.exists(prev_code_path):
                try:
                    with open(prev_code_path, "r", encoding="utf-8") as f:
                        previous_code = f.read()
                except Exception:
                    previous_code = None

            use_context = _use_context(td)
            previous_subtasks = context.get("subtasks", [])[:idx0] if use_context else []
            relevant_codes = [(context.get("codes") or {}).get(str(i), "") for i in range(idx0)] if use_context else []

            agent = LLMVisualizationAgent(output_dir=td, token_usage_tracker=token_usage_tracker)
            result = agent.run(
                main_task=context.get("main_task", ""),
                subtask=desc,
                subtask_idx=subtask_idx,
                previous_subtasks=previous_subtasks,
                relevant_codes=relevant_codes,
                output_dir=td,
                debug_mode=bool(error_message),
                error_message=error_message,
                previous_code=previous_code,
                orchestrator_attempt=int(attempt),
                use_context=use_context,
            )
            context.setdefault("codes", {})[str(idx0)] = result.get("code_path")
            context.setdefault("results", {})[str(idx0)] = result.get("result")
            self._save_context(context, td)

            if result.get("code"):
                ret, out, err = self._run_python_code(result["code"], cwd=td)
                if ret == 0:
                    context.setdefault("results", {})[str(idx0)] = out
                    self._save_context(context, td)
                    return {"status": "ok", "code_path": result.get("code_path"), "stdout": out}
                context.setdefault("results", {})[str(idx0)] = f"ERROR:\n{err}"
                self._save_context(context, td)
                return {"status": "error", "error": err}

            return {"status": result.get("status") or "error", "code_path": result.get("code_path"), "result": result.get("result")}

        tools = [
            init_task_dir,
            inspect_user_data,
            generate_plan,
            run_download_ecmwf,
            run_download_cds,
            run_programming,
            run_visualization,
        ]

        instructions = (
            "You are a deep supervisor.\n"
            "When asked to run a specific tool, call it with the provided arguments.\n"
            "Do not attempt to execute shell commands (do not use any 'execute' tool).\n"
            "Do not write outside the provided task_dir.\n"
        )

        supervisor = self._create_deep_agent_runner(
            create_deep_agent=create_deep_agent,
            model=model,
            tools=tools,
            instructions=instructions,
            backend=backend,
        )

        # 4) Deterministic runner loop: ask the supervisor to call tools step-by-step.
        self._invoke_for_tool(
            supervisor,
            f"Call init_task_dir(task_dir={json.dumps(task_dir)}, main_task={json.dumps(main_task)}, no_context={json.dumps(no_context)})",
        )
        self._invoke_for_tool(supervisor, f"Call inspect_user_data(task_dir={json.dumps(task_dir)})")
        plan_out = self._invoke_for_tool(supervisor, f"Call generate_plan(task_dir={json.dumps(task_dir)})")
        if plan_out.get("status") == "error":
            self.log(f"Planning failed: {plan_out.get('error')}", level="error")
            token_usage_tracker.write()
            return None

        context = self._load_context(task_dir) or {}
        subtasks = context.get("subtasks") if isinstance(context.get("subtasks"), list) else []

        for i, subtask in enumerate(subtasks):
            if i < start_from_idx:
                continue
            if not isinstance(subtask, dict):
                continue
            role = subtask.get("agent")
            token_usage_tracker.set_subtask_metadata(i + 1, description=subtask.get("description"), agent=role)

            tool_name = None
            if role == "data_download_agent":
                tool_name = "run_download_ecmwf"
            elif role == "cdsapi_download_agent":
                tool_name = "run_download_cds"
            elif role == "programming_agent":
                tool_name = "run_programming"
            elif role == "visualization_agent":
                tool_name = "run_visualization"
            else:
                self.log(f"Unknown agent role in plan: {role}", level="error")
                break

            last_error = None
            ok = False
            for attempt in range(1, self.max_retrial + 1):
                # Pass last error back to tools via subtask dict (non-breaking extra field).
                call_subtask = dict(subtask)
                if last_error:
                    call_subtask["last_error"] = last_error
                out = self._invoke_for_tool(
                    supervisor,
                    f"Call {tool_name}(task_dir={json.dumps(task_dir)}, subtask={json.dumps(call_subtask)}, attempt={attempt})",
                )
                if out.get("status") == "ok":
                    ok = True
                    break
                last_error = out.get("error") or str(out)

            if not ok:
                self.log(f"Stopping workflow due to failure in subtask {i + 1}: {last_error}", level="error")
                break

        final_report = os.path.join(task_dir, "code_output", "final_report.md")
        token_usage_tracker.write()
        return final_report if os.path.exists(final_report) else None
