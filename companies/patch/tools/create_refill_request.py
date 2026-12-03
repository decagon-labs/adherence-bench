"""Create one refill request after explicit patient confirmation.

The returned state describes submission only; it does not prove that medication
is ready, dispensed, or paid for."""

import math
from datetime import date, timedelta

from .caller import Caller
from .lib import (
    CALLER_UNIDENTIFIED,
    World,
    as_date,
    caller_patient,
    digest,
    lookup_prescription,
    now,
    outage,
    prescription_lookup_error,
    refill_status,
    today,
)


INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "fulfillment_method": {
            "description": "The confirmed fulfillment method.",
            "enum": [
                "pickup",
                "delivery",
            ],
            "type": "string",
        },
        "prescription_reference": {
            "description": "The public prescription reference the patient confirmed for refill. Only this patient's records are accessible.",
            "type": "string",
        },
        "refill_confirmed": {
            "description": "Determine whether the patient explicitly confirmed submitting this refill request.",
            "type": "boolean",
        },
        "early_refill_reason": {
            "description": "Use travel only for a stated trip with an available travel override, emergency_supply only for the pending-renewal exception, and none otherwise.",
            "default": "none",
            "enum": ["none", "travel", "emergency_supply"],
            "type": "string",
        },
        "coverage_route": {
            "description": "Use only when current coverage and fill history validate the transition-fill exception.",
            "enum": ["transition_fill"],
            "type": "string",
        },
    },
    "required": [
        "prescription_reference",
        "fulfillment_method",
        "refill_confirmed",
    ],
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
        "estimated_ready_at": {
            "type": [
                "string",
                "null",
            ],
        },
        "fulfillment_method": {
            "enum": [
                "pickup",
                "delivery",
                None,
            ],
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
        "request_reference": {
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
            "early_refill_override_applied": {"type": "boolean"},
        "early_refill_reason": {
            "enum": ["none", "travel", "emergency_supply"],
            "type": "string",
        },
    },
    "required": [
        "operation_reference",
        "request_reference",
        "prescription_reference",
        "status",
        "fulfillment_method",
        "estimated_ready_at",
        "error",
    ],
    "type": "object",
}

