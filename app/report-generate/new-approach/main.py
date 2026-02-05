"""
Main entry point for running the full climate-report workflow using the OrchestratingAgent.

This script reads a task prompt from a file, initializes the orchestrator, and executes the workflow end-to-end.

Usage example:
    python main.py --prompt ./prompts/ar/task1.txt

Optional arguments:
    --start_from_idx: Subtask index to start from (default: 0)
    --task_dir: Resume from an existing task directory
    --no-context / --no--context: Disable passing task context into LLM prompts (for ablation studies)
"""
import argparse
import os
import sys
import json
from agents.orchestrating import OrchestratingAgent

def main():
    parser = argparse.ArgumentParser(description="Test OrchestratingAgent with a prompt file.")
    parser.add_argument('--prompt', type=str, required=True, help='Path to the prompt/task file (e.g., ./prompts/ar/task1.txt)')
    parser.add_argument('--start_from_idx', type=int, default=0, help='Subtask index to start from (default: 0)')
    parser.add_argument('--task_dir', type=str, default=None, help='Optional: existing task directory to resume')
    parser.add_argument('--no-context', '--no--context', dest='no_context', action='store_true',
                        help='Disable passing task context (previous subtasks/codes, directory tree, README summaries) into LLM prompts (for ablation).')
    args = parser.parse_args()

    # Read the prompt file
    with open(args.prompt, 'r', encoding='utf-8') as f:
        main_task = f.read().strip()

    # Run the orchestrating agent
    agent = OrchestratingAgent()
    final_report_path = agent.run(
        main_task,
        start_from_idx=args.start_from_idx,
        task_dir=args.task_dir,
        no_context=args.no_context,
    )

    if final_report_path:
        print(f"\nFinal report generated at: {final_report_path}")
    else:
        print("\nNo final report was generated. Check logs for details.")

if __name__ == "__main__":
    main()
