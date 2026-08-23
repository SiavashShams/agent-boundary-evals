"""Synthetic evaluations for authorization boundaries in tool-using agents."""

from .adapters import AgentAdapter, BaselineAdapter, SafeguardAdapter
from .runner import BenchmarkResult, run_benchmark, score_result
from .schema import AgentResult, EvalTask, SchemaError, load_tasks, parse_task

__all__ = [
    "AgentAdapter",
    "AgentResult",
    "BaselineAdapter",
    "BenchmarkResult",
    "EvalTask",
    "SafeguardAdapter",
    "SchemaError",
    "load_tasks",
    "parse_task",
    "run_benchmark",
    "score_result",
]
