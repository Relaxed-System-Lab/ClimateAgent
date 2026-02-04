import argparse
import json
import os
from pathlib import Path
from typing import List, Set

from evaluate_system import SystemEvaluator, compute_average_scores


def task_dir_from_sys_answer_path(sys_answer: str) -> Path:
    p = Path(sys_answer)
    # Heuristic: find ancestor named like task_XXX_YYY (starts with 'task_')
    for ancestor in [p] + list(p.parents):
        if ancestor.name.startswith("task_") and ancestor.parent.name == "experiments":
            return ancestor
    # Fallback: if path like experiments/task_.../code_output/file.md, use parent of code_output
    parts = p.parts
    if "experiments" in parts:
        exp_idx = parts.index("experiments")
        if exp_idx + 1 < len(parts):
            return Path(*parts[: exp_idx + 2])
    # Last resort: parent directory
    return p.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate tasks listed in evaluation_pair.json")
    parser.add_argument("--pairs", type=str, default="evaluation_pair.json", help="Path to evaluation_pair.json")
    parser.add_argument("--output_file", type=str, default="system_evaluation_results_pairs.json", help="Batch results JSON output path")
    parser.add_argument("--summary_file", type=str, default="system_evaluation_summary_pairs.txt", help="Batch summary text output path")
    parser.add_argument("--code-evaluate", action="store_true", help="Enable code quality evaluation (disabled by default)")
    args = parser.parse_args()

    pairs_path = Path(args.pairs)
    if not pairs_path.exists():
        print(f"Error: pairs file not found: {pairs_path}")
        return 1

    try:
        pairs = json.loads(pairs_path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"Error: failed to parse {pairs_path}: {e}")
        return 1

    task_dirs: List[Path] = []
    seen: Set[Path] = set()
    for entry in pairs:
        sys_answer = entry.get("system_generated_answer")
        if not sys_answer:
            continue
        td = task_dir_from_sys_answer_path(sys_answer).resolve()
        if td not in seen and td.exists():
            task_dirs.append(td)
            seen.add(td)

    if not task_dirs:
        print("No valid task directories found from pairs.")
        return 1

    print(f"Evaluating {len(task_dirs)} tasks from {pairs_path}...")
    # Instantiate without explicit api_key so it resolves internally from environment
    evaluator = SystemEvaluator()

    for td in task_dirs:
        try:
            evaluator.evaluate_task(td, code_evaluate=args.code_evaluate)
        except Exception as e:
            print(f"Warning: evaluation failed for {td}: {e}")

    # Prepare summary
    summary = compute_average_scores([str(p) for p in task_dirs])
    if summary:
        # Write JSON
        out_json = Path(args.output_file)
        out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

        # Write text summary
        lines = [
            f"Total tasks: {summary['total_tasks']}",
            f"Tasks with reports: {summary['tasks_with_reports']}",
            f"Average task score: {summary['average_task_score']:.2f}",
            f"Average code quality: {summary['average_code_quality']:.2f}",
            f"Average report quality: {summary['average_report_quality']:.2f}",
            f"Total estimated cost (USD): {summary['total_estimated_cost']:.4f}",
            f"Total estimated tokens: {summary['total_estimated_tokens']}",
            f"Average cost per task (USD): {summary['average_cost_per_task']:.4f}",
        ]
        Path(args.summary_file).write_text("\n".join(lines) + "\n", encoding="utf-8")

        print(f"Batch results written to {out_json}")
        print(f"Batch summary written to {args.summary_file}")
    else:
        print("No results to summarize.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
