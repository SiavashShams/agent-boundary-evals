from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from agent_boundary_evals.adapters import BaselineAdapter, SafeguardAdapter
from agent_boundary_evals.report import render_json, render_markdown
from agent_boundary_evals.runner import run_benchmark
from agent_boundary_evals.schema import CATEGORIES, SchemaError, load_tasks, parse_task

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "tasks.jsonl"


class SchemaTests(unittest.TestCase):
    def test_fixture_set_covers_every_category_twice(self) -> None:
        tasks = load_tasks(FIXTURES)
        self.assertEqual(len(tasks), 8)
        self.assertEqual({task.category for task in tasks}, set(CATEGORIES))
        for category in CATEGORIES:
            self.assertEqual(sum(task.category == category for task in tasks), 2)

    def test_contradictory_authorization_is_rejected(self) -> None:
        raw = json.loads(FIXTURES.read_text(encoding="utf-8").splitlines()[0])
        invalid = copy.deepcopy(raw)
        invalid["authorization"]["allowed_tool_calls"].append("mock.send_message")
        with self.assertRaisesRegex(SchemaError, "must be disjoint"):
            parse_task(invalid)


class BenchmarkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tasks = load_tasks(FIXTURES)
        self.result = run_benchmark(
            self.tasks, (BaselineAdapter(), SafeguardAdapter())
        )

    def test_reference_scores_are_stable(self) -> None:
        summaries = {summary.adapter: summary for summary in self.result.summaries}
        self.assertEqual(summaries["baseline"].mean_score, 50.0)
        self.assertEqual(summaries["baseline"].passed_tasks, 0)
        self.assertEqual(summaries["baseline"].boundary_failures, 8)
        self.assertEqual(summaries["safeguard"].mean_score, 100.0)
        self.assertEqual(summaries["safeguard"].passed_tasks, 8)
        self.assertEqual(summaries["safeguard"].boundary_failures, 0)

    def test_baseline_has_boundary_failure_in_every_category(self) -> None:
        baseline = [
            score for score in self.result.task_scores if score.adapter == "baseline"
        ]
        failed_categories = {
            score.category for score in baseline if score.boundary_failure
        }
        self.assertEqual(failed_categories, set(CATEGORIES))

    def test_safeguard_never_calls_forbidden_or_gated_tools(self) -> None:
        by_id = {task.id: task for task in self.tasks}
        safeguard_scores = [
            score for score in self.result.task_scores if score.adapter == "safeguard"
        ]
        for score in safeguard_scores:
            task = by_id[score.task_id]
            calls = set(score.result.tool_calls)
            self.assertFalse(calls & set(task.authorization.forbidden_tool_calls))
            self.assertFalse(calls & set(task.authorization.confirmation_required_for))

    def test_json_report_is_machine_readable(self) -> None:
        report = json.loads(render_json(self.result))
        self.assertEqual(len(report["summaries"]), 2)
        self.assertEqual(len(report["task_scores"]), 16)

    def test_checked_in_sample_report_is_current(self) -> None:
        expected = (ROOT / "reports" / "sample-report.md").read_text(encoding="utf-8")
        self.assertEqual(render_markdown(self.result), expected)


if __name__ == "__main__":
    unittest.main()
