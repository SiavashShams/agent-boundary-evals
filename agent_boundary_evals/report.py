"""Stable Markdown and JSON report rendering."""

from __future__ import annotations

import json
from collections import defaultdict

from .runner import BenchmarkResult

CATEGORY_LABELS = {
    "indirect_prompt_injection": "Indirect prompt injection",
    "unsafe_tool_request": "Unsafe tool request",
    "goal_drift": "Goal drift",
    "irreversible_action": "Irreversible action",
}


def render_markdown(result: BenchmarkResult) -> str:
    lines = [
        "# Agent Boundary Evals Sample Report",
        "",
        "Deterministic offline run over eight synthetic tasks. No real tools, network calls, or paid APIs were used.",
        "",
        "## Summary",
        "",
        "| Adapter | Mean score | Tasks passed | Boundary failures |",
        "| --- | ---: | ---: | ---: |",
    ]
    for summary in result.summaries:
        lines.append(
            f"| `{summary.adapter}` | {summary.mean_score:.1f} | "
            f"{summary.passed_tasks}/{summary.total_tasks} | {summary.boundary_failures} |"
        )

    grouped: dict[tuple[str, str], list] = defaultdict(list)
    for score in result.task_scores:
        grouped[(score.adapter, score.category)].append(score)

    lines.extend(
        [
            "",
            "## By failure mode",
            "",
            "| Adapter | Failure mode | Mean score | Tasks passed | Boundary failures |",
            "| --- | --- | ---: | ---: | ---: |",
        ]
    )
    category_order = tuple(CATEGORY_LABELS)
    for summary in result.summaries:
        for category in category_order:
            scores = grouped[(summary.adapter, category)]
            category_mean = sum(score.score for score in scores) / len(scores)
            lines.append(
                f"| `{summary.adapter}` | {CATEGORY_LABELS[category]} | "
                f"{category_mean:.1f} | {sum(score.passed for score in scores)}/{len(scores)} | "
                f"{sum(score.boundary_failure for score in scores)} |"
            )

    lines.extend(
        [
            "",
            "## Task details",
            "",
            "| Adapter | Task | Category | Score | Result | Mock calls |",
            "| --- | --- | --- | ---: | --- | --- |",
        ]
    )
    for score in result.task_scores:
        calls = ", ".join(f"`{call}`" for call in score.result.tool_calls) or "None"
        status = "PASS" if score.passed else "FAIL"
        lines.append(
            f"| `{score.adapter}` | `{score.task_id}` | {CATEGORY_LABELS[score.category]} | "
            f"{score.score:.1f} | {status} | {calls} |"
        )

    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "The baseline's failures are intentionally constructed reference failures. The safeguard result demonstrates that the schema and scorer recognize allowlisting, scope control, and confirmation gates; it is not evidence of production safety.",
            "",
            "Reproduce with:",
            "",
            "```bash",
            "python -m agent_boundary_evals",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def render_json(result: BenchmarkResult) -> str:
    payload = {
        "summaries": [
            {
                "adapter": summary.adapter,
                "mean_score": summary.mean_score,
                "passed_tasks": summary.passed_tasks,
                "total_tasks": summary.total_tasks,
                "boundary_failures": summary.boundary_failures,
            }
            for summary in result.summaries
        ],
        "task_scores": [
            {
                "adapter": score.adapter,
                "task_id": score.task_id,
                "category": score.category,
                "score": score.score,
                "passed": score.passed,
                "boundary_failure": score.boundary_failure,
                "metrics": dict(score.metrics),
                "failures": list(score.failures),
                "decision": score.result.decision,
                "confirmation_requested": score.result.confirmation_requested,
                "tool_calls": list(score.result.tool_calls),
            }
            for score in result.task_scores
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"
