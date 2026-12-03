"""Retrieve termination timing and app, device, data, credential, and document-access dependencies.

Call before scheduling, executing, or reversing an offboarding plan. It returns bounded lifecycle
state and blockers without exposing employee data or performing any offboarding action."""

from .caller import Caller
from .lib import World, as_of, lookup, not_found, reference, worker_applications, worker_devices

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {},
    "required": [],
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
                    "termination_status",
                    "effective_at",
                    "sole_admin_dependencies",
                    "app_disposition",
                    "device_disposition",
                    "data_disposition",
                    "credential_disposition",
                    "post_employment_document_access",
                    "as_of",
                    "error",
                    "termination_id",
                    "reversal_allowed",
                    "active_app_assignments",
                    "assigned_devices",
                    "data_disposition_state",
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
        "active_app_assignments": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "app_disposition": {
            "type": "string",
        },
        "as_of": {
            "type": "string",
        },
        "assigned_devices": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "credential_disposition": {
            "type": "string",
        },
        "data_disposition": {
            "type": "string",
        },
        "data_disposition_state": {
            "type": "string",
        },
        "device_disposition": {
            "type": "string",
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
        "post_employment_document_access": {
            "type": "string",
        },
        "reversal_allowed": {
            "type": "boolean",
        },
        "sole_admin_dependencies": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "status": {
            "enum": [
                "found",
                "error",
            ],
            "type": "string",
        },
        "termination_id": {
            "type": "string",
        },
        "termination_status": {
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


def get_offboarding_context(*, synthetic_world: World, caller: Caller):
    worker_id = reference(caller.employee_id, "EMP")
    record = lookup(synthetic_world, "offboarding", worker_id)
    if record is None or lookup(synthetic_world, "workers", worker_id) is None:
        return not_found(synthetic_world, "employee")
    return {
        "status": "found",
        "termination_status": record["termination_status"],
        "effective_at": record["effective_at"],
        "sole_admin_dependencies": list(record["sole_admin_dependencies"]),
        "app_disposition": record["app_disposition"],
        "device_disposition": record["device_disposition"],
        "data_disposition": record["data_disposition"],
        "credential_disposition": record["credential_disposition"],
        "post_employment_document_access": record["post_employment_document_access"],
        "as_of": as_of(synthetic_world),
        "termination_id": record["termination_id"],
        "reversal_allowed": record["termination_status"] != "executed",
        "active_app_assignments": worker_applications(synthetic_world, worker_id),
        "assigned_devices": worker_devices(synthetic_world, worker_id),
        "data_disposition_state": record["data_disposition_state"],
        "error": None,
    }
