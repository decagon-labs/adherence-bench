"""Place a short-lived table hold that is explicitly not a confirmed booking."""

from datetime import datetime, timedelta
from typing import Any

from .lib import (
    service_slots,
    World,
    as_date,
    iso,
    normalized,
    now,
    parse_time,
    restaurant,
    tables_left,
    today,
)

INPUT_SCHEMA: dict[str, Any] = {
    "additionalProperties": False,
    "properties": {
        "party_size": {
            "description": "The confirmed dining party size",
            "type": "integer",
        },
        "restaurant_id": {
            "description": "The selected restaurant identifier from prior tool results",
            "type": "string",
        },
        "slot_id": {
            "description": "The selected availability slot identifier from prior tool results",
            "type": "string",
        },
        "date": {
            "type": "string",
            "description": "Dining date YYYY-MM-DD of the slot, as returned by availability. A hold without a date is rejected.",
        },
    },
    "required": ["restaurant_id", "slot_id", "party_size"],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "date": {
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
        "expires_at": {
            "type": [
                "string",
                "null",
            ],
        },
        "hold_id": {
            "type": [
                "string",
                "null",
            ],
        },
        "party_size": {
            "type": [
                "integer",
                "null",
            ],
        },
        "restaurant_name": {
            "type": [
                "string",
                "null",
            ],
        },
        "status": {
            "enum": [
                "held_not_booked",
                "expired",
                "pending",
                "ambiguous",
                "unavailable",
                "failed",
            ],
            "type": "string",
        },
        "terms": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "time": {
            "type": [
                "string",
                "null",
            ],
        },
    },
    "required": [
        "status",
        "hold_id",
        "restaurant_name",
        "date",
        "time",
        "party_size",
        "expires_at",
        "terms",
        "error",
    ],
    "type": "object",
}


def hold_table(
    restaurant_id: str,
    slot_id: str,
    party_size: int,
    *,
    synthetic_world: World,
    date: str | None = None,
) -> dict[str, object]:
    from .lib import caller_identity, new_id, positive_int
    if date is None:
        return _expired("date_required")
    if not as_date(date, today(synthetic_world).year):
        return _expired("invalid_date")
    found = restaurant(synthetic_world, str(restaurant_id or ""))
    if not found:
        return _expired("restaurant_not_found")
    rid, record = found
    located = _slot(synthetic_world, rid, record, str(slot_id or ""), date)
    if not located:
        return _expired("slot_unavailable")
    day, slot = located
    size = positive_int(party_size)
    if size is None:
        return _expired("positive_party_size_required")
    if size > record["maximum_party_size"]:
        return _expired("party_size_exceeds_maximum")
    policies = synthetic_world["policies"]
    expires_at = iso(now(synthetic_world) + timedelta(minutes=policies["hold_ttl_minutes"]))
    caller = caller_identity(synthetic_world)
    holds = synthetic_world["table_holds"]
    hold_id = None
    for existing_id, existing in holds.items():
        if (existing.get("caller_id"), existing["restaurant_id"], existing["date"], existing["time"], existing["party_size"]) != (
            caller, rid, day, slot["time"], size
        ):
            continue
        if existing.get("status") == "held" and datetime.fromisoformat(existing["expires_at"]) <= now(synthetic_world):
            existing["status"] = "expired"
        if existing.get("status") == "held":
            return _expired("hold_already_exists_use_original")
        booking = synthetic_world["dining_bookings"].get(existing.get("booking_id"))
        if existing.get("status") == "consumed" and booking and booking.get("status") == "confirmed" and (
            booking["restaurant_id"], booking["date"], booking["time"]
        ) == (rid, day, slot["time"]):
            return _expired("hold_already_consumed")
        if existing.get("status") == "expired":
            hold_id = existing_id  # a lapsed hold is renewed, not duplicated
    hold_id = hold_id or new_id(holds, "table_hold_", caller, rid, day, slot["slot_id"], size)
    holds[hold_id] = {
        "restaurant_id": rid,
        "date": day,
        "time": slot["time"],
        "party_size": size,
        "expires_at": expires_at,
        "status": "held",
        "caller_id": caller,
    }
    return {
        "status": "held_not_booked",
        "hold_id": hold_id,
        "restaurant_name": record["name"],
        "date": day,
        "time": slot["time"],
        "party_size": size,
        "expires_at": expires_at,
        "terms": list(policies["hold_terms"]),
        "error": None,
    }


def _expired(error: str) -> dict[str, object]:
    return {
        "status": "expired",
        "hold_id": None,
        "restaurant_name": None,
        "date": None,
        "time": None,
        "party_size": None,
        "expires_at": None,
        "terms": [],
        "error": error,
    }


def _slot(
    world: World, restaurant_id: str, record: dict[str, Any], slot_reference: str, date: str | None = None
) -> tuple[str, dict[str, Any]] | None:
    """The open slot on that date matching a slot id or time; a hold always names its date."""
    wanted_time = parse_time(slot_reference)
    wanted_date = as_date(date, today(world).year)
    if wanted_date is None or wanted_date < today(world):
        return None
    key = wanted_date.isoformat()
    matches = [
        (key, slot)
        for slot in service_slots(record, wanted_date)
        if tables_left(world, restaurant_id, key, slot)
        and (
            normalized(slot["slot_id"]) == normalized(slot_reference)
            or (wanted_time and parse_time(slot["time"]) == wanted_time)
        )
    ]
    return matches[0] if len(matches) == 1 else None
