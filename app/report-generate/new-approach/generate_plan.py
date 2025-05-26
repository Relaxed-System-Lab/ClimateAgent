"""
Script to generate a plan for a given task
"""
import os
import argparse
from agents import Planner

def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Generate a plan for a given task")
    parser.add_argument("--task_file", type=str, required=True, help="Path to file containing the task description")
    parser.add_argument("--output_dir", type=str, default=None, help="Directory to store outputs (defaults to task filename)")
    args = parser.parse_args()
    
    # Read task from file
    with open(args.task_file, "r", encoding="utf-8") as f:
        task = f.read().strip()
    
    # Create output directory based on task filename if not specified
    if args.output_dir is None:
        # Get the filename without extension
        task_filename = os.path.splitext(os.path.basename(args.task_file))[0]
        args.output_dir = f"tasks/{task_filename}"
    
    # Create the output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Initialize the OpenAI client and Planner agent
    from plan_utils import load_openai_client
    client = load_openai_client()
    planner = Planner(client)
    
    # Generate contextual questions
    print("Generating contextual questions...")
    questions = planner.generate_questions(task, args.output_dir)
    print("\nGenerated Questions:")
    print(questions)
    
    # Generate plan using the questions
    print("\nGenerating plan...")
    plan_text = planner.generate_plan(task, questions, args.output_dir)
    
    # Extract the plan part
    extracted_plan = planner.extract_plan(plan_text)
    
    print("\nExtracted Plan:")
    print(extracted_plan)
    
    # Save the plan to a file in the output directory
    plan_file = os.path.join(args.output_dir, "generated_plan.txt")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write(extracted_plan)
    
    # Save the task to a file in the output directory
    task_file = os.path.join(args.output_dir, "task.txt")
    with open(task_file, "w", encoding="utf-8") as f:
        f.write(task)
    
    print(f"\nPlan and task saved to '{args.output_dir}'")

if __name__ == "__main__":
    main()
