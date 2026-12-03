"""Who the channel knows is on the line: the signed-in Shuffle account, from the task's metadata."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Caller:
    account_id: str

    @classmethod
    def from_task(cls, task: dict) -> 'Caller':
        return cls(account_id=task['conversation_seed_metadata']['account_id'])
