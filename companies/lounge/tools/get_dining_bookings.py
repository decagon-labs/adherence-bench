"""List a member's restaurant bookings without a booking reference."""

from .lib import World, as_date, is_missing, member, normalized, set_verified_member, today

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "date": {
            "description": "The booking date as YYYY-MM-DD, or NONE for all upcoming bookings",
            "type": "string",
        },
        "last_name": {
            "description": "The member's last name",
            "type": "string",
        },
        "member_reference": {
            "description": "The member number or member reference",
            "type": "string",
        },
    },
    "required": [
        "member_reference",
        "last_name",
        "date",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {
            "type": "string",
            "enum": [
                "found",
                "no_bookings",
                "not_found",
                "identity_mismatch",
            ],
        },
        "bookings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "booking_id": {"type": "string"},
                    "restaurant_id": {"type": "string"},
                    "restaurant_name": {"type": "string"},
                    "date": {"type": "string"},
                    "time": {"type": "string"},
                    "party_size": {"type": "integer"},
                    "status": {"type": "string"},
                    "notes": {"type": "array", "items": {"type": "string"}},
                },
                "required": [
                    "booking_id",
                    "restaurant_id",
                    "restaurant_name",
                    "date",
                    "time",
                    "party_size",
                    "status",
                    "notes",
                ],
            },
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
    },
    "required": [
        "status",
        "bookings",
        "error",
    ],
}


def get_dining_bookings(
    member_reference: str,
    last_name: str,
    date: str,
    *,
    synthetic_world: World,
) -> dict[str, object]:
    found = member(synthetic_world, str(member_reference or ""))
    if not found:
        set_verified_member(synthetic_world, None)
        return {"status": "not_found", "bookings": [], "error": "member_not_found"}
    reference, record = found
    if is_missing(last_name) or normalized(record["last_name"]) != normalized(str(last_name)):
        set_verified_member(synthetic_world, None)
        return {"status": "identity_mismatch", "bookings": [], "error": "last_name_does_not_match"}
    set_verified_member(synthetic_world, reference)
    day = as_date(str(date or ""), today(synthetic_world).year)
    restaurants = synthetic_world["restaurants"]
    rows = [
        {
            "booking_id": booking_id,
            "restaurant_id": booking["restaurant_id"],
            "restaurant_name": restaurants[booking["restaurant_id"]]["name"],
            "date": booking["date"],
            "time": booking["time"],
            "party_size": booking["party_size"],
            "status": booking["status"],
            "notes": list(booking["notes"]),
        }
        for booking_id, booking in sorted(synthetic_world["dining_bookings"].items())
        if booking.get("member_id") == reference
        and booking["status"] != "cancelled"
        and (day is None or booking["date"] == day.isoformat())
    ]
    return {"status": "found" if rows else "no_bookings", "bookings": rows, "error": None}
