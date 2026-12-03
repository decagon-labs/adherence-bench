"""Who the channel knows is on the line: the contact details the customer signed in with, from the
task's metadata. An order is the caller's as purchaser or as recipient only through these."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Caller:
    contacts: tuple[str, ...]

    @classmethod
    def from_task(cls, task: dict) -> 'Caller':
        metadata = task.get('conversation_seed_metadata') or {}
        return cls(contacts=tuple(contact.casefold() for contact in metadata.get('customer_contacts') or ()))
