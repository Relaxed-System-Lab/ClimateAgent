"""
Deep-agent orchestration (tool-driven supervisor).

This module keeps the `DeepOrchestratingAgent` API used by `deep_main.py`, while
internally delegating the work to `DeepSupervisorRunner` (defined at
`new-approach/deep_agent_runner.py`).

Design goals:
  - Do NOT modify or replace the legacy `agents/orchestrating.py` pipeline.
  - Keep outputs compatible with the evaluation system:
      - `context.json` includes at least `main_task/subtasks/codes`
      - final report is written to `code_output/final_report.md`
  - Restrict filesystem access (Deep Agents backend scoped to a single task_dir).
  - Do not expose a general shell/execute tool to the deep agent (phase 1).
"""

from __future__ import annotations

from typing import Optional

from deep_agent_runner import DeepSupervisorRunner


class DeepOrchestratingAgent:
    """
    Compatibility wrapper around `DeepSupervisorRunner`.

    This mirrors the legacy orchestrator entrypoint signature so `deep_main.py`
    can stay small and stable.
    """

    def __init__(
        self,
        *,
        max_retrial: int = 3,
        log_file: str = "deep_orchestrating_agent.log",
        model_name: Optional[str] = None,
    ) -> None:
        self.runner = DeepSupervisorRunner(model_name=model_name, max_retrial=max_retrial, log_file=log_file)

    def run(
        self,
        main_task: str,
        *,
        start_from_idx: int = 0,
        task_dir: Optional[str] = None,
        no_context: bool = False,
    ) -> Optional[str]:
        return self.runner.run(
            main_task,
            start_from_idx=start_from_idx,
            task_dir=task_dir,
            no_context=no_context,
        )

