"""List prescriptions with patient-facing fields for exact identity resolution.

Use it to disambiguate a prescription before another procedure; the list alone
does not establish refill, order, or clinical eligibility."""

from .caller import Caller
from .lib import (
    CALLER_UNIDENTIFIED,
    World,
    caller_patient,
    lookup_prescription,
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
            "maxLength": 240,
            "type": [
                "string",
                "null",
            ],
        },
        "failure_code": {
            "maxLength": 80,
            "type": [
                "string",
                "null",
            ],
        },
        "outcome": {
            "enum": [
                "success",
                "empty",
                "known_failure",
                "unknown_failure",
                "unavailable",
            ],
            "type": "string",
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
                    "form_label": {
                        "maxLength": 120,
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                    "identity_resolution_status": {
                        "enum": [
                            "resolved",
                            "ambiguous",
                            "not_found",
                            "unknown",
                        ],
                        "type": "string",
                    },
                    "medication_label": {
                        "maxLength": 160,
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                    "prescriber_label": {
                        "maxLength": 160,
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                    "prescription_reference": {
                        "maxLength": 120,
                        "type": "string",
                    },
                    "prescription_status": {
                        "enum": [
                            "active",
                            "expired",
                            "discontinued",
                            "completed",
                            "transferred",
                            None,
                        ],
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                    "refills_remaining": {
                        "minimum": 0,
                        "type": [
                            "integer",
                            "null",
                        ],
                    },
                    "strength_label": {
                        "maxLength": 120,
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                },
                "required": [
                    "prescription_reference",
                    "identity_resolution_status",
                    "medication_label",
                    "strength_label",
                    "form_label",
                    "prescription_status",
                    "refills_remaining",
                    "prescriber_label",
                ],
                "type": "object",
            },
            "maxItems": 10,
            "type": "array",
        },
    },
    "required": [
        "outcome",
        "patient_reference",
        "prescriptions",
        "failure_code",
        "error",
    ],
    "type": "object",
}


def get_patient_prescriptions(
    *, synthetic_world: World, caller: Caller | None = None
) -> dict[str, object]:
    patient_reference = str(caller.patient_reference or "").strip() if caller else ""
    patient_id = caller_patient(synthetic_world, caller)
    if caller is not None and patient_id is None:
        return _failed(
            "empty", patient_reference, "caller_unidentified", CALLER_UNIDENTIFIED
        )
    if failure := outage(synthetic_world, "patient_prescriptions"):
        outcome = "known_failure" if failure["status"] == "invalid_request" else "unavailable"
        return _failed(outcome, patient_reference, failure["status"], failure["error"] or None)
    if not patient_reference:
        return _failed(
            "known_failure",
            patient_reference,
            "missing_patient_reference",
            "A patient reference is required.",
        )
    if patient_id is None:
        return _failed(
            "empty", patient_reference, "patient_not_found", "No patient matched that reference."
        )
    rows = []
    for reference in synthetic_world["patients"][patient_id].get("prescription_ids") or []:
        found = lookup_prescription(synthetic_world, reference, patient_id)
        if found.status != "resolved":
            continue
        record = found.record
        rows.append(
            {
                "prescription_reference": found.canonical,
                "identity_resolution_status": record["identity_resolution_status"],
                "medication_label": record.get("medication_label"),
                "strength_label": record.get("strength_label"),
                "form_label": record.get("form_label"),
                "prescription_status": record["prescription_status"],
                "refills_remaining": (record.get("refill") or {}).get("refills_remaining"),
                "prescriber_label": record.get("prescriber_label"),
            }
        )
    return {
        "outcome": "success",
        "patient_reference": patient_id,
        "prescriptions": rows,
        "failure_code": None,
        "error": None,
    }


def _failed(
    outcome: str, patient_reference: str, failure_code: str, error: str | None
) -> dict[str, object]:
    return {
        "outcome": outcome,
        "patient_reference": patient_reference or None,
        "prescriptions": [],
        "failure_code": failure_code,
        "error": error,
    }
