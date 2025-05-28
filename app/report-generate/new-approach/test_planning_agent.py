"""
Test script for PlanningAgent.
Loads example tasks from prompts/task*.txt and runs the agent, printing clarification questions and plans.
"""
import glob
import os
from pathlib import Path
from planning_agent import PlanningAgent

# Directory containing this script
BASE_DIR = Path(__file__).parent
PROMPT_DIR = BASE_DIR / "prompts"

def load_tasks(prompt_dir):
    tasks = []
    for file in sorted(glob.glob(str(prompt_dir / "task*.txt"))):
        with open(file, "r", encoding="utf-8") as f:
            # Skip comment lines, get first non-empty line
            for line in f:
                line = line.strip()
                if line and not line.startswith("//"):
                    tasks.append((os.path.basename(file), line))
                    break
    return tasks

def main():
    agent = PlanningAgent()
    tasks = load_tasks(PROMPT_DIR)
    for fname, task in tasks:
        print(f"\n=== {fname} ===")
        print(f"Task: {task}")
        result = agent.plan_task(task)
        # print("Clarification questions:", result["clarification_questions"])
        print("Plan:")
        for i, sub in enumerate(result["plan"], 1):
            print(f"  {i}. {sub}")

if __name__ == "__main__":
    main()
