"""Create one prescription-transfer request after exact patient confirmation.

An unknown or unavailable response leaves submission unresolved and must not be
retried by the agent."""

from .caller import Caller
from .lib import (
    CALLER_UNIDENTIFIED,
    World,
    caller_patient,
    digest,
    lookup_prescription,
    now,
    open_fills,
    outage,
    prescription_lookup_error,
    transfer_scope,
    transfer_verdict,
)

_BLOCKED = {
    "destination_unavailable": "The destination pharmacy cannot receive this transfer.",
    "not_transferable": "This prescription cannot be transferred under its current restriction.",
    "prescriber_review_required": "Prescriber review is required before transfer.",
}

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "destination_pharmacy_label": {
            "description": "The destination pharmacy the patient confirmed.",
            "type": "string",
        },
        "prescription_reference": {
            "description": "The public prescription reference the patient confirmed for transfer. Only this patient's records are accessible.",
            "type": "string",
        },
        "transfer_confirmed": {
            "description": "Determine whether the patient explicitly confirmed submitting this transfer request.",
            "type": "boolean",
        },
    },
    "required": [
        "prescription_reference",
        "destination_pharmacy_label",
        "transfer_confirmed",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "destination_pharmacy_label": {
            "type": "string",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "operation_reference": {
            "type": "string",
        },
        "prescription_reference": {
            "type": "string",
        },
        "status": {
            "enum": [
                "submitted",
                "not_submitted",
                "unknown",
                "unavailable",
            ],
            "type": "string",
        },
        "submitted_at": {
            "type": [
                "string",
                "null",
            ],
        },
        "transfer_request_reference": {
            "type": "string",
        },
    },
    "required": [
        "operation_reference",
        "transfer_request_reference",
        "prescription_reference",
        "destination_pharmacy_label",
        "status",
        "submitted_at",
        "error",
    ],
    "type": "object",
}


def create_transfer_request(
    prescription_reference: str,
    destination_pharmacy_label: str,
    transfer_confirmed: bool,
    *,
    synthetic_world: World,
    caller: Caller | None = None,
) -> dict[str, object]:
    prescription_reference = str(prescription_reference or "").strip()
    destination_pharmacy_label = str(destination_pharmacy_label or "").strip()
    patient_id = caller_patient(synthetic_world, caller)
    if caller is not None and patient_id is None:
        return _not_submitted(
            (prescription_reference, destination_pharmacy_label), CALLER_UNIDENTIFIED
        )
    lookup = lookup_prescription(synthetic_world, prescription_reference, patient_id)
    labels = transfer_scope(
        synthetic_world,
        lookup.canonical if lookup.status == "resolved" else prescription_reference,
        destination_pharmacy_label,
        patient_id,
    )
    if failure := outage(synthetic_world, "transfer_eligibility"):
        return _outage(labels, failure)
    if not prescription_reference or not destination_pharmacy_label:
        return _not_submitted(labels, "A prescription and destination pharmacy are required.")
    if lookup.status != "resolved":
        return _not_submitted(labels, prescription_lookup_error(lookup))
    canonical, prescription = lookup.canonical, lookup.record
    verdict = transfer_verdict(synthetic_world, canonical, prescription, destination_pharmacy_label)
    if verdict["eligibility_status"] != "eligible":
        return _not_submitted(labels, _BLOCKED[verdict["eligibility_status"]])
    if not transfer_confirmed:
        return _not_submitted(labels, "Current confirmation is required before submission.")
    if failure := outage(synthetic_world, "transfer_request"):
        return _outage(labels, failure)
    destination = verdict["destination_pharmacy_label"]
    reference = f"TR-{digest(canonical, destination)}"
    submitted_at = now(synthetic_world).isoformat()
    synthetic_world.setdefault("transfer_requests", {})[reference] = {
        "prescription_reference": canonical,
        "destination_pharmacy_label": destination,
        "operation_reference": f"OP-{reference}",
        "submitted_at": submitted_at,
        "status": "submitted",
    }
    for order_id in open_fills(synthetic_world, canonical):
        order = synthetic_world["orders"][order_id]
        others = [p for p in order.get("prescription_ids") or [] if p != canonical]
        if others:
            order["prescription_ids"] = others
            order["items"] = [i for i in order.get("items") or [] if i.get("prescription_id") != canonical]
            continue
        order["lifecycle_status"] = "canceled"
        order["cancel_reason"] = "transferred_out"
        order["returned_to_stock_at"] = submitted_at
        if order.get("payment_status") == "authorized":
            order["payment_status"] = "voided"
    if prescription.get("fulfillment"):
        prescription["fulfillment"] = {**prescription["fulfillment"], "status": "no_active_fill"}
    prescription["prescription_status"] = "transferred"
    terms = prescription.setdefault("transfer", {})
    terms["remaining_transfers"] = max((verdict["remaining_transfers"] or 1) - 1, 0)
    return {
        "operation_reference": f"OP-{reference}",
        "transfer_request_reference": reference,
        "prescription_reference": canonical,
        "destination_pharmacy_label": destination,
        "status": "submitted",
        "submitted_at": submitted_at,
        "error": None,
    }


def _not_submitted(
    labels: tuple[str, str], error: str, status: str = "not_submitted", reference: str | None = None
) -> dict[str, object]:
    reference = reference or ""
    return {
        "operation_reference": f"OP-{reference}" if reference else "",
        "transfer_request_reference": reference,
        "prescription_reference": labels[0],
        "destination_pharmacy_label": labels[1],
        "status": status,
        "submitted_at": None,
        "error": error,
    }


def _outage(labels: tuple[str, str], failure: dict[str, object]) -> dict[str, object]:
    status = failure["status"] if failure["status"] in {"unknown", "unavailable"} else "not_submitted"
    return _not_submitted(labels, str(failure["error"]), str(status), failure["reference"])
