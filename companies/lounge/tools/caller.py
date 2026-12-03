"""Who the channel knows is on the line: the phone number from the task's metadata."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Caller:
    phone: str | None

    @classmethod
    def from_task(cls, task: dict) -> 'Caller':
        return cls(phone=(task.get('conversation_seed_metadata') or {}).get('phone_number'))
