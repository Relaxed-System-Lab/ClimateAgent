"""
Batch runner for GPT-5 baseline evaluation on Climate-Workflow-85 benchmark.
"""

import os
import json
import argparse
import time
from pathlib import Path
from datetime import datetime
from test_gpt5_baseline import GPT5Baseline

def get_all_prompt_files(prompts_dir):
    """
    Get all prompt files organized by domain.
    
    Args:
        prompts_dir: Path to the prompts directory
        
    Returns:
        dict: {domain: [task_files]}
    """
    prompts_path = Path(prompts_dir)
    domains = {}
    
    for domain_dir in prompts_path.iterdir():
        if domain_dir.is_dir():
            domain_name = domain_dir.name
            task_files = []
            
            for task_file in domain_dir.glob("task*.txt"):
                task_files.append(task_file)
            
            if task_files:
                # Sort by task number
                task_files.sort(key=lambda x: int(x.stem.replace('task', '')))
                domains[domain_name] = task_files
    
    return domains

def run_benchmark(prompts_dir, output_base_dir, model="gpt-5", api_key=None, 
                 selected_domains=None, selected_tasks=None, max_tasks_per_domain=None):
    """
    Run GPT-5 baseline on the full Climate-Workflow-85 benchmark.
    
    Args:
        prompts_dir: Directory containing prompt files
        output_base_dir: Base directory for all results
        model: GPT model to use
        api_key: OpenAI API key
        selected_domains: List of specific domains to run (None = all)
        selected_tasks: List of specific task numbers to run (None = all)
        max_tasks_per_domain: Maximum tasks per domain (None = all)
    """
    # Create base output directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = Path(output_base_dir) / f"gpt5_benchmark_{timestamp}"
    run_dir.mkdir(parents=True, exist_ok=True)
    
    # Initialize baseline
    baseline = GPT5Baseline(model=model, api_key=api_key)
    
    # Get all prompt files
    domains = get_all_prompt_files(prompts_dir)
    
    # Filter domains if specified
    if selected_domains:
        domains = {k: v for k, v in domains.items() if k in selected_domains}
    
    # Track results
    benchmark_results = {
        "timestamp": timestamp,
        "model": model,
        "total_tasks": 0,
        "successful_tasks": 0,
        "failed_tasks": 0,
        "domains": {},
        "execution_summary": {}
    }
    
    total_start_time = time.time()
    
    print(f"Starting GPT-5 benchmark evaluation...")
    print(f"Model: {model}")
    print(f"Domains: {list(domains.keys())}")
    print(f"Output directory: {run_dir}")
    print("=" * 60)
    
    for domain_name, task_files in domains.items():
        print(f"\nProcessing domain: {domain_name}")
        print(f"Tasks found: {len(task_files)}")
        
        # Filter tasks if specified
        if selected_tasks:
            task_files = [f for f in task_files if int(f.stem.replace('task', '')) in selected_tasks]
        
        # Limit tasks per domain if specified
        if max_tasks_per_domain:
            task_files = task_files[:max_tasks_per_domain]
        
        domain_dir = run_dir / domain_name
        domain_dir.mkdir(exist_ok=True)
        
        domain_results = {
            "total_tasks": len(task_files),
            "successful_tasks": 0,
            "failed_tasks": 0,
            "tasks": {}
        }
        
        for i, task_file in enumerate(task_files, 1):
            task_name = task_file.stem
            print(f"  [{i}/{len(task_files)}] Running {task_name}...")
            
            # Read task prompt
            with open(task_file, 'r', encoding='utf-8') as f:
                task_prompt = f.read().strip()
            
            # Create task output directory
            task_output_dir = domain_dir / task_name
            
            # Run the task
            start_time = time.time()
            try:
                result = baseline.run_task(
                    task_prompt, 
                    output_dir=task_output_dir, 
                    num_candidates=5,
                    prompt_path=str(task_file)
                )
                end_time = time.time()
                
                task_result = {
                    "success": result["execution_rate"] > 0,
                    "execution_time": end_time - start_time,
                    "output_dir": str(task_output_dir),
                    "prompt_file": str(task_file),
                    "execution_rate": result["execution_rate"],
                    "generation_success_rate": result["generation_success_rate"],
                    "num_candidates": result["num_candidates"],
                    "successful_candidate_id": result["successful_candidate_id"],
                    "report_generated": result["report_generated"],
                    "total_tokens": result["total_tokens"]
                }
                
                if result["execution_rate"] > 0:
                    domain_results["successful_tasks"] += 1
                    benchmark_results["successful_tasks"] += 1
                    print(f"    ✓ Completed in {end_time - start_time:.1f}s (candidate {result['successful_candidate_id'] + 1} succeeded)")
                else:
                    domain_results["failed_tasks"] += 1
                    benchmark_results["failed_tasks"] += 1
                    print(f"    ✗ Failed: All {result['num_candidates']} candidates failed to execute")
                
            except Exception as e:
                end_time = time.time()
                domain_results["failed_tasks"] += 1
                benchmark_results["failed_tasks"] += 1
                task_result = {
                    "success": False,
                    "execution_time": end_time - start_time,
                    "output_dir": str(task_output_dir),
                    "prompt_file": str(task_file),
                    "error": str(e),
                    "execution_rate": 0.0,
                    "generation_success_rate": 0.0,
                    "num_candidates": 5,
                    "successful_candidate_id": None,
                    "report_generated": False,
                    "total_tokens": 0
                }
                print(f"    ✗ Exception: {str(e)}")
            
            domain_results["tasks"][task_name] = task_result
            benchmark_results["total_tasks"] += 1
            
            # Small delay to avoid hitting API rate limits
            time.sleep(2)
        
        benchmark_results["domains"][domain_name] = domain_results
        
        print(f"  Domain {domain_name} completed: {domain_results['successful_tasks']}/{domain_results['total_tasks']} successful")
    
    total_end_time = time.time()
    total_execution_time = total_end_time - total_start_time
    
    # Calculate summary statistics
    benchmark_results["execution_summary"] = {
        "total_execution_time": total_execution_time,
        "average_time_per_task": total_execution_time / max(benchmark_results["total_tasks"], 1),
        "success_rate": benchmark_results["successful_tasks"] / max(benchmark_results["total_tasks"], 1),
        "total_cost_estimate": "N/A - requires API cost tracking"
    }
    
    # Save benchmark results
    results_file = run_dir / "benchmark_results.json"
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(benchmark_results, f, indent=2)
    
    # Print final summary
    print("\n" + "=" * 60)
    print("BENCHMARK COMPLETED")
    print("=" * 60)
    print(f"Total tasks: {benchmark_results['total_tasks']}")
    print(f"Successful: {benchmark_results['successful_tasks']}")
    print(f"Failed: {benchmark_results['failed_tasks']}")
    print(f"Success rate: {benchmark_results['execution_summary']['success_rate']:.1%}")
    print(f"Total time: {total_execution_time:.1f} seconds")
    print(f"Average time per task: {benchmark_results['execution_summary']['average_time_per_task']:.1f} seconds")
    print(f"Results saved to: {results_file}")
    
    return benchmark_results

