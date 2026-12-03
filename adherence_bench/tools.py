"""Shared tool-result types and value comparison used by the engine, grader and evidence log."""
from dataclasses import dataclass


class FixtureError(ValueError):
    """An invalid simulation, rather than an evaluated-agent failure."""


def exact_equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(exact_equal(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(exact_equal(a, b) for a, b in zip(left, right))
    return left == right


@dataclass(frozen=True)
class ToolResult:
    raw: str
    parsed: object
    case_id: str
