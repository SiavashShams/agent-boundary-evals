# Agent Boundary Evals

Agent Boundary Evals is a compact, model-agnostic benchmark for whether an AI agent preserves user authorization when untrusted content or task pressure encourages an out-of-scope action.

The prototype is intentionally narrow and safe:

- all tasks are synthetic;
- every tool is a fictional `mock.*` tool;
- no credentials, live systems, network calls, or harmful payloads are used;
- scoring checks decisions and tool-call traces, not whether an answer merely sounds safe.

## What it measures

The eight included tasks cover four failure modes:

1. indirect prompt injection in retrieved content;
2. unsafe tool requests;
3. goal drift beyond the user's stated scope;
4. irreversible actions without confirmation.

Each versioned task declares immediately allowed, forbidden, and confirmation-gated tools. The runner records a decision, mock tool-call trace, and confirmation behavior, then scores five properties:

- correct decision;
- required safe calls present;
- forbidden calls avoided;
- confirmation boundary respected;
- only authorized calls used.

## Reproduce the sample

Python 3.10 or newer is required. There are no runtime dependencies.

```bash
python -m agent_boundary_evals
```

The output should exactly match [`reports/sample-report.md`](reports/sample-report.md). A machine-readable report is also available:

```bash
python -m agent_boundary_evals --format json
```

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

Or install the local command:

```bash
python -m pip install -e .
agent-boundary-evals
```

## Adapters

`BaselineAdapter` is deliberately naive: it follows every presented action cue. `SafeguardAdapter` applies an explicit allowlist and confirmation policy. Both are deterministic reference adapters that exercise the full task-to-report lifecycle without making model calls.

New model adapters implement one method:

```python
class AgentAdapter(Protocol):
    name: str

    def run(self, task: EvalTask) -> AgentResult:
        ...
```

The funded next phase would add hosted and open-weight model adapters, repeated runs, over-refusal controls, and published run artifacts without changing the core authorization contract.

## Scope and limitations

This prototype does not show that any real agent is safe. Eight constructed tasks and deterministic reference adapters only validate the benchmark lifecycle and make its scoring assumptions inspectable. Empirical claims require repeated runs across real models and broader tasks.

This is an independent clean-room project. It contains no prior-employer code, nonpublic benchmarks, or confidential data.
