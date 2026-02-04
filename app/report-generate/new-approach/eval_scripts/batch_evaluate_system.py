#!/usr/bin/env python3
"""
Batch evaluation script for orchestrating agent system results.

This script runs evaluation on multiple experiment tasks and provides comprehensive analysis.
"""

import os
import sys
import argparse
from pathlib import Path
import json
import time


class SystemBatchEvaluator:
    """Batch evaluator for orchestrating agent system tasks."""
    
    def __init__(self, eval_script="evaluate_system.py"):
        self.eval_script = eval_script
        self.results = []
        
    def find_experiment_tasks(self, experiments_dir="experiments", pattern=None):
        """Find experiment task directories based on pattern."""
        exp_dir = Path(experiments_dir)
        if not exp_dir.exists():
            print(f"Error: Experiments directory {exp_dir} does not exist")
            return []
        
        task_dirs = []
        for task_dir in exp_dir.iterdir():
            if task_dir.is_dir():
                if pattern:
                    if pattern.lower() in task_dir.name.lower():
                        task_dirs.append(task_dir)
                else:
                    task_dirs.append(task_dir)
        
        return sorted(task_dirs)
    
    def evaluate_experiment_batch(self, task_dirs, output_file="system_batch_evaluation.json", summary_file="system_batch_summary.txt"):
        """Evaluate a batch of experiment directories."""
        if not task_dirs:
            print("No task directories provided for evaluation")
            return
        
        print(f"Starting batch evaluation of {len(task_dirs)} experiment tasks...")
        
        # Convert paths to strings for the evaluation script
        task_dir_strings = [str(d) for d in task_dirs]
        
        # Run the evaluation script
        import subprocess
        cmd = [
            sys.executable,
            self.eval_script,
            "--task_dirs"
        ] + task_dir_strings + [
            "--output_file", output_file,
            "--summary_file", summary_file
        ]
        
        try:
            print("Running comprehensive evaluation...")
            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)  # 1 hour timeout
            end_time = time.time()
            
            if result.returncode == 0:
                print(f"\n✓ Batch evaluation completed successfully in {(end_time - start_time)/60:.1f} minutes")
                print(f"\nResults saved to:")
                print(f"  - {output_file}")
                print(f"  - {summary_file}")
                
                # Load and display summary
                if Path(output_file).exists():
                    with open(output_file, 'r', encoding='utf-8') as f:
                        summary = json.load(f)
                    
                    print(f"\n=== Quick Summary ===")
                    print(f"Tasks Evaluated: {summary['total_tasks']}")
                    print(f"Average Task Score: {summary['average_task_score']:.2f}/10")
                    print(f"Average Code Quality: {summary['average_code_quality']:.2f}/10")
                    print(f"Average Report Quality: {summary['average_report_quality']:.2f}/10")
                    print(f"Total Estimated Cost: ${summary['total_estimated_cost']:.4f}")
                
                return True
            else:
                print(f"✗ Batch evaluation failed with return code {result.returncode}")
                print(f"Error: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            print("✗ Batch evaluation timed out after 1 hour")
            return False
        except Exception as e:
            print(f"✗ Error running batch evaluation: {e}")
            return False


def main():
    parser = argparse.ArgumentParser(description="Batch evaluation for orchestrating agent system")
    parser.add_argument("--experiments_dir", type=str, default="experiments", help="Experiments directory (default: experiments)")
    parser.add_argument("--pattern", type=str, help="Pattern to filter task directories (e.g., 'task_202508' for recent tasks)")
    parser.add_argument("--task_dirs", nargs='+', help="Specific task directories to evaluate")
    parser.add_argument("--output_file", type=str, default="system_batch_evaluation.json", help="Output JSON file")
    parser.add_argument("--summary_file", type=str, default="system_batch_summary.txt", help="Output summary file")
    parser.add_argument("--recent", action="store_true", help="Evaluate only recent tasks (last 7 days)")
    
    args = parser.parse_args()
    
    evaluator = SystemBatchEvaluator()
    
    if args.task_dirs:
        # Use specific task directories
        task_dirs = [Path(d) for d in args.task_dirs]
        task_dirs = [d for d in task_dirs if d.exists()]
        
        if not task_dirs:
            print("Error: None of the specified task directories exist")
            return
        
        print(f"Evaluating {len(task_dirs)} specified task directories:")
        for d in task_dirs:
            print(f"  - {d}")
        
    else:
        # Find task directories automatically
        if args.recent:
            # Filter for recent tasks (last 7 days)
            import datetime
            cutoff_date = datetime.datetime.now() - datetime.timedelta(days=7)
            
            all_dirs = evaluator.find_experiment_tasks(args.experiments_dir, args.pattern)
            task_dirs = []
            
            for d in all_dirs:
                try:
                    # Extract date from directory name (assuming format like task_20250823_*)
                    date_part = d.name.split('_')[1] if '_' in d.name else None
                    if date_part and len(date_part) == 8:  # YYYYMMDD format
                        task_date = datetime.datetime.strptime(date_part, '%Y%m%d')
                        if task_date >= cutoff_date:
                            task_dirs.append(d)
                except:
                    # If date parsing fails, include the directory anyway
                    task_dirs.append(d)
            
            print(f"Found {len(task_dirs)} recent task directories (last 7 days)")
        else:
            # Use all matching directories
            task_dirs = evaluator.find_experiment_tasks(args.experiments_dir, args.pattern)
            print(f"Found {len(task_dirs)} task directories in {args.experiments_dir}")
        
        if args.pattern:
            print(f"Filtered by pattern: '{args.pattern}'")
        
        if not task_dirs:
            print("No task directories found for evaluation")
            return
        
        print("\nTask directories to evaluate:")
        for d in task_dirs[:10]:  # Show first 10
            print(f"  - {d}")
        if len(task_dirs) > 10:
            print(f"  ... and {len(task_dirs) - 10} more")
    
    # Run batch evaluation
    success = evaluator.evaluate_experiment_batch(
        task_dirs, 
        args.output_file, 
        args.summary_file
    )
    
    if success:
        print(f"\n🎉 Batch evaluation completed successfully!")
        print(f"\nTo compare with baseline results, you can now run:")
        print(f"python compare_evaluations.py --system_file {args.output_file} --baseline_file baselines/gpt-5/batch_run_results.json")
    else:
        print(f"\n❌ Batch evaluation failed. Check the error messages above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
