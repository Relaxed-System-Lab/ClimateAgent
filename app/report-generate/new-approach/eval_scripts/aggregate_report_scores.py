import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Iterable, List, Dict, Any


def find_result_files(root: Path, filename: str = "evaluation_results.json") -> List[Path]:
    """Recursively find all evaluation result JSON files under root."""
    return sorted(root.rglob(filename))


def load_scores(result_path: Path) -> Dict[str, Any]:
    """Load a single evaluation_results.json and extract required fields.

    Returns a dict with keys: task_name, readability, scientific_rigor,
    completeness, visual_quality (values may be None if missing).
    """
    try:
        data = json.loads(result_path.read_text(encoding="utf-8"))
    except Exception as e:
        # If file can't be parsed, return a row with task inferred from folder and blanks
        task_name = result_path.parent.name
        return {
            "task_name": task_name,
            "readability": None,
            "scientific_rigor": None,
            "completeness": None,
            "visual_quality": None,
        }

    # Prefer explicit task_name, else infer from parent directory
    task_name = data.get("task_name") or result_path.parent.name

    detailed = (
        (data.get("report_quality") or {}).get("detailed_scores") or {}
    )

    def to_number(x):
        try:
            # Many scores are floats/ints already; if strings, try to cast
            return float(x)
        except Exception:
            return None

    return {
        "task_name": task_name,
        "readability": to_number(detailed.get("readability")),
        "scientific_rigor": to_number(detailed.get("scientific_rigor")),
        "completeness": to_number(detailed.get("completeness")),
        "visual_quality": to_number(detailed.get("visual_quality")),
    }


def write_csv(rows: Iterable[Dict[str, Any]], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "task_name",
        "readability",
        "scientific_rigor",
        "completeness",
        "visual_quality",
    ]
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Aggregate evaluation_results.json files into a CSV with columns: "
            "task_name, readability, scientific_rigor, completeness, visual_quality."
        )
    )
    parser.add_argument(
        "--root",
        type=str,
        default="baselines/copilot",
        help="Root directory to search for evaluation_results.json files (default: baselines/copilot)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="copilot_report_scores.csv",
        help="Output CSV file path (default: copilot_report_scores.csv)",
    )

    args = parser.parse_args(argv)

    root_path = Path(args.root).resolve()
    out_path = Path(args.output).resolve()

    if not root_path.exists():
        print(f"Error: root directory not found: {root_path}", file=sys.stderr)
        return 1

    result_files = find_result_files(root_path)
    if not result_files:
        print(f"Warning: No evaluation_results.json found under {root_path}")

    # Load rows and sort by task_name for readability
    rows = [load_scores(p) for p in result_files]
    rows.sort(key=lambda r: r.get("task_name") or "")

    write_csv(rows, out_path)
    # Print relative path if possible
    try:
        rel = out_path.relative_to(Path.cwd())
        print(f"CSV written: {rel}")
    except Exception:
        print(f"CSV written: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
