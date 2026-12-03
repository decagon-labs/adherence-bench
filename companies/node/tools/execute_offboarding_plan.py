"""Execute a confirmed offboarding plan as a checkpointed, resumable workflow.

Call only after blockers, dispositions, effective time, authority, and the current preview are
resolved and explicitly confirmed. It reports partial progress without replaying completed steps."""

from datetime import datetime

from .caller import Caller
from .lib import (
    World,
    as_of,
    confirmed_preview,
    error,
    next_id,
    normalized_text,
    parse_tool_payload,
    record_operation,
    reference,
    today,
    worker_devices,
)

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "continuation_request": {
            "description": "A continuation token only from a prior offboarding execution when operation status explicitly marks unfinished steps retryable; otherwise return empty",
            "type": "string",
        },
        "explicit_confirmation": {
            "description": "Return true only when the requester's latest message explicitly confirms the exact current offboarding preview included in tool execution information",
            "type": "boolean",
        },
        "confirmed_offboarding_preview": {
            "type": "string",
            "description": "The exact JSON output of the latest `preview_offboarding_plan` call.",
        },
    },
    "required": [
        "explicit_confirmation",
        "continuation_request",
        "confirmed_offboarding_preview",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "allOf": [
        {
            "else": {
                "properties": {
                    "error": {
                        "type": "null",
                    },
                },
                "required": [
                    "status",
                    "operation_id",
                    "completed_steps",
                    "pending_steps",
                    "failed_steps",
                    "effective_at",
                    "as_of",
                    "error",
                    "step_results",
                    "continuation_token",
                    "idempotent_replay",
                ],
            },
            "if": {
                "properties": {
                    "status": {
                        "const": "error",
                    },
                },
                "required": [
                    "status",
                ],
            },
            "then": {
                "properties": {
                    "error": {
                        "type": "string",
                    },
                },
            },
        },
    ],
    "properties": {
        "as_of": {
            "type": "string",
        },
        "completed_steps": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "continuation_token": {
            "type": [
                "string",
                "null",
            ],
        },
        "effective_at": {
            "type": "string",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "failed_steps": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "idempotent_replay": {
            "type": "boolean",
        },
        "operation_id": {
            "type": "string",
        },
        "pending_steps": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "status": {
            "enum": [
                "pending",
                "completed",
                "partial",
                "error",
            ],
            "type": "string",
        },
        "step_results": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
    },
    "required": [
        "status",
        "as_of",
        "error",
    ],
    "type": "object",
}


def execute_offboarding_plan(
    confirmed_offboarding_preview: str,
    explicit_confirmation: bool,
    continuation_request: str,
    *,
    synthetic_world: World,
    caller: Caller,
):
    payload = parse_tool_payload(confirmed_offboarding_preview)
    if not explicit_confirmation:
        return error(
            synthetic_world,
            "Explicit confirmation of the current offboarding preview is required.",
        )
    found = confirmed_preview(synthetic_world, payload)
    if (
        found is None
        or found[1].get("kind") != "offboarding"
        or found[1].get("blocking_dependencies")
    ):
        return error(synthetic_world, "The confirmed offboarding preview is not executable.")
    preview_id, preview = found
    if preview.get("committed"):
        # A repeated execute of the same preview reports what the first one did.
        return {**preview["result"], "as_of": as_of(synthetic_world), "idempotent_replay": True}
    steps = list(preview["step_ids"])
    effective_at = str(preview.get("effective_at") or payload.get("effective_at") or "")
    if not steps or not effective_at:
        return error(synthetic_world, "The confirmed offboarding preview is not executable.")
    suffix = preview_id[4:]
    token = f"CONT-{suffix}"
    continuation = normalized_text(continuation_request)
    if continuation and continuation != token:
        return error(
            synthetic_world,
            "The continuation token does not belong to this offboarding preview.",
        )
    operation_id = next_id(synthetic_world, "operation", f"OP-{suffix}")
    worker_id = str(preview["target"])
    record = synthetic_world["offboarding"][worker_id]
    action = preview["action"]
    if action in {"cancel", "reverse"}:
        pending = []
    elif _is_later(synthetic_world, effective_at):
        # A plan scheduled for a later date has not run yet: every step waits for that date.
        pending = list(steps)
    else:
        pending = []
    completed = [s for s in steps if s not in pending]
    operation = record_operation(
        synthetic_world,
        operation_id,
        "offboarding",
        completed,
        pending,
        f"RCP-{operation_id[3:]}",
        continuation_token=token if pending else None,
        requested_by=reference(caller.employee_id, "EMP"),
        subject=str(preview["target"]),
    )
    if action in {"cancel", "reverse"}:
        record.update({"termination_status": "not_scheduled", "effective_at": "not_scheduled", "termination_id": "none"})
    elif pending:
        record.update(
            {"termination_status": "scheduled", "effective_at": effective_at, "termination_id": f"TERM-{worker_id[4:]}"}
        )
    else:
        record.update(
            {
                "termination_status": "executed",
                "effective_at": effective_at,
                "termination_id": f"TERM-{worker_id[4:]}",
                "data_disposition_state": "in_progress",
            }
        )
        _end_employment(synthetic_world, worker_id)
    preview["committed"] = True
    preview["result"] = result = {
        "status": operation["status"],
        "operation_id": operation_id,
        "completed_steps": completed,
        "pending_steps": pending,
        "failed_steps": [],
        "effective_at": effective_at,
        "as_of": as_of(synthetic_world),
        "step_results": list(operation["step_results"]),
        "continuation_token": token if pending else None,
        "idempotent_replay": bool(continuation),
        "error": None,
    }
    return result


def _is_later(world: World, effective_at: str) -> bool:
    moment = datetime.fromisoformat(effective_at)
    if moment.tzinfo is None:
        return moment.date() > today(world)
    return moment > datetime.fromisoformat(as_of(world))


def _end_employment(world: World, worker_id: str) -> None:
    """Carry out the plan: the worker is no longer employed, every application is revoked
    and each assigned device is due back."""
    world["workers"][worker_id]["employment_status"] = "former"
    world["pay_documents"][worker_id]["employment_status"] = "former"
    for assignment in world["app_assignments"][worker_id].values():
        if assignment["assignment_status"] == "assigned":
            assignment.update(
                {
                    "assignment_status": "not_assigned",
                    "effective_access": "inactive",
                    "permission_profile": "none",
                    "permission_profile_id": "none",
                }
            )
    for device_id in worker_devices(world, worker_id):
        device = world["devices"][device_id]
        if device["return_status"] == "not_requested":
            device["return_status"] = "return_requested"
