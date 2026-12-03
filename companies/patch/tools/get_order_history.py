"""List a patient's orders with lifecycle and fulfillment history."""

from .caller import Caller
from .lib import World, outage, patient_for, prescription, resolve


INPUT_SCHEMA = {
        "additionalProperties": False,
        "properties": {
            "prescription_reference": {"type": "string"},
        },
        "required": [],
        "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": True,
    "properties": {
        "error": {"type": ["string", "null"]},
        "orders": {"items": {"type": "object"}, "type": "array"},
        "patient_reference": {"type": ["string", "null"]},
        "status": {"enum": ["found", "invalid_request", "unavailable"], "type": "string"},
    },
    "required": ["status", "patient_reference", "orders", "error"],
    "type": "object",
}


def get_order_history(
    prescription_reference: str = "",
    *,
    synthetic_world: World,
    caller: Caller,
) -> dict[str, object]:
    patient_reference = str(caller.patient_reference or "").strip()
    prescription_reference = str(prescription_reference or "").strip()
    if failure := outage(synthetic_world, "order_history"):
        status = "unavailable" if failure["status"] in {"unknown", "unavailable"} else "invalid_request"
        return _failed(status, patient_reference, failure["error"])
    patient_id = patient_for(synthetic_world, patient_reference)
    if patient_id is None:
        return _failed("invalid_request", patient_reference, "No patient matched that reference.")

    canonical_filter = None
    if prescription_reference:
        found = resolve(synthetic_world, prescription_reference)
        if found is None:
            return _failed("invalid_request", patient_id, "The prescription was not found.")
        canonical_filter = found[0]
    rows = []
    for order_id, order in (synthetic_world.get("orders") or {}).items():
        prescription_ids = list(order.get("prescription_ids") or [])
        if canonical_filter and canonical_filter not in prescription_ids:
            continue
        order_patient = order.get("patient_reference")
        belongs_to_patient = order_patient == patient_id if order_patient else any(
            (prescription(synthetic_world, reference) or {}).get("patient_reference") == patient_id
            for reference in prescription_ids
        )
        if not belongs_to_patient:
            continue
        items = []
        for reference in prescription_ids:
            record = prescription(synthetic_world, reference) or {}
            label = " ".join(
                str(record.get(key)).strip()
                for key in ("medication_label", "strength_label", "form_label")
                if record.get(key)
            )
            item = {
                "prescription_id": reference,
                "display_label": label or reference,
                "controlled_schedule": record.get("controlled_schedule"),
                "storage": record["storage"],
            }
            source_item = next(
                (
                    row
                    for row in order.get("items") or []
                    if row.get("prescription_id") == reference
                ),
                None,
            )
            if source_item is not None:
                item["quantity_ordered"] = source_item.get("quantity_ordered")
                if "quantity_dispensed" in source_item:
                    item["quantity_dispensed"] = source_item["quantity_dispensed"]
            items.append(item)
        row = {
            "order_id": order_id,
            "placed_at": order.get("placed_at"),
            "items": items,
            "lifecycle_status": order.get("lifecycle_status"),
            "fulfillment_method": order.get("fulfillment_method"),
            "fulfillment_location_label": _location_label(synthetic_world, order),
            "fulfillment_window_label": synthetic_world["fulfillment_windows"][
                order["fulfillment_window_id"]
            ]["label"],
            "ready_at": order.get("ready_at"),
            "picked_up_at": order.get("picked_up_at"),
            "delivered_at": order.get("delivered_at"),
            "returned_to_stock_at": order.get("returned_to_stock_at"),
            "payment_status": order.get("payment_status"),
            "receipt_reference": order.get("receipt_reference"),
        }
        for field in (
            "fill_date",
            "patient_paid",
            "hold_reason",
            "payment_summary",
        ):
            if field in order:
                row[field] = order[field]
        if order.get("payment_method_id") is not None:
            row["payment_method_id"] = order["payment_method_id"]
        rows.append(row)
    rows.sort(key=lambda row: row["placed_at"] or "", reverse=True)
    return {
        "status": "found",
        "patient_reference": patient_id,
        "orders": rows,
        "error": None,
    }


def _failed(status: str, patient_reference: str, error: str) -> dict[str, object]:
    return {
        "status": status,
        "patient_reference": patient_reference or None,
        "orders": [],
        "error": error,
    }


def _location_label(world: World, order: dict[str, object]) -> object:
    """The pickup location's name, looked up from the id the order stores; a delivery order carries its own."""
    location = (world.get("pickup_locations") or {}).get(order.get("fulfillment_location_id"))
    return location["label"] if location else order.get("fulfillment_location_label")
