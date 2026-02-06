"""
Entry point for running the deep-native (Scheme A) pipeline.

This does NOT modify or replace the legacy `main.py` pipeline.

Usage:
  python deep_native_main.py --prompt <task_prompt.txt>
"""

import argparse

from deep_native_runner import DeepNativeRunner


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the deep-native pipeline with a prompt file.")
    parser.add_argument("--prompt", type=str, required=True, help="Path to the prompt/task file")
    parser.add_argument("--task_dir", type=str, default=None, help="Optional: existing task directory to resume")
    parser.add_argument("--model", type=str, default=None, help="Optional: override DEEP_AGENT_MODEL for this run")
    args = parser.parse_args()

    with open(args.prompt, "r", encoding="utf-8") as f:
        main_task = f.read().strip()

    runner = DeepNativeRunner(model_name=args.model)
    final_report_path = runner.run(main_task, task_dir=args.task_dir, no_context=False)

    if final_report_path:
        print(f"\nFinal report generated at: {final_report_path}")
    else:
        print("\nNo final report was generated. Check logs for details.")


if __name__ == "__main__":
    main()

