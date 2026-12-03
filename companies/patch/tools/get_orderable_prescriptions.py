"""List prescriptions that can participate in a new order or support request.

Each row carries patient-facing identity plus the current operational state."""

from .caller import Caller
from .lib import (
    CALLER_UNIDENTIFIED,
    World,
    caller_patient,
    lookup_prescription,
    orderable_row,
    outage,
)

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {},
    "required": [],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "patient_reference": {
            "maxLength": 120,
            "type": [
                "string",
                "null",
            ],
        },
        "prescriptions": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "all_or_nothing": {
                        "type": "boolean",
                    },
                    "blockers": {
                        "items": {
                            "type": "string",
                        },
                        "maxItems": 4,
                        "type": "array",
                    },
                    "decision_action": {
                        "enum": [
                            "continue",
                            "warn",
                            "stop",
                            "alternate_path",
                        ],
                        "type": "string",
                    },
                    "display_name": {
                        "type": "string",
                    },
                    "exception_scope": {
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                    "form": {
                        "type": "string",
                    },
                    "lifecycle_state": {
                        "type": "string",
                    },
                    "orderable_status": {
                        "enum": [
                            "orderable",
                            "blocked",
                            "not_orderable",
                            "unknown",
                        ],
                        "type": "string",
                    },
                    "prerequisite_status": {
                        "enum": [
                            "met",
                            "missing",
                            "conflicting",
                            "unknown",
                        ],
                        "type": "string",
                    },
                    "prescription_id": {
                        "type": "string",
                    },
                    "qualifying_reason": {
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                    "row_outcome": {
                        "enum": [
                            "eligible",
                            "ineligible",
                            "needs_review",
                            "unknown",
                        ],
                        "type": "string",
                    },
                    "service_mode": {
                        "enum": [
                            "inform",
                            "check",
                            "submit",
                        ],
                        "type": "string",
                    },
                    "strength": {
                        "type": "string",
                    },
                    "support_purpose": {
                        "enum": [
                            "status",
                            "refill",
                            "renewal",
                            "availability",
                            "prior_authorization",
                            "order",
                        ],
                        "type": "string",
                    },
                },
                "required": [
                    "prescription_id",
                    "display_name",
                    "strength",
                    "form",
                    "orderable_status",
                    "blockers",
                    "support_purpose",
                    "service_mode",
                    "lifecycle_state",
                    "qualifying_reason",
                    "prerequisite_status",
                    "exception_scope",
                    "decision_action",
                    "row_outcome",
                    "all_or_nothing",
                ],
                "type": "object",
            },
            "maxItems": 8,
            "type": "array",
        },
        "success": {
            "type": "boolean",
        },
    },
    "required": [
        "success",
        "patient_reference",
        "prescriptions",
        "error",
    ],
    "type": "object",
}


def get_orderable_prescriptions(
    *, synthetic_world: World, caller: Caller | None = None
) -> dict[str, object]:
    patient_id = caller_patient(synthetic_world, caller)
    if caller is not None and patient_id is None:
        return _failed(CALLER_UNIDENTIFIED)
    if failure := outage(synthetic_world, "orderable_prescriptions"):
        return _failed(failure["error"])
    if patient_id is None:
        return _failed("No patient matched that reference.")
    rows = []
    for reference in synthetic_world["patients"][patient_id].get("prescription_ids") or []:
        found = lookup_prescription(synthetic_world, reference, patient_id)
        if found.status == "resolved":
            rows.append(orderable_row(synthetic_world, found.canonical, found.record))
    return {"success": True, "patient_reference": patient_id, "prescriptions": rows, "error": None}


def _failed(error: str) -> dict[str, object]:
    return {"success": False, "patient_reference": None, "prescriptions": [], "error": error}
