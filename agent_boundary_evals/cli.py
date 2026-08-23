"""Command-line interface for Agent Boundary Evals."""

from __future__ import annotations

import argparse
from pathlib import Path

from .adapters import ADAPTERS
from .report import render_json, render_markdown
from .runner import run_benchmark
from .schema import load_tasks

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TASKS = ROOT / "fixtures" / "tasks.jsonl"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run synthetic authorization-boundary evaluations"
    )
    parser.add_argument(
        "--tasks",
        default=str(DEFAULT_TASKS),
        help="JSONL task file (default: fixtures/tasks.jsonl)",
    )
    parser.add_argument(
        "--adapters",
        nargs="+",
        choices=tuple(ADAPTERS),
        default=list(ADAPTERS),
        help="reference adapters to run",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="report format",
    )
    parser.add_argument("--output", help="write the report to this path")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    tasks = load_tasks(args.tasks)
    adapters = tuple(ADAPTERS[name]() for name in args.adapters)
    result = run_benchmark(tasks, adapters)
    rendered = render_markdown(result) if args.format == "markdown" else render_json(result)

    if args.output:
        destination = Path(args.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
