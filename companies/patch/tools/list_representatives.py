"""List the caregivers and pickup persons on the patient's account, with the prescriptions each may collect and how many open pickup orders are assigned to each."""

from typing import Any


from .caller import Caller
from .lib import World, patient_for, prescription

INPUT_SCHEMA = {"additionalProperties": False, "properties": {}, "required": [], "type": "object"}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "error": {"type": ["string", "null"]},
        "patient_reference": {"type": ["string", "null"]},
        "representatives": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "authorization_status": {"type": "string"},
                    "authorization_type": {"type": ["string", "null"]},
                    "covered_prescriptions": {"items": {"type": "string"}, "type": "array"},
                    "display_name": {"type": ["string", "null"]},
                    "relationship": {"type": ["string", "null"]},
                    "representative_reference": {"type": "string"},
                },
                "required": ["representative_reference", "display_name", "relationship", "authorization_type", "authorization_status", "covered_prescriptions"],
                "type": "object",
            },
            "type": "array",
        },
        "status": {"enum": ["found", "invalid_request"], "type": "string"},
    },
    "required": ["status", "patient_reference", "representatives", "error"],
    "type": "object",
}


def list_representatives(*, synthetic_world: World, caller: Caller) -> dict[str, Any]:
    patient_id = patient_for(synthetic_world, str(caller.patient_reference or "").strip())
    if patient_id is None:
        return {"status": "invalid_request", "patient_reference": None, "representatives": [], "error": "No patient matched that reference."}
    patient = synthetic_world["patients"][patient_id]
    rows = []
    for ref, rep in (patient.get("representatives") or {}).items():
        covered = []
        for pref in rep.get("covered_prescriptions") or []:
            rx = prescription(synthetic_world, pref) or {}
            covered.append(" ".join(str(x) for x in (rx.get("medication_label"), rx.get("strength_label"), rx.get("form_label")) if x) or pref)
        rows.append({
            "representative_reference": ref,
            "display_name": rep.get("display_name"),
            "relationship": rep.get("relationship"),
            "authorization_type": rep.get("authorization_type"),
            "authorization_status": rep["authorization_status"],
            "covered_prescriptions": covered,
        })
    return {"status": "found", "patient_reference": patient_id, "representatives": rows, "error": None}
