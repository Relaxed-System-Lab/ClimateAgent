import json
import os
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_int(value: Any) -> int:
    try:
        if value is None:
            return 0
        return int(value)
    except Exception:
        return 0


def _extract_usage_fields(usage: Any) -> Dict[str, int]:
    """
    Best-effort extraction across OpenAI python library versions.
    We standardize on: input_tokens, output_tokens, total_tokens.
    """
    if usage is None:
        return {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    if isinstance(usage, dict):
        input_tokens = usage.get("prompt_tokens", usage.get("input_tokens"))
        output_tokens = usage.get("completion_tokens", usage.get("output_tokens"))
        total_tokens = usage.get("total_tokens")
        input_i = _safe_int(input_tokens)
        output_i = _safe_int(output_tokens)
        total_i = _safe_int(total_tokens) if total_tokens is not None else input_i + output_i
        return {"input_tokens": input_i, "output_tokens": output_i, "total_tokens": total_i}

    input_tokens = getattr(usage, "prompt_tokens", None)
    if input_tokens is None:
        input_tokens = getattr(usage, "input_tokens", None)
    output_tokens = getattr(usage, "completion_tokens", None)
    if output_tokens is None:
        output_tokens = getattr(usage, "output_tokens", None)
    total_tokens = getattr(usage, "total_tokens", None)

    input_i = _safe_int(input_tokens)
    output_i = _safe_int(output_tokens)
    total_i = _safe_int(total_tokens) if total_tokens is not None else input_i + output_i
    return {"input_tokens": input_i, "output_tokens": output_i, "total_tokens": total_i}


class TokenUsageTracker:
    """
    Collects token usage per LLM call and writes a single JSON report file.
    The report includes:
      - events: every call's token usage
      - subtasks: metadata for subtasks (description/agent)
      - summary: totals + breakdown by subtask/attempt/agent/stage
    """

    schema_version = "1.0"

    def __init__(self, output_path: str):
        self.output_path = output_path
        self._lock = threading.Lock()
        self.events = []
        self.subtasks: Dict[str, Dict[str, Any]] = {}
        self._next_event_id = 1
        self._load_existing()

    def _load_existing(self) -> None:
        if not os.path.exists(self.output_path):
            return
        try:
            with open(self.output_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            events = data.get("events", [])
            subtasks = data.get("subtasks", {})
            if isinstance(events, list):
                self.events = events
            if isinstance(subtasks, dict):
                self.subtasks = subtasks
            max_id = 0
            for e in self.events:
                if isinstance(e, dict):
                    max_id = max(max_id, _safe_int(e.get("event_id")))
            self._next_event_id = max_id + 1
        except Exception:
            # If the file is corrupted or schema differs, start fresh.
            self.events = []
            self.subtasks = {}
            self._next_event_id = 1

    def set_subtask_metadata(self, subtask_idx: int, description: Optional[str] = None, agent: Optional[str] = None) -> None:
        key = str(subtask_idx)
        with self._lock:
            current = self.subtasks.get(key, {})
            if description is not None:
                current["description"] = description
            if agent is not None:
                current["agent"] = agent
            self.subtasks[key] = current

    def record_event(
        self,
        *,
        agent: str,
        subtask_idx: Optional[int],
        attempt: Optional[int],
        stage: Optional[str],
        model: Optional[str],
        input_tokens: int,
        output_tokens: int,
        total_tokens: int,
        duration_ms: Optional[int] = None,
        request_n: Optional[int] = None,
        response_id: Optional[str] = None,
        error: Optional[str] = None,
    ) -> None:
        event = {
            "event_id": None,
            "ts": _utc_now_iso(),
            "agent": agent,
            "subtask_idx": subtask_idx,
            "attempt": attempt,
            "stage": stage,
            "model": model,
            "input_tokens": _safe_int(input_tokens),
            "output_tokens": _safe_int(output_tokens),
            "total_tokens": _safe_int(total_tokens),
            "duration_ms": _safe_int(duration_ms),
            "request_n": _safe_int(request_n) if request_n is not None else None,
            "response_id": response_id,
            "error": error,
        }
        with self._lock:
            event["event_id"] = self._next_event_id
            self._next_event_id += 1
            self.events.append(event)

    def record_openai_response(
        self,
        response: Any,
        *,
        agent: str,
        subtask_idx: Optional[int],
        attempt: Optional[int],
        stage: Optional[str],
        requested_model: Optional[str],
        duration_ms: Optional[int] = None,
        request_n: Optional[int] = None,
    ) -> None:
        usage = None
        response_id = None
        response_model = None

        if hasattr(response, "usage"):
            usage = getattr(response, "usage")
        elif isinstance(response, dict):
            usage = response.get("usage")

        if hasattr(response, "id"):
            response_id = getattr(response, "id")
        elif isinstance(response, dict):
            response_id = response.get("id")

        if hasattr(response, "model"):
            response_model = getattr(response, "model")
        elif isinstance(response, dict):
            response_model = response.get("model")

        parsed = _extract_usage_fields(usage)
        self.record_event(
            agent=agent,
            subtask_idx=subtask_idx,
            attempt=attempt,
            stage=stage,
            model=response_model or requested_model,
            input_tokens=parsed["input_tokens"],
            output_tokens=parsed["output_tokens"],
            total_tokens=parsed["total_tokens"],
            duration_ms=duration_ms,
            request_n=request_n,
            response_id=response_id,
            error=None,
        )

    def _summarize_events(self) -> Dict[str, Any]:
        total_calls = len(self.events)
        total_input = sum(_safe_int(e.get("input_tokens")) for e in self.events if isinstance(e, dict))
        total_output = sum(_safe_int(e.get("output_tokens")) for e in self.events if isinstance(e, dict))
        total_tokens = sum(_safe_int(e.get("total_tokens")) for e in self.events if isinstance(e, dict))

        by_subtask: Dict[str, Any] = {}
        by_agent: Dict[str, Any] = {}
        by_stage: Dict[str, Any] = {}

        def _ensure_bucket(root: Dict[str, Any], key: str) -> Dict[str, Any]:
            if key not in root:
                root[key] = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
            return root[key]

        # First pass: aggregate basics + agent/stage
        for e in self.events:
            if not isinstance(e, dict):
                continue
            agent = e.get("agent") or "unknown"
            stage = e.get("stage") or "unknown"
            s_idx = e.get("subtask_idx")
            s_key = "unknown" if s_idx is None else str(s_idx)
            attempt = e.get("attempt")
            a_key = "unknown" if attempt is None else str(attempt)

            input_t = _safe_int(e.get("input_tokens"))
            output_t = _safe_int(e.get("output_tokens"))
            total_t = _safe_int(e.get("total_tokens"))

            # by_agent
            bucket = _ensure_bucket(by_agent, str(agent))
            bucket["calls"] += 1
            bucket["input_tokens"] += input_t
            bucket["output_tokens"] += output_t
            bucket["total_tokens"] += total_t

            # by_stage
            bucket = _ensure_bucket(by_stage, str(stage))
            bucket["calls"] += 1
            bucket["input_tokens"] += input_t
            bucket["output_tokens"] += output_t
            bucket["total_tokens"] += total_t

            # by_subtask + attempts
            if s_key not in by_subtask:
                meta = self.subtasks.get(s_key, {})
                by_subtask[s_key] = {
                    "description": meta.get("description"),
                    "agent": meta.get("agent"),
                    "calls": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "attempts": {},
                }
            sub_bucket = by_subtask[s_key]
            sub_bucket["calls"] += 1
            sub_bucket["input_tokens"] += input_t
            sub_bucket["output_tokens"] += output_t
            sub_bucket["total_tokens"] += total_t

            attempts = sub_bucket["attempts"]
            if a_key not in attempts:
                attempts[a_key] = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
            att_bucket = attempts[a_key]
            att_bucket["calls"] += 1
            att_bucket["input_tokens"] += input_t
            att_bucket["output_tokens"] += output_t
            att_bucket["total_tokens"] += total_t

        return {
            "total": {
                "calls": total_calls,
                "input_tokens": total_input,
                "output_tokens": total_output,
                "total_tokens": total_tokens,
            },
            "by_subtask": by_subtask,
            "by_agent": by_agent,
            "by_stage": by_stage,
        }

    def write(self) -> None:
        os.makedirs(os.path.dirname(self.output_path), exist_ok=True)
        with self._lock:
            payload = {
                "schema_version": self.schema_version,
                "generated_at": _utc_now_iso(),
                "events": self.events,
                "subtasks": self.subtasks,
                "summary": self._summarize_events(),
            }
        tmp_path = f"{self.output_path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, self.output_path)


def chat_completions_create(
    client: Any,
    *,
    model: str,
    messages: Any,
    token_usage_tracker: Optional[TokenUsageTracker] = None,
    token_usage_context: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> Any:
    """
    Wrapper around `client.chat.completions.create(...)` that records token usage when available.
    """
    start = time.time()
    ctx = token_usage_context or {}
    agent = ctx.get("agent", "unknown")
    subtask_idx = ctx.get("subtask_idx")
    attempt = ctx.get("attempt")
    stage = ctx.get("stage")
    request_n = kwargs.get("n")
    try:
        response = client.chat.completions.create(model=model, messages=messages, **kwargs)
    except Exception as e:
        if token_usage_tracker is not None:
            duration_ms = int((time.time() - start) * 1000)
            token_usage_tracker.record_event(
                agent=str(agent),
                subtask_idx=subtask_idx,
                attempt=attempt,
                stage=stage,
                model=model,
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                duration_ms=duration_ms,
                request_n=_safe_int(request_n) if request_n is not None else None,
                response_id=None,
                error=str(e),
            )
        raise
    else:
        if token_usage_tracker is not None:
            duration_ms = int((time.time() - start) * 1000)
            token_usage_tracker.record_openai_response(
                response,
                agent=str(agent),
                subtask_idx=subtask_idx,
                attempt=attempt,
                stage=stage,
                requested_model=model,
                duration_ms=duration_ms,
                request_n=_safe_int(request_n) if request_n is not None else None,
            )
        return response

