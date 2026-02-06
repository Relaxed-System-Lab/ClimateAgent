#!/usr/bin/env python3
import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence


DEFAULT_AGENTS: Sequence[str] = (
    "planning_agent",
    "programming_agent",
    "visualization_agent",
)


def _safe_int(value: Any) -> int:
    try:
        return int(value)
    except Exception:
        return 0


def _infer_task_label(task_dir: Path) -> str:
    m = re.match(r"^task_([A-Za-z]+)_(\d+)_no_context$", task_dir.name)
    if m:
        return f"{m.group(1)}{m.group(2)}"
    return task_dir.name


@dataclass(frozen=True)
class AgentMetrics:
    subtasks: int
    calls: int
    input_tokens: int
    output_tokens: int
    duration_ms: int


def _load_token_usage(token_usage_path: Path) -> Dict[str, Any]:
    return json.loads(token_usage_path.read_text(encoding="utf-8"))


def _compute_agent_metrics(token_usage: Dict[str, Any], agent: str) -> AgentMetrics:
    subtasks = sum(
        1 for st in (token_usage.get("subtasks") or {}).values() if st.get("agent") == agent
    )

    by_agent = ((token_usage.get("summary") or {}).get("by_agent") or {}).get(agent) or {}
    calls = _safe_int(by_agent.get("calls"))
    input_tokens = _safe_int(by_agent.get("input_tokens"))
    output_tokens = _safe_int(by_agent.get("output_tokens"))

    duration_ms = 0
    for ev in token_usage.get("events") or []:
        if ev.get("agent") != agent:
            continue
        duration_ms += _safe_int(ev.get("duration_ms"))

    return AgentMetrics(
        subtasks=subtasks,
        calls=calls,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        duration_ms=duration_ms,
    )


def _task_dir_to_token_usage_path(task_dir: Path) -> Path:
    return task_dir / "code_output" / "token_usage.json"


def _discover_task_dirs(experiments_dir: Path) -> List[Path]:
    return sorted([p for p in experiments_dir.iterdir() if p.is_dir() and p.name.startswith("task_")])


