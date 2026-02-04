#!/usr/bin/env python3
"""
Batch runner for GPT-5 baseline evaluation across multiple tasks.

This script runs the GPT-5 baseline on multiple tasks and evaluates them automatically.
"""

import os
import sys
import subprocess
import argparse
from pathlib import Path
import time
import json


class BaselineBatchRunner:
    """Batch runner for GPT-5 baseline tasks."""
    
    def __init__(self, baseline_script="test_gpt5_baseline.py", eval_script="evaluate_baseline.py"):
        self.baseline_script = baseline_script
        self.eval_script = eval_script
        self.results = []
        
    def run_single_task(self, prompt_path, num_candidates=4, evaluate=True):
        """Run baseline on a single task with optional evaluation."""
        print(f"\n{'='*60}")
        print(f"Running baseline: {prompt_path}")
        print(f"Candidates: {num_candidates}")
        print(f"{'='*60}")
        
        # Prepare baseline command
        cmd = [
            sys.executable, 
            self.baseline_script,
            "--prompt", str(prompt_path),
            "--num_candidates", str(num_candidates)
        ]
        
        if evaluate:
            cmd.append("--evaluate")
        
        try:
            # Run baseline
            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)  # 30 min timeout
            end_time = time.time()
            
            execution_time = end_time - start_time
            
            task_result = {
                'prompt_path': str(prompt_path),
                'num_candidates': num_candidates,
                'return_code': result.returncode,
                'execution_time': execution_time,
                'stdout': result.stdout,
                'stderr': result.stderr,
                'success': result.returncode == 0
            }
            
            if result.returncode == 0:
                print(f"✓ Task completed successfully in {execution_time:.1f}s")
                
                # Extract result directory from stdout
                output_lines = result.stdout.split('\n')
                results_dir = None
                for line in output_lines:
                    if "Results saved to:" in line:
                        results_dir = line.split("Results saved to:")[-1].strip()
                        break
                
                if results_dir:
                    task_result['results_dir'] = results_dir
                    print(f"  Results: {results_dir}")
                    
                    # Check if evaluation was completed
                    eval_file = Path(results_dir) / "evaluation_results.json"
                    if eval_file.exists():
                        with open(eval_file, 'r', encoding='utf-8') as f:
                            eval_data = json.load(f)
                        task_result['evaluation'] = eval_data
                        print(f"  Task Score: {eval_data.get('task_score', 0):.1f}/10")
                        print(f"  Code Quality: {eval_data['code_quality']['overall_score']:.1f}/10")
                        print(f"  Report Quality: {eval_data['report_quality']['overall_score']:.1f}/10")
                        
            else:
                print(f"✗ Task failed with return code {result.returncode}")
                print(f"Error: {result.stderr}")
                
        except subprocess.TimeoutExpired:
            print(f"✗ Task timed out after 30 minutes")
            task_result = {
                'prompt_path': str(prompt_path),
                'num_candidates': num_candidates,
                'return_code': -1,
                'execution_time': 1800,
                'stdout': "",
                'stderr': "Task timed out",
                'success': False
            }
        except Exception as e:
            print(f"✗ Error running task: {e}")
            task_result = {
                'prompt_path': str(prompt_path),
                'num_candidates': num_candidates,
                'return_code': -1,
                'execution_time': 0,
                'stdout': "",
                'stderr': str(e),
                'success': False
            }
        
        self.results.append(task_result)
        return task_result
    
    def run_batch(self, prompt_paths, num_candidates=4, evaluate=True):
        """Run baseline on multiple tasks."""
        print(f"Starting batch run of {len(prompt_paths)} tasks...")
        print(f"Candidates per task: {num_candidates}")
        print(f"Evaluation enabled: {evaluate}")
        
        successful_tasks = 0
        total_time = 0
        
        for i, prompt_path in enumerate(prompt_paths, 1):
            print(f"\n[{i}/{len(prompt_paths)}] Processing: {prompt_path}")
            
            result = self.run_single_task(prompt_path, num_candidates, evaluate)
            
            if result['success']:
                successful_tasks += 1
            
            total_time += result['execution_time']
            
            # Show progress
            print(f"\nProgress: {i}/{len(prompt_paths)} tasks completed")
            print(f"Success rate: {successful_tasks}/{i} ({100*successful_tasks/i:.1f}%)")
            print(f"Total time: {total_time/60:.1f} minutes")
            
        return self.results
    
    def generate_batch_summary(self, output_file="batch_run_summary.json", summary_file="batch_run_summary.txt"):
        """Generate summary of batch run results."""
        if not self.results:
            print("No results to summarize")
            return
        
        # Calculate statistics
        successful_tasks = [r for r in self.results if r['success']]
        failed_tasks = [r for r in self.results if not r['success']]
        
        total_time = sum([r['execution_time'] for r in self.results])
        avg_time = total_time / len(self.results) if self.results else 0
        
        # Collect evaluation scores
        evaluated_tasks = [r for r in successful_tasks if 'evaluation' in r]
        if evaluated_tasks:
            task_scores = [r['evaluation']['task_score'] for r in evaluated_tasks]
            code_scores = [r['evaluation']['code_quality']['overall_score'] for r in evaluated_tasks]
            report_scores = [r['evaluation']['report_quality']['overall_score'] for r in evaluated_tasks]
            total_cost = sum([r['evaluation'].get('api_cost', {}).get('estimated_cost_usd', 0) for r in evaluated_tasks])
        else:
            task_scores = code_scores = report_scores = []
            total_cost = 0
        
        summary = {
            'total_tasks': len(self.results),
            'successful_tasks': len(successful_tasks),
            'failed_tasks': len(failed_tasks),
            'success_rate': len(successful_tasks) / len(self.results) if self.results else 0,
            'total_execution_time': total_time,
            'average_execution_time': avg_time,
            'evaluated_tasks': len(evaluated_tasks),
            'average_task_score': sum(task_scores) / len(task_scores) if task_scores else 0,
            'average_code_score': sum(code_scores) / len(code_scores) if code_scores else 0,
            'average_report_score': sum(report_scores) / len(report_scores) if report_scores else 0,
            'total_api_cost': total_cost,
            'average_cost_per_task': total_cost / len(evaluated_tasks) if evaluated_tasks else 0,
            'task_results': self.results
        }
        
        # Save detailed results
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # Generate text summary
        summary_text = f"""
=== GPT-5 Baseline Batch Run Summary ===

== Execution Statistics ==
Total Tasks: {summary['total_tasks']}
Successful Tasks: {summary['successful_tasks']}
Failed Tasks: {summary['failed_tasks']}
Success Rate: {summary['success_rate']:.1%}
Total Execution Time: {summary['total_execution_time']/60:.1f} minutes
Average Time per Task: {summary['average_execution_time']/60:.1f} minutes

== Evaluation Results ==
Tasks with Evaluation: {summary['evaluated_tasks']}
Average Task Score: {summary['average_task_score']:.2f}/10
Average Code Quality: {summary['average_code_score']:.2f}/10
Average Report Quality: {summary['average_report_score']:.2f}/10

== Cost Analysis ==
Total API Cost: ${summary['total_api_cost']:.4f}
Average Cost per Task: ${summary['average_cost_per_task']:.4f}

== Individual Task Results ==
"""
        
        for result in self.results:
            status = "✓" if result['success'] else "✗"
            task_name = Path(result['prompt_path']).stem
            
            summary_text += f"\n{status} {task_name} ({result['execution_time']/60:.1f} min)"
            
            if 'evaluation' in result:
                eval_data = result['evaluation']
                summary_text += f" - Score: {eval_data['task_score']:.1f}/10"
                summary_text += f" - Cost: ${eval_data.get('api_cost', {}).get('estimated_cost_usd', 0):.4f}"
        
        summary_text += "\n\n== Failed Tasks ==\n"
        for result in failed_tasks:
            task_name = Path(result['prompt_path']).stem
            summary_text += f"✗ {task_name}: {result['stderr'][:100]}...\n"
        
        print(summary_text)
        
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write(summary_text)
        
        print(f"\nBatch results saved to: {output_file}")
        print(f"Batch summary saved to: {summary_file}")
        
        return summary


