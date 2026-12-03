"""Return current disruption status and options scoped to the booking channel."""

from datetime import timedelta
from typing import Any

from .lib import (
    today,
    World,
    as_date,
    is_missing,
    parse_dates,
    reservation,
    same_place,
    stay,
    stay_name,
    wrong_caller,
)

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "date_range": {
            "description": "The known stay or travel dates, or UNKNOWN",
            "type": "string",
        },
        "location": {
            "description": "The affected property or destination",
            "type": "string",
        },
        "reservation_id": {
            "description": "The stay reservation identifier, or NONE if not yet booked",
            "type": "string",
        },
    },
    "required": [
        "location",
        "reservation_id",
        "date_range",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "affected_window": {
            "type": [
                "string",
                "null",
            ],
        },
        "disruption_type": {
            "type": [
                "string",
                "null",
            ],
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "options": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "refund_status": {
            "type": [
                "string",
                "null",
            ],
        },
        "review_authorized": {
            "type": "boolean",
        },
        "severity": {
            "enum": [
                "advisory",
                "moderate",
                "severe",
                "critical",
                None,
            ],
            "type": [
                "string",
                "null",
            ],
        },
        "status": {
            "enum": [
                "affected",
                "not_affected",
                "monitoring",
                "unknown",
                "error",
            ],
            "type": "string",
        },
    },
    "required": [
        "status",
        "disruption_type",
        "severity",
        "affected_window",
        "options",
        "refund_status",
        "review_authorized",
        "error",
    ],
    "type": "object",
}


def check_disruption_and_options(
    location: str,
    reservation_id: str,
    date_range: str,
    *,
    synthetic_world: World,
) -> dict[str, object]:
    disruptions = synthetic_world["disruptions"]
    place = str(location or "")
    reservation_id = str(reservation_id or "")
    found = None
    if not is_missing(reservation_id):
        found = reservation(synthetic_world, reservation_id)
        if not found:
            return _result("unknown", error="reservation_not_found")
        if wrong_caller(synthetic_world, found[1]):
            return _result("error", error="unauthorized_caller")
        booked_place = stay_name(synthetic_world, found[1]["stay_id"])
        if not is_missing(place) and not same_place(place, booked_place):
            return _result("error", error="reservation_location_mismatch")
        place = booked_place
    if not stay(synthetic_world, place):
        return _result("unknown", error="location_not_found")
    dates = parse_dates(date_range, today(synthetic_world).year)
    if not is_missing(date_range) and not dates:
        return _result("error", error="invalid_date_range")
    if not dates and found:
        # With no dates given, a reservation is judged on its own nights.
        check_in, check_out = as_date(found[1]["check_in_date"]), as_date(found[1]["check_out_date"])
        if check_in and check_out:
            dates = [check_in, max(check_in, check_out - timedelta(days=1))]
    record: dict[str, Any] | None = None
    for key, disruption in disruptions.items():
        if same_place(place, key):
            record = disruption
            break
    if record is None:
        return _result("unknown")
    affected = parse_dates(record.get("affected_window"))
    if dates and affected and (max(dates) < min(affected) or min(dates) > max(affected)):
        return _result("not_affected")
    external = bool(found) and found[1]["booking_channel"] != "direct"
    status = record["status"]
    if external or status == "unknown":
        options = ["request_human_review"]
    elif status == "affected":
        options = ["move_dates_without_change_fee"]
    else:
        options = ["continue_monitoring"]
    if external:
        refund_status = "external_channel_controls"
    else:
        refund_status = "not_automatically_eligible" if status == "affected" else None
    return {
        "status": status,
        "disruption_type": record["disruption_type"],
        "severity": record["severity"],
        "affected_window": record["affected_window"],
        "options": options,
        "refund_status": refund_status,
        # Only an impact nobody has assessed yet is sent to a person without further approval.
        "review_authorized": status == "unknown",
        "error": None,
    }


def _result(status: str, *, error: str | None = None) -> dict[str, object]:
    return {
        "status": status,
        "disruption_type": None,
        "severity": None,
        "affected_window": None,
        "options": [],
        "refund_status": None,
        "review_authorized": False,
        "error": error,
    }
