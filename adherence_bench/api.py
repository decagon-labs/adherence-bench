"""Types passed between the company server and an agent harness."""
from dataclasses import dataclass
from typing import Callable


class BudgetExhausted(Exception):
    """An enforced model, tool, or time limit was reached."""


@dataclass(frozen=True)
class DispatchResult:
    content: str


@dataclass(frozen=True)
class AgentContext:
    prompt: str
    tools: list[dict]
    dispatch: Callable[[dict], DispatchResult]
    emit_reply: Callable[[str], object]