def main():
    parser = argparse.ArgumentParser(description="Run GPT-5 baseline on Climate-Workflow-85 benchmark")
    parser.add_argument('--prompts_dir', type=str, default='../prompts',
                       help='Directory containing prompt files (default: ../prompts)')
    parser.add_argument('--output_dir', type=str, default='./results',
                       help='Output directory for results (default: ./results)')
    parser.add_argument('--model', type=str, default='gpt-5',
                       help='GPT model to use (default: gpt-5)')
    parser.add_argument('--api_key', type=str, default=None,
                       help='OpenAI API key (default: uses OPENAI_API_KEY environment variable)')
    parser.add_argument('--domains', type=str, nargs='+', default=None,
                       help='Specific domains to run (e.g., AR DR EP). Default: all domains')
    parser.add_argument('--tasks', type=int, nargs='+', default=None,
                       help='Specific task numbers to run (e.g., 1 2 3). Default: all tasks')
    parser.add_argument('--max_tasks_per_domain', type=int, default=None,
                       help='Maximum number of tasks per domain (default: all)')
    parser.add_argument('--dry_run', action='store_true',
                       help='Show what would be run without actually running')
    
    args = parser.parse_args()
    
    # Validate prompts directory
    if not os.path.exists(args.prompts_dir):
        print(f"Error: Prompts directory not found: {args.prompts_dir}")
        return
    
    # Show what will be run
    domains = get_all_prompt_files(args.prompts_dir)
    
    if args.domains:
        domains = {k: v for k, v in domains.items() if k in args.domains}
    
    print("=" * 60)
    print("BENCHMARK CONFIGURATION")
    print("=" * 60)
    print(f"Model: {args.model}")
    print(f"Prompts directory: {args.prompts_dir}")
    print(f"Output directory: {args.output_dir}")
    print(f"Domains to run: {list(domains.keys())}")
    
    total_tasks = 0
    for domain_name, task_files in domains.items():
        if args.tasks:
            task_files = [f for f in task_files if int(f.stem.replace('task', '')) in args.tasks]
        if args.max_tasks_per_domain:
            task_files = task_files[:args.max_tasks_per_domain]
        total_tasks += len(task_files)
        print(f"  {domain_name}: {len(task_files)} tasks")
    
    print(f"Total tasks: {total_tasks}")
    
    if args.dry_run:
        print("\n[DRY RUN] - Use without --dry_run to actually execute")
        return
    
    # Confirm before running
    confirm = input(f"\nProceed with running {total_tasks} tasks? (y/N): ")
    if confirm.lower() != 'y':
        print("Cancelled.")
        return
    
    # Run the benchmark
    try:
        results = run_benchmark(
            prompts_dir=args.prompts_dir,
            output_base_dir=args.output_dir,
            model=args.model,
            api_key=args.api_key,
            selected_domains=args.domains,
            selected_tasks=args.tasks,
            max_tasks_per_domain=args.max_tasks_per_domain
        )
        
        print(f"\nBenchmark completed successfully!")
        
    except Exception as e:
        print(f"Error running benchmark: {e}")
        return

if __name__ == "__main__":
    main()