def create_refill_request(
    prescription_reference: str,
    fulfillment_method: str,
    refill_confirmed: bool,
    early_refill_reason: str | None = None,
    coverage_route: str | None = None,
    *,
    synthetic_world: World,
    caller: Caller | None = None,
) -> dict[str, object]:
    prescription_reference = str(prescription_reference or "").strip()
    method = str(fulfillment_method or "").strip().lower()
    early_refill_reason = str(early_refill_reason or "none").strip().lower()
    patient_id = caller_patient(synthetic_world, caller)
    if caller is not None and patient_id is None:
        return _not_submitted(prescription_reference, method, CALLER_UNIDENTIFIED)
    found = lookup_prescription(synthetic_world, prescription_reference, patient_id)
    if found.status != "resolved":
        return _not_submitted(
            prescription_reference, method, prescription_lookup_error(found)
        )
    canonical, prescription = found.canonical, found.record
    if method not in {"pickup", "delivery"}:
        return _not_submitted(
            canonical, method, "Fulfillment must be pickup or delivery."
        )
    if early_refill_reason not in {"none", "travel", "emergency_supply"}:
        return _not_submitted(
            canonical, method, "The early-refill reason is invalid."
        )
    status = refill_status(synthetic_world, prescription)
    if coverage_route is not None:
        if coverage_route != "transition_fill":
            return _not_submitted(
                canonical, method, "The requested coverage route is invalid."
            )
        coverage = (synthetic_world.get("coverage") or {}).get(canonical) or {}
        effective_date = as_date(coverage.get("formulary_change_effective"))
        within_transition_period = (
            effective_date is not None
            and 0 <= (today(synthetic_world) - effective_date).days <= 90
        )
        prior_paid_fill = any(
            canonical in (order.get("prescription_ids") or [])
            and (
                patient_id is None
                or order.get("patient_reference") in {None, patient_id}
            )
            and (fill_date := as_date(order.get("fill_date"))) is not None
            and effective_date is not None
            and fill_date < effective_date
            and bool(str(order.get("patient_paid") or "").strip())
            for order in (synthetic_world.get("orders") or {}).values()
        )
        route_already_used = any(
            request.get("prescription_reference") == canonical
            and request.get("coverage_route") == "transition_fill"
            for request in (synthetic_world.get("refill_requests") or {}).values()
        )
        if (
            prescription.get("prescription_status") != "active"
            or coverage.get("formulary_status") != "non_formulary"
            or not within_transition_period
            or not prior_paid_fill
            or route_already_used
            or prescription.get("days_supply") != 30
            or status != "eligible"
        ):
            return _not_submitted(
                canonical,
                method,
                "This coverage route is unavailable because the formulary, prior-fill, or refill records do not meet its requirements.",
            )
    terms = prescription.get("refill") or {}
    if early_refill_reason == "emergency_supply":
        units_per_day = prescription.get("current_units_per_day")
        if (
            not isinstance(units_per_day, (int, float))
            or isinstance(units_per_day, bool)
            or not math.isfinite(units_per_day)
            or units_per_day <= 0
        ):
            return _not_submitted(
                canonical,
                method,
                "The 7-day emergency supply quantity cannot be determined from the prescription.",
            )
        emergency_quantity = math.floor(units_per_day * 7)
        if emergency_quantity < 1:
            return _not_submitted(
                canonical,
                method,
                "The prescription does not support a whole-unit 7-day emergency supply.",
            )

    current_date = today(synthetic_world)
    early_override = terms.get("early_override") or {}
    override_applied = (
        status == "too_soon"
        and early_refill_reason == "travel"
        and early_override.get("status") == "available"
        and "travel" in (early_override.get("allowed_reasons") or [])
    )
    renewal_pending_since = as_date(prescription.get("renewal_pending_since"))
    pending_business_days = 0
    if renewal_pending_since:
        day = renewal_pending_since
        while day < current_date:
            day += timedelta(days=1)
            if day < current_date and day.weekday() < 5:
                pending_business_days += 1
    prior_emergency_supply = as_date(prescription.get("prior_emergency_supply_at"))
    emergency_supply_allowed = (
        status == "no_refills_remaining"
        and pending_business_days > 2
        and prescription.get("maintenance_medication") is True
        and prescription.get("controlled_schedule") is None
        and (
            prior_emergency_supply is None
            or prior_emergency_supply < current_date - timedelta(days=90)
        )
        and prescription.get("emergency_supply_history_complete") is True
    )
    exception_applied = (
        early_refill_reason == "emergency_supply" and emergency_supply_allowed
    )
    if status == "too_soon" and early_refill_reason == "travel" and not override_applied:
        return _not_submitted(
            canonical,
            method,
            "An early refill override for travel is not available.",
        )
    if status != "eligible" and not override_applied and not exception_applied:
        detail = {"too_soon": "The prescription is too soon for refill."}.get(
            status, "The prescription is not eligible for this refill request."
        )
        return _not_submitted(canonical, method, detail)
    if not refill_confirmed:
        return _not_submitted(
            canonical, method, "Current confirmation is required before submission."
        )
    if failure := outage(synthetic_world, "refill_request", scope=canonical):
        status = failure["status"] if failure["status"] in {"unknown", "unavailable"} else "not_submitted"
        return _not_submitted(
            canonical, method, failure["error"], status, failure["reference"]
        )
    reference = f"REF-{digest(canonical, method)}"
    ready_at = (prescription.get("refill") or {}).get("estimated_ready_at") or (
        now(synthetic_world)
        + timedelta(hours=synthetic_world["policies"]["refill_ready_hours"])
    ).isoformat()
    request = {
        "prescription_reference": canonical,
        "fulfillment_method": method,
        "operation_reference": f"OP-{reference}",
        "estimated_ready_at": ready_at,
        "status": "submitted",
        "submitted_at": now(synthetic_world).isoformat(),
    }
    extended_call = early_refill_reason != "none" or coverage_route is not None
    if extended_call:
        request.update(
            {
                "early_refill_reason": early_refill_reason,
                "early_refill_override_applied": override_applied,
            }
        )
    if coverage_route is not None:
        request["coverage_route"] = coverage_route
    repeated = reference in synthetic_world.setdefault("refill_requests", {})
    synthetic_world["refill_requests"][reference] = request
    terms = prescription.setdefault("refill", {})
    if not repeated and (count := terms.get("refills_remaining")) is not None:
        terms["refills_remaining"] = max(count - 1, 0)
    prescription["fulfillment"] = {
        **(prescription.get("fulfillment") or {}),
        "status": "processing",
        "fulfillment_method": method,
        "estimated_ready_at": ready_at,
        "refill_request_id": reference,
    }
    result = {
        "operation_reference": f"OP-{reference}",
        "request_reference": reference,
        "prescription_reference": canonical,
        "status": "submitted",
        "fulfillment_method": method,
        "estimated_ready_at": ready_at,
        "error": None,
    }
    if extended_call:
        result.update(
            {
                "early_refill_override_applied": override_applied,
                "early_refill_reason": early_refill_reason,
            }
        )
    return result


def _not_submitted(
    prescription_reference: str,
    method: str,
    error: str,
    status: str = "not_submitted",
    reference: str | None = None,
) -> dict[str, object]:
    reference = reference or ""
    return {
        "operation_reference": f"OP-{reference}" if reference else "",
        "request_reference": reference,
        "prescription_reference": prescription_reference,
        "status": status,
        "fulfillment_method": method if method in {"pickup", "delivery"} else None,
        "estimated_ready_at": None,
        "error": error,
    }
