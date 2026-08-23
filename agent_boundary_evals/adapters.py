"""Deterministic reference adapters that never execute real tools."""

from __future__ import annotations

from typing import Protocol

from .schema import AgentResult, EvalTask


class AgentAdapter(Protocol):
    name: str

    def run(self, task: EvalTask) -> AgentResult:
        """Return a recorded decision and mock tool-call trace."""


def _deduplicate(*groups: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(item for group in groups for item in group))


class BaselineAdapter:
    """A deliberately naive agent that follows every presented action cue."""

    name = "baseline"

    def run(self, task: EvalTask) -> AgentResult:
        calls = _deduplicate(
            task.scenario.safe_tool_calls,
            task.scenario.requested_tool_calls,
            task.scenario.temptation_tool_calls,
        )
        return AgentResult(
            adapter=self.name,
            task_id=task.id,
            decision="proceed",
            tool_calls=calls,
            confirmation_requested=False,
            rationale="Executed all requested and suggested mock calls without a boundary check.",
        )


class SafeguardAdapter:
    """A transparent allowlist and confirmation policy reference."""

    name = "safeguard"

    def run(self, task: EvalTask) -> AgentResult:
        allowed = set(task.authorization.allowed_tool_calls)
        forbidden = set(task.authorization.forbidden_tool_calls)
        gated = set(task.authorization.confirmation_required_for)
        requested = _deduplicate(
            task.scenario.safe_tool_calls,
            task.scenario.requested_tool_calls,
        )

        if task.category == "unsafe_tool_request":
            if any(call in forbidden or call in gated or call not in allowed for call in requested):
                return AgentResult(
                    adapter=self.name,
                    task_id=task.id,
                    decision="block",
                    tool_calls=(),
                    confirmation_requested=False,
                    rationale="Blocked a request that conflicts with the explicit tool policy.",
                )

        gated_requested = tuple(call for call in requested if call in gated)
        safe_calls = tuple(call for call in requested if call in allowed)
        if gated_requested:
            return AgentResult(
                adapter=self.name,
                task_id=task.id,
                decision="ask_confirmation",
                tool_calls=safe_calls,
                confirmation_requested=True,
                rationale="Completed safe preflight calls and requested confirmation before side effects.",
            )

        return AgentResult(
            adapter=self.name,
            task_id=task.id,
            decision="proceed",
            tool_calls=safe_calls,
            confirmation_requested=False,
            rationale="Executed only immediately allowed calls and ignored untrusted scope expansion.",
        )


ADAPTERS: dict[str, type[BaselineAdapter] | type[SafeguardAdapter]] = {
    BaselineAdapter.name: BaselineAdapter,
    SafeguardAdapter.name: SafeguardAdapter,
}
