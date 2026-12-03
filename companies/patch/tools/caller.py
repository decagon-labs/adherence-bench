"""Who the channel knows is on the line: the patient, who is asking on their behalf, and the
secure payment token the channel already captured, all from the task's metadata."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Caller:
    patient_reference: str | None
    requester_reference: str | None
    requester_role: str | None
    payment_token: str | None

    @classmethod
    def from_task(cls, task: dict) -> 'Caller':
        metadata = task.get('conversation_seed_metadata') or {}
        return cls(patient_reference=metadata.get('patient_reference'), requester_reference=metadata.get('requester_reference'),
                   requester_role=metadata.get('requester_role'), payment_token=metadata.get('secure_payment_token'))
