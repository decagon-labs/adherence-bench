"""Who the channel knows is on the line: the employee from the task's metadata, and the scopes
the channel has verified for them (None means the world's default requester scopes)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Caller:
    employee_id: str | None
    authorized_scopes: tuple[str, ...] | None

    @classmethod
    def from_task(cls, task: dict) -> 'Caller':
        metadata = task.get('conversation_seed_metadata') or {}
        scopes = metadata.get('authorized_scopes')
        return cls(employee_id=metadata.get('employee_id'),
                   authorized_scopes=None if scopes is None else tuple(scopes))
