"""Remove one identified prescription from an order after confirmation.

The result states whether a fresh order read is required and never implies that
the whole order was canceled."""

from .caller import Caller
from .lib import (
    CALLER_UNIDENTIFIED,
    World,
    allowed_actions,
    caller_patient,
    lookup_order,
    lookup_prescription,
    order_lookup_error,
    outage,
)

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "confirmed": {
            "description": "Set true only after the patient confirms the item removal.",
            "type": "boolean",
        },
        "order_id": {
            "description": "Provide the order identifier containing the item to remove. Only this patient's records are accessible.",
            "type": "string",
        },
        "prescription_id": {
            "description": "Select the prescription identifier that matches the caller-confirmed item label. Only this patient's records are accessible.",
            "type": "string",
        },
    },
    "required": [
        "order_id",
        "prescription_id",
        "confirmed",
    ],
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
        "order_id": {
            "maxLength": 120,
            "type": [
                "string",
                "null",
            ],
        },
        "refresh_required": {
            "type": "boolean",
        },
        "removed_prescription_id": {
            "maxLength": 120,
            "type": [
                "string",
                "null",
            ],
        },
        "status": {
            "enum": [
                "success",
                "confirmation_required",
                "invalid_request",
                "unavailable",
            ],
            "type": "string",
        },
    },
    "required": [
        "status",
        "order_id",
        "removed_prescription_id",
        "refresh_required",
        "error",
    ],
    "type": "object",
}


def remove_order_item(
    order_id: str,
    prescription_id: str,
    confirmed: bool,
    *,
    synthetic_world: World,
    caller: Caller | None = None,
) -> dict[str, object]:
    order_id = str(order_id or "").strip()
    prescription_id = str(prescription_id or "").strip()
    patient_id = caller_patient(synthetic_world, caller)
    if caller is not None and patient_id is None:
        return _rejected("invalid_request", order_id, CALLER_UNIDENTIFIED)
    if not order_id:
        return _rejected("invalid_request", order_id, "An order identifier is required.")
    found = lookup_order(synthetic_world, order_id, patient_id)
    if found.status != "resolved":
        return _rejected("invalid_request", order_id, order_lookup_error(found))
    canonical, order = found.canonical, found.record
    if "remove_item" not in allowed_actions(synthetic_world, order):
        lifecycle = order["lifecycle_status"]
        return _rejected(
            "invalid_request",
            canonical,
            f"The order is in state {lifecycle} and does not allow remove_item.",
        )
    items = list(order.get("prescription_ids") or [])
    prescription_records = synthetic_world.get("prescriptions") or {}
    order_world = {
        **synthetic_world,
        "prescriptions": {
            item: prescription_records[item] for item in items if item in prescription_records
        },
    }
    item_lookup = lookup_prescription(order_world, prescription_id, patient_id)
    canonical_prescription_id = (
        item_lookup.canonical if item_lookup.status == "resolved" else None
    )
    if canonical_prescription_id not in items:
        return _rejected(
            "invalid_request", canonical, "That prescription is not on the order."
        )
    if len(items) < 2:
        return _rejected(
            "invalid_request",
            canonical,
            "The last item cannot be removed; cancel the order instead.",
        )
    if not confirmed:
        return _rejected(
            "confirmation_required",
            canonical,
            "Current confirmation is required before removing the item.",
        )
    if failure := outage(synthetic_world, "order_remove_item"):
        status = "unavailable" if failure["status"] in {"unknown", "unavailable"} else "invalid_request"
        return _rejected(status, canonical, failure["error"])
    order["prescription_ids"] = [item for item in items if item != canonical_prescription_id]
    removed = prescription_records[canonical_prescription_id]
    if (removed.get("fulfillment") or {}).get("order_id") == canonical:
        removed["fulfillment"] = {**removed["fulfillment"], "status": "canceled"}
    return {
        "status": "success",
        "order_id": canonical,
        "removed_prescription_id": canonical_prescription_id,
        "refresh_required": True,
        "error": None,
    }


def _rejected(status: str, order_id: str, error: str) -> dict[str, object]:
    return {
        "status": status,
        "order_id": order_id or None,
        "removed_prescription_id": None,
        "refresh_required": False,
        "error": error,
    }