def _write_tsv(
    rows: Iterable[Dict[str, Any]],
    agents: Sequence[str],
    out_path: Path,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    metric_names = ("agent subtasks number", "invoke times", "input_tokens", "output_tokens", "duration_ms")

    header_1 = ["task"]
    for agent in agents:
        header_1.extend([agent, "", "", "", ""])

    header_2 = ["task"]
    for _ in agents:
        header_2.extend(metric_names)

    with out_path.open("w", encoding="utf-8", newline="") as f:
        f.write("\t".join(header_1) + "\n")
        f.write("\t".join(header_2) + "\n")

        for row in rows:
            values: List[str] = [str(row["task"])]
            for agent in agents:
                m: AgentMetrics = row[agent]
                values.extend(
                    [
                        str(m.subtasks),
                        str(m.calls),
                        str(m.input_tokens),
                        str(m.output_tokens),
                        str(m.duration_ms),
                    ]
                )
            f.write("\t".join(values) + "\n")


def _write_csv(
    rows: Iterable[Dict[str, Any]],
    agents: Sequence[str],
    out_path: Path,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = ["task"]
    for agent in agents:
        fieldnames.extend(
            [
                f"{agent}_subtasks",
                f"{agent}_calls",
                f"{agent}_input_tokens",
                f"{agent}_output_tokens",
                f"{agent}_duration_ms",
            ]
        )

    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            flat: Dict[str, Any] = {"task": row["task"]}
            for agent in agents:
                m: AgentMetrics = row[agent]
                flat[f"{agent}_subtasks"] = m.subtasks
                flat[f"{agent}_calls"] = m.calls
                flat[f"{agent}_input_tokens"] = m.input_tokens
                flat[f"{agent}_output_tokens"] = m.output_tokens
                flat[f"{agent}_duration_ms"] = m.duration_ms
            writer.writerow(flat)


def _print_tsv_to_stdout(rows: Iterable[Dict[str, Any]], agents: Sequence[str]) -> None:
    metric_names = ("agent subtasks number", "invoke times", "input_tokens", "output_tokens", "duration_ms")

    header_1 = ["task"]
    for agent in agents:
        header_1.extend([agent, "", "", "", ""])
    header_2 = ["task"]
    for _ in agents:
        header_2.extend(metric_names)

    print("\t".join(header_1))
    print("\t".join(header_2))

    for row in rows:
        values: List[str] = [str(row["task"])]
        for agent in agents:
            m: AgentMetrics = row[agent]
            values.extend(
                [
                    str(m.subtasks),
                    str(m.calls),
                    str(m.input_tokens),
                    str(m.output_tokens),
                    str(m.duration_ms),
                ]
            )
        print("\t".join(values))


def main(argv: List[str] | None = None) -> int:
    script_dir = Path(__file__).resolve().parent
    new_approach_dir = script_dir.parent
    default_experiments_dir = new_approach_dir / "experiments"

    parser = argparse.ArgumentParser(
        description=(
            "Summarize per-agent token usage from experiment task directories "
            "(expects code_output/token_usage.json in each task folder)."
        )
    )
    parser.add_argument(
        "--experiments_dir",
        type=str,
        default=str(default_experiments_dir),
        help=f"Experiments directory (default: {default_experiments_dir})",
    )
    parser.add_argument(
        "--task_dirs",
        nargs="*",
        default=None,
        help=(
            "Task directories to summarize (default: auto-discover under experiments_dir). "
            "Example: ../experiments/task_AR_1_no_context"
        ),
    )
    parser.add_argument(
        "--agents",
        nargs="*",
        default=list(DEFAULT_AGENTS),
        help="Agents to include (default: planning_agent programming_agent visualization_agent).",
    )
    parser.add_argument(
        "--output_tsv",
        type=str,
        default="",
        help="Optional TSV output path (tab-separated, with grouped header).",
    )
    parser.add_argument(
        "--output_csv",
        type=str,
        default="",
        help="Optional CSV output path (one header row, agent-prefixed columns).",
    )
    parser.add_argument(
        "--no_stdout",
        action="store_true",
        help="Do not print TSV to stdout.",
    )

    args = parser.parse_args(argv)

    experiments_dir = Path(args.experiments_dir).resolve()
    if not experiments_dir.exists():
        print(f"Error: experiments_dir not found: {experiments_dir}", file=sys.stderr)
        return 1

    task_dirs: List[Path]
    if args.task_dirs is None or len(args.task_dirs) == 0:
        task_dirs = _discover_task_dirs(experiments_dir)
    else:
        task_dirs = [Path(p).resolve() for p in args.task_dirs]

    agents = list(args.agents)

    rows: List[Dict[str, Any]] = []
    for task_dir in task_dirs:
        token_usage_path = _task_dir_to_token_usage_path(task_dir)
        if not token_usage_path.exists():
            print(f"Warning: missing token_usage.json: {token_usage_path}", file=sys.stderr)
            continue
        try:
            token_usage = _load_token_usage(token_usage_path)
        except Exception as e:
            print(f"Warning: failed to parse {token_usage_path}: {e}", file=sys.stderr)
            continue

        row: Dict[str, Any] = {"task": _infer_task_label(task_dir)}
        for agent in agents:
            row[agent] = _compute_agent_metrics(token_usage, agent)
        rows.append(row)

    # Keep stable, human-readable ordering.
    def _sort_key(r: Dict[str, Any]) -> str:
        task = str(r.get("task") or "")
        return (task[:3].upper(), task)

    rows.sort(key=_sort_key)

    if not args.no_stdout:
        _print_tsv_to_stdout(rows, agents)

    if args.output_tsv:
        _write_tsv(rows, agents, Path(args.output_tsv).resolve())

    if args.output_csv:
        _write_csv(rows, agents, Path(args.output_csv).resolve())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