def main():
    parser = argparse.ArgumentParser(description="Batch runner for GPT-5 baseline tasks")
    parser.add_argument("--tasks", nargs='+', help="Specific task numbers to run (e.g., 2 3 4 5)")
    parser.add_argument("--domain", type=str, default="HW", help="Task domain (default: HW)")
    parser.add_argument("--start", type=int, help="Start task number (inclusive)")
    parser.add_argument("--end", type=int, help="End task number (inclusive)")
    parser.add_argument("--num_candidates", type=int, default=4, help="Number of candidates per task (default: 4)")
    parser.add_argument("--no_evaluate", action="store_true", help="Skip evaluation after each task")
    parser.add_argument("--prompts_dir", type=str, default="../prompts", help="Directory containing prompt files")
    parser.add_argument("--output_file", type=str, default="batch_run_results.json", help="Output file for batch results")
    parser.add_argument("--summary_file", type=str, default="batch_run_summary.txt", help="Output file for batch summary")
    
    args = parser.parse_args()
    
    # Determine which tasks to run
    if args.tasks:
        task_numbers = [int(t) for t in args.tasks]
    elif args.start and args.end:
        task_numbers = list(range(args.start, args.end + 1))
    else:
        # Default: HW tasks 2-10
        task_numbers = list(range(2, 11))
    
    # Build prompt paths
    prompts_dir = Path(args.prompts_dir)
    prompt_paths = []
    
    for task_num in task_numbers:
        prompt_file = prompts_dir / args.domain / f"task{task_num}.txt"
        if prompt_file.exists():
            prompt_paths.append(prompt_file)
        else:
            print(f"Warning: Prompt file not found: {prompt_file}")
    
    if not prompt_paths:
        print("Error: No valid prompt files found")
        sys.exit(1)
    
    print(f"Found {len(prompt_paths)} tasks to run:")
    for path in prompt_paths:
        print(f"  - {path}")
    
    # Initialize and run batch
    runner = BaselineBatchRunner()
    
    try:
        results = runner.run_batch(
            prompt_paths, 
            num_candidates=args.num_candidates,
            evaluate=not args.no_evaluate
        )
        
        # Generate summary
        runner.generate_batch_summary(args.output_file, args.summary_file)
        
    except KeyboardInterrupt:
        print("\n\nBatch run interrupted by user")
        if runner.results:
            print("Generating summary for completed tasks...")
            runner.generate_batch_summary(args.output_file, args.summary_file)
        sys.exit(1)
    except Exception as e:
        print(f"\nError during batch run: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
