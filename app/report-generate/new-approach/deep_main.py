"""
Legacy entry point for running the tool-driven deep-agent orchestrator (experimental pipeline).

Prefer `deep_native_main.py` unless you specifically need the tool-driven supervisor variant.
This does NOT modify or replace the legacy `main.py` pipeline.

Usage:
  python deep_main.py --prompt <task_prompt.txt>
"""

import argparse

from deep_agent.orchestrating import DeepOrchestratingAgent


def main() -> None:
    parser = argparse.ArgumentParser(description="Run DeepOrchestratingAgent with a prompt file.")
    parser.add_argument("--prompt", type=str, required=True, help="Path to the prompt/task file")
    parser.add_argument("--start_from_idx", type=int, default=0, help="Subtask index to start from (default: 0)")
    parser.add_argument("--task_dir", type=str, default=None, help="Optional: existing task directory to resume")
    parser.add_argument("--model", type=str, default=None, help="Optional: override DEEP_AGENT_MODEL for this run")
    parser.add_argument("--max_retrial", type=int, default=3, help="Max retries per subtask (default: 3)")
    args = parser.parse_args()

    with open(args.prompt, "r", encoding="utf-8") as f:
        main_task = f.read().strip()

    agent = DeepOrchestratingAgent(max_retrial=args.max_retrial, model_name=args.model)
    final_report_path = agent.run(main_task, start_from_idx=args.start_from_idx, task_dir=args.task_dir, no_context=False)

    if final_report_path:
        print(f"\nFinal report generated at: {final_report_path}")
    else:
        print("\nNo final report was generated. Check logs for details.")


if __name__ == "__main__":
    main()
