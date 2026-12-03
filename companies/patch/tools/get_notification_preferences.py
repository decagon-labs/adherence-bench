"""Read account-level notification preferences."""

from .caller import Caller
from .lib import World, outage, patient_for, prescription


INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {},
    "required": [],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": True,
    "properties": {
        "applies_to": {"type": "string"},
        "auto_refill_ready_notices": {"type": "object"},
        "email_enabled": {"type": "boolean"},
        "error": {"type": ["string", "null"]},
        "patient_reference": {"type": ["string", "null"]},
        "scope": {"type": "string"},
        "sms_enabled": {"type": "boolean"},
        "status": {"enum": ["found", "invalid_request", "unavailable"], "type": "string"},
    },
    "required": ["status", "patient_reference", "error"],
    "type": "object",
}


def get_notification_preferences(
    *, synthetic_world: World, caller: Caller
) -> dict[str, object]:
    patient_reference = str(caller.patient_reference or "").strip()
    if failure := outage(synthetic_world, "notification_preferences"):
        status = "unavailable" if failure["status"] in {"unknown", "unavailable"} else "invalid_request"
        return _failed(status, patient_reference, failure["error"])
    patient_id = patient_for(synthetic_world, patient_reference)
    if patient_id is None:
        return _failed("invalid_request", patient_reference, "No patient matched that reference.")
    preferences = synthetic_world["patients"][patient_id].get("notification_preferences")
    if preferences is None:
        return _failed("invalid_request", patient_reference, "Notification preferences are not available for this account.")
    return {
        "status": "found",
        "patient_reference": patient_id,
        **_view(synthetic_world, patient_id, preferences),
        "error": None,
    }


def _view(world: World, patient_id: str, preferences: dict) -> dict[str, object]:
    view: dict[str, object] = {
        "sms_enabled": preferences.get("sms_enabled"),
        "email_enabled": preferences.get("email_enabled"),
        "sms_destination_last4": preferences.get("sms_destination_last4"),
        "email_destination_masked": preferences.get("email_destination_masked"),
        "scope": "account",
        "applies_to": "all prescriptions and orders on the account",
    }
    enrolled = []
    for reference in world["patients"][patient_id].get("prescription_ids") or []:
        record = prescription(world, reference) or {}
        if record.get("auto_refill_enabled") is True:
            label = " ".join(
                str(record.get(key)).strip()
                for key in ("medication_label", "strength_label", "form_label")
                if record.get(key)
            )
            if label:
                enrolled.append(label)
    if enrolled:
        view["auto_refill_ready_notices"] = {
            "channel": "sms",
            "enrolled_prescriptions": enrolled,
        }
    return view


def _failed(status: str, patient_reference: str, error: str) -> dict[str, object]:
    return {
        "status": status,
        "patient_reference": patient_reference or None,
        "error": error,
    }
