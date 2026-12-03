"""Retrieve the latest state of an asynchronous employee-support operation.

Call this after a pending result or ambiguous timeout before considering a retry. It exposes
completed, pending, failed, and retryable-step state without making another change."""

from .caller import Caller
from .lib import DEVICE_COMMANDS, World, as_of, lookup, not_found, parse_tool_payload, reference

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "prior_operation": {
            "description": "The operation identifier only from the most recent included tool execution output; ignore operation identifiers stated by the requester",
            "type": "string",
        },
    },
    "required": [
        "prior_operation",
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
                    "retryable",
                    "as_of",
                    "error",
                    "operation_type",
                    "completed_at",
                    "receipt_id",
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
        "completed_at": {
            "type": "string",
        },
        "completed_steps": {
            "items": {
                "type": "string",
            },
            "type": "array",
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
        "operation_id": {
            "type": "string",
        },
        "operation_type": {
            "type": "string",
        },
        "pending_steps": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "receipt_id": {
            "type": "string",
        },
        "retryable": {
            "type": "boolean",
        },
        "status": {
            "description": "pending means no step has completed yet; partial means some steps completed and others still await completion; completed means all steps settled; failed means execution failed; error means the operation could not be resolved.",
            "enum": [
                "pending",
                "partial",
                "completed",
                "failed",
                "error",
            ],
            "type": "string",
        },
    },
    "required": [
        "status",
        "as_of",
        "error",
    ],
    "type": "object",
}


def get_operation_status(prior_operation: str, *, synthetic_world: World, caller: Caller):
    payload = parse_tool_payload(prior_operation)
    resolved = _resolve_operation(
        synthetic_world,
        payload.get("operation_id") or prior_operation,
        reference(caller.employee_id, "EMP"),
    )
    if resolved is None:
        return not_found(synthetic_world, "operation")
    operation_id, operation = resolved
    if operation.get("operation_type") == "device_command":
        _settle_device_command(synthetic_world, operation_id, operation)
    status = operation["status"]
    return {
        "status": status,
        "operation_id": operation_id,
        "completed_steps": list(operation["completed_steps"]),
        "pending_steps": list(operation["pending_steps"]),
        "failed_steps": list(operation["failed_steps"]),
        "retryable": operation["retryable"],
        "as_of": as_of(synthetic_world),
        "operation_type": operation["operation_type"],
        "completed_at": operation.get("completed_at")
        or (as_of(synthetic_world) if status == "completed" else "not completed"),
        "receipt_id": operation["receipt_id"],
        "error": None,
    }


def _resolve_operation(world: World, ref, employee_id: str) -> tuple[str, dict] | None:
    """One of the caller's own operations, named by its operation id or by the record it
    acts on (a device, candidate, report, spend record or employee); the latest one wins."""
    own = [
        (key, op)
        for key, op in world["operations"].items()
        if op.get("requested_by") == employee_id
    ]
    operation_id = reference(ref, "OP")
    subject = reference(ref)
    by_id = [found for found in own if found[0] == operation_id]
    by_subject = [found for found in own if found[1].get("subject") == subject]
    return (by_id or by_subject[-1:] or [None])[0]


def _settle_device_command(world: World, operation_id: str, operation: dict) -> None:
    """Device commands settle on read when the device is reachable."""
    command = str(operation.get("command") or "")
    device = lookup(world, "devices", str(operation.get("device_reference") or ""))
    if operation.get("status") != "pending" or command not in DEVICE_COMMANDS or device is None:
        return
    code, _destructive, needs_connectivity, _effect = DEVICE_COMMANDS[command]
    if needs_connectivity and device.get("connectivity_status") != "online":
        return
    if command == "lock":
        device["policy_status"] = "locked"
    elif command == "wipe":
        device["management_status"] = "wiped"
        device["policy_status"] = "not_evaluated"
        # The authenticator enrolments on the device go when the device is actually wiped.
        device_id = str(operation.get("device_reference"))
        for per_worker in world["app_assignments"].values():
            for assignment in per_worker.values():
                if assignment.get("mfa_device_id") == device_id:
                    assignment["mfa_status"] = "not_enrolled"
                    assignment["mfa_device_id"] = None
                    assignment["lockout_status"] = "locked_until_mfa_reenrollment"
    else:
        device["return_status"] = "label_reissued" if code == "LABEL" else "return_requested"
    device["pending_command"] = "none"
    step = f"{command} command"
    operation.update(
        {
            "status": "completed",
            "completed_steps": [step],
            "pending_steps": [],
            "step_results": [f"{step}:completed"],
            "completed_at": as_of(world),
            "receipt_id": f"RCP-{operation_id[3:]}",
        }
    )
