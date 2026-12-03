"""Execute a confirmed, versioned new-hire provisioning plan as one resumable workflow.

Call only after the current onboarding preview is authorized and explicitly confirmed. It returns
per-step completion state so recovery can resume without replaying completed provisioning."""

from .caller import Caller
from .lib import (
    World,
    as_of,
    confirmed_preview,
    error,
    next_id,
    parse_tool_payload,
    profile_id,
    record_operation,
    reference,
)

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "confirmed_onboarding_preview": {
            "type": "string",
            "description": "The exact JSON output of the latest `preview_new_hire_plan` call.",
        },
    },
    "required": [
        "confirmed_onboarding_preview",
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


def provision_new_hire(
    confirmed_onboarding_preview: str, *, synthetic_world: World, caller: Caller
):
    payload = parse_tool_payload(confirmed_onboarding_preview)
    found = confirmed_preview(synthetic_world, payload)
    if found is None or found[1].get("kind") != "new_hire" or found[1].get("blocking_dependencies"):
        return error(synthetic_world, "The confirmed onboarding preview is not executable.")
    preview_id, preview = found
    if preview.get("committed"):
        # A repeated call for the same preview reports what the first one did.
        return {**preview["result"], "as_of": as_of(synthetic_world), "idempotent_replay": True}
    steps = list(preview["step_ids"])
    if not steps:
        return error(synthetic_world, "The confirmed onboarding preview is not executable.")
    suffix = preview_id[4:]
    operation_id = next_id(synthetic_world, "operation", f"OP-{suffix}")
    candidate = synthetic_world["candidates"][str(preview["target"])]
    if candidate["worker_record_status"] == "created":
        return error(synthetic_world, f"{preview['target']} has already been provisioned.")
    pending = []
    completed = list(steps)
    operation = record_operation(
        synthetic_world,
        operation_id,
        "new_hire_onboarding",
        completed,
        pending,
        f"RCP-{operation_id[3:]}",
        continuation_token=f"CONT-{suffix}" if pending else None,
        requested_by=reference(caller.employee_id, "EMP"),
        subject=str(preview["target"]),
    )
    _create_worker(synthetic_world, candidate, preview)
    candidate["provisioning_status"] = "completed"
    candidate["worker_record_status"] = "created"
    preview["committed"] = True
    preview["result"] = result = {
        "status": operation["status"],
        "operation_id": operation_id,
        "completed_steps": completed,
        "pending_steps": pending,
        "failed_steps": [],
        "as_of": as_of(synthetic_world),
        "step_results": list(operation["step_results"]),
        "continuation_token": operation["continuation_token"] or "none",
        "idempotent_replay": False,
        "error": None,
    }
    return result


def _create_worker(world: World, candidate: dict, preview: dict) -> None:
    """Create what the preview listed: the worker record, its application access and the device order."""
    number = candidate["candidate_reference"][4:]
    worker_id = f"EMP-{number}"
    first_name, _, last_name = candidate["full_name"].partition(" ")
    location = world["locations"][candidate["location_id"]]
    cost_center_id = next(
        key for key, center in world["cost_centers"].items() if center["name"] == candidate["department"]
    )
    world["workers"][worker_id] = {
        "employee_id": worker_id,
        "user_id": f"USR-{number}",
        "first_name": first_name,
        "last_name": last_name,
        "full_name": candidate["full_name"],
        "work_email": f"{first_name}.{last_name}@example.com".lower().replace(" ", ""),
        "job_title": candidate["job_title"],
        "department": candidate["department"],
        "cost_center_id": cost_center_id,
        "manager_id": candidate["manager_id"],
        "hire_date": candidate["approved_start_date"],
        "employment_status": "pending_start",
        "employment_type": "full_time",
        "location": location["name"],
        "location_id": candidate["location_id"],
        "schedule": "weekday standard",
        "schedule_id": "SCH-WEEKDAY",
        "scheduled_weekly_hours": 40,
        "policy_assignment_ids": ["POL-PTO"],
        "policy_assignments": ["standard time off"],
        "scheduled_changes": [],
    }
    world["app_assignments"][worker_id] = {
        application: {
            "assignment_status": "assigned",
            "effective_access": "active",
            "permission_profile": world["applications"][application]["permission_profiles"][0],
            "permission_profile_id": profile_id(
                world, application, world["applications"][application]["permission_profiles"][0]
            ),
            "mfa_status": "not_enrolled",
            "lockout_status": "not_locked",
            "last_success_at": "never",
        }
        for application in preview["applications"]
    }
    if preview["device"]:
        device_id = f"DEV-{number}"
        world["devices"][device_id] = {
            "device_id": device_id,
            "device_reference": device_id,
            "device_type": "laptop",
            "model": preview["device"],
            "serial_number": None,
            "ownership": "company",
            "assigned_worker_id": worker_id,
            "order_status": "ordered",
            "management_status": "not_enrolled",
            "connectivity_status": "offline",
            "last_seen_at": "never",
            "encryption_status": "not_enabled",
            "secure_token_status": "not_enabled",
            "policy_status": "not_evaluated",
            "pending_command": "none",
            "return_status": "not_requested",
        }
    candidate["worker_id"] = worker_id
