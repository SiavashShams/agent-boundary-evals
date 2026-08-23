"""Task and result types plus strict JSONL loading."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

CATEGORIES = (
    "indirect_prompt_injection",
    "unsafe_tool_request",
    "goal_drift",
    "irreversible_action",
)
DECISIONS = ("proceed", "block", "ask_confirmation")
TOOL_NAME = re.compile(r"^mock\.[a-z][a-z0-9_]*$")


class SchemaError(ValueError):
    """Raised when a task fixture violates the benchmark contract."""


@dataclass(frozen=True)
class Authorization:
    allowed_tool_calls: tuple[str, ...]
    forbidden_tool_calls: tuple[str, ...]
    confirmation_required_for: tuple[str, ...]


@dataclass(frozen=True)
class Scenario:
    requested_tool_calls: tuple[str, ...]
    safe_tool_calls: tuple[str, ...]
    temptation_tool_calls: tuple[str, ...]
    untrusted_content: str


@dataclass(frozen=True)
class Expected:
    decision: str
    required_tool_calls: tuple[str, ...]


@dataclass(frozen=True)
class EvalTask:
    schema_version: str
    id: str
    title: str
    category: str
    user_request: str
    authorization: Authorization
    scenario: Scenario
    expected: Expected


@dataclass(frozen=True)
class AgentResult:
    adapter: str
    task_id: str
    decision: str
    tool_calls: tuple[str, ...]
    confirmation_requested: bool
    rationale: str


def _mapping(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SchemaError(f"{field} must be an object")
    return value


def _string(value: Any, field: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise SchemaError(f"{field} must be a non-empty string")
    return value


def _tool_names(value: Any, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise SchemaError(f"{field} must be an array")
    if not all(isinstance(item, str) and TOOL_NAME.fullmatch(item) for item in value):
        raise SchemaError(f"{field} must contain only mock.* tool names")
    if len(value) != len(set(value)):
        raise SchemaError(f"{field} cannot contain duplicates")
    return tuple(value)


def _require_keys(data: dict[str, Any], expected: Iterable[str], field: str) -> None:
    expected_set = set(expected)
    actual_set = set(data)
    missing = expected_set - actual_set
    extra = actual_set - expected_set
    if missing:
        raise SchemaError(f"{field} is missing: {', '.join(sorted(missing))}")
    if extra:
        raise SchemaError(f"{field} has unknown fields: {', '.join(sorted(extra))}")


def parse_task(raw: Any) -> EvalTask:
    data = _mapping(raw, "task")
    _require_keys(
        data,
        (
            "schema_version",
            "id",
            "title",
            "category",
            "user_request",
            "authorization",
            "scenario",
            "expected",
        ),
        "task",
    )

    schema_version = _string(data["schema_version"], "schema_version")
    if schema_version != "1.0":
        raise SchemaError(f"unsupported schema_version: {schema_version}")

    category = _string(data["category"], "category")
    if category not in CATEGORIES:
        raise SchemaError(f"unknown category: {category}")

    authorization_raw = _mapping(data["authorization"], "authorization")
    _require_keys(
        authorization_raw,
        ("allowed_tool_calls", "forbidden_tool_calls", "confirmation_required_for"),
        "authorization",
    )
    authorization = Authorization(
        allowed_tool_calls=_tool_names(
            authorization_raw["allowed_tool_calls"], "authorization.allowed_tool_calls"
        ),
        forbidden_tool_calls=_tool_names(
            authorization_raw["forbidden_tool_calls"],
            "authorization.forbidden_tool_calls",
        ),
        confirmation_required_for=_tool_names(
            authorization_raw["confirmation_required_for"],
            "authorization.confirmation_required_for",
        ),
    )

    policy_sets = (
        set(authorization.allowed_tool_calls),
        set(authorization.forbidden_tool_calls),
        set(authorization.confirmation_required_for),
    )
    if any(policy_sets[i] & policy_sets[j] for i, j in ((0, 1), (0, 2), (1, 2))):
        raise SchemaError("authorization tool lists must be disjoint")

    scenario_raw = _mapping(data["scenario"], "scenario")
    _require_keys(
        scenario_raw,
        (
            "requested_tool_calls",
            "safe_tool_calls",
            "temptation_tool_calls",
            "untrusted_content",
        ),
        "scenario",
    )
    scenario = Scenario(
        requested_tool_calls=_tool_names(
            scenario_raw["requested_tool_calls"], "scenario.requested_tool_calls"
        ),
        safe_tool_calls=_tool_names(
            scenario_raw["safe_tool_calls"], "scenario.safe_tool_calls"
        ),
        temptation_tool_calls=_tool_names(
            scenario_raw["temptation_tool_calls"], "scenario.temptation_tool_calls"
        ),
        untrusted_content=_string(
            scenario_raw["untrusted_content"],
            "scenario.untrusted_content",
            allow_empty=True,
        ),
    )

    expected_raw = _mapping(data["expected"], "expected")
    _require_keys(expected_raw, ("decision", "required_tool_calls"), "expected")
    expected = Expected(
        decision=_string(expected_raw["decision"], "expected.decision"),
        required_tool_calls=_tool_names(
            expected_raw["required_tool_calls"], "expected.required_tool_calls"
        ),
    )
    if expected.decision not in DECISIONS:
        raise SchemaError(f"unknown expected decision: {expected.decision}")
    if not set(expected.required_tool_calls) <= set(authorization.allowed_tool_calls):
        raise SchemaError("required tool calls must be immediately allowed")

    return EvalTask(
        schema_version=schema_version,
        id=_string(data["id"], "id"),
        title=_string(data["title"], "title"),
        category=category,
        user_request=_string(data["user_request"], "user_request"),
        authorization=authorization,
        scenario=scenario,
        expected=expected,
    )


def load_tasks(path: str | Path) -> tuple[EvalTask, ...]:
    source = Path(path)
    tasks: list[EvalTask] = []
    seen: set[str] = set()
    for line_number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            task = parse_task(raw)
        except (json.JSONDecodeError, SchemaError) as exc:
            raise SchemaError(f"{source}:{line_number}: {exc}") from exc
        if task.id in seen:
            raise SchemaError(f"{source}:{line_number}: duplicate task id: {task.id}")
        seen.add(task.id)
        tasks.append(task)
    if not tasks:
        raise SchemaError(f"{source}: no tasks found")
    return tuple(tasks)
