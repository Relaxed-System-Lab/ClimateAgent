#!/usr/bin/env python3
"""
Script to automatically run evaluations for all GPT-5 baseline results that are missing evaluation_results.json.

This script scans the results directory, identifies tasks without evaluation results, 
and runs the evaluation script for each missing evaluation.
"""

import os
import sys
import subprocess
from pathlib import Path
import json


def find_missing_evaluations(results_dir: Path) -> list:
    """Find all task directories missing evaluation_results.json."""
    missing_dirs = []
    
    if not results_dir.exists():
        print(f"Results directory {results_dir} does not exist!")
        return missing_dirs
    
    for task_dir in results_dir.iterdir():
        if task_dir.is_dir():
            eval_file = task_dir / "evaluation_results.json"
            if not eval_file.exists():
                missing_dirs.append(task_dir)
                
    return missing_dirs


def run_evaluation(task_dir: Path, eval_script: Path) -> bool:
    """Run evaluation for a single task directory."""
    print(f"\n{'='*60}")
    print(f"Evaluating: {task_dir.name}")
    print(f"{'='*60}")
    
    try:
        # Run the evaluation script
        cmd = [sys.executable, str(eval_script), "--task_dir", str(task_dir)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)  # 5 min timeout
        
        if result.returncode == 0:
            print(f"✓ Evaluation completed successfully for {task_dir.name}")
            
            # Check if evaluation file was created
            eval_file = task_dir / "evaluation_results.json"
            if eval_file.exists():
                # Load and display the results
                with open(eval_file, 'r', encoding='utf-8') as f:
                    eval_data = json.load(f)
                print(f"  Task Score: {eval_data.get('task_score', 0):.1f}/10")
                print(f"  Code Quality: {eval_data['code_quality']['overall_score']:.1f}/10")
                print(f"  Report Quality: {eval_data['report_quality']['overall_score']:.1f}/10")
                return True
            else:
                print(f"✗ Evaluation file not created for {task_dir.name}")
                return False
        else:
            print(f"✗ Evaluation failed for {task_dir.name}")
            print(f"Error: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        print(f"✗ Evaluation timed out for {task_dir.name}")
        return False
    except Exception as e:
        print(f"✗ Error evaluating {task_dir.name}: {e}")
        return False


def main():
    # Set up paths
    script_dir = Path(__file__).parent
    results_dir = script_dir / "results"
    eval_script = script_dir / "evaluate_baseline.py"
    
    if not eval_script.exists():
        print(f"Error: Evaluation script not found at {eval_script}")
        return
    
    print("GPT-5 Baseline Missing Evaluations Runner")
    print("=" * 50)
    
    # Find missing evaluations
    missing_dirs = find_missing_evaluations(results_dir)
    
    if not missing_dirs:
        print("No missing evaluations found. All tasks have been evaluated!")
        return
    
    print(f"Found {len(missing_dirs)} tasks missing evaluations:")
    for task_dir in missing_dirs:
        print(f"  - {task_dir.name}")
    
    # Ask for confirmation
    print(f"\nDo you want to run evaluations for all {len(missing_dirs)} missing tasks? (y/N): ", end="")
    response = input().strip().lower()
    
    if response not in ['y', 'yes']:
        print("Evaluation cancelled.")
        return
    
    # Run evaluations
    successful_evaluations = 0
    failed_evaluations = 0
    
    print(f"\nStarting evaluation of {len(missing_dirs)} tasks...")
    
    for i, task_dir in enumerate(missing_dirs, 1):
        print(f"\n[{i}/{len(missing_dirs)}] Processing: {task_dir.name}")
        
        success = run_evaluation(task_dir, eval_script)
        
        if success:
            successful_evaluations += 1
        else:
            failed_evaluations += 1
        
        # Show progress
        print(f"\nProgress: {i}/{len(missing_dirs)} tasks processed")
        print(f"Success: {successful_evaluations}, Failed: {failed_evaluations}")
    
    # Final summary
    print(f"\n{'='*60}")
    print("EVALUATION SUMMARY")
    print(f"{'='*60}")
    print(f"Total tasks processed: {len(missing_dirs)}")
    print(f"Successful evaluations: {successful_evaluations}")
    print(f"Failed evaluations: {failed_evaluations}")
    print(f"Success rate: {100*successful_evaluations/len(missing_dirs):.1f}%")
    
    if failed_evaluations > 0:
        print(f"\nNote: {failed_evaluations} evaluations failed. Check the error messages above.")
    else:
        print("\n🎉 All missing evaluations completed successfully!")


if __name__ == "__main__":
    main()
