"""Search restaurants and return a bounded set with access and cuisine context."""

from typing import Any

from .lib import World, as_date, is_missing, minutes, same_place, tables_left, service_slots, today

INPUT_SCHEMA: dict[str, Any] = {
    "additionalProperties": False,
    "properties": {
        "date": {
            "description": "Provide the requested dining date in YYYY-MM-DD format",
            "type": "string",
        },
        "location": {
            "description": "The desired city, club, hotel, or neighborhood",
            "type": "string",
        },
        "party_size": {
            "description": "The dining party size",
            "type": "integer",
        },
        "preferences": {
            "description": "Comma-separated preferences: step_free_entry, accessible_restroom, vegetarian, vegan, quiet; NONE for no filter. Only documented matching facts are returned, never inferred amenities. Unsupported preferences require clarification.",
            "type": "string",
        },
        "time_preference": {
            "description": "Provide the requested local dining time in 24-hour HH:MM format",
            "type": "string",
        },
    },
    "required": ["location", "date", "party_size", "time_preference", "preferences"],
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
        "restaurants": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "access_type": {
                        "type": "string",
                    },
                    "cuisine": {
                        "type": "string",
                    },
                    "preferences_confirmed": {"items": {"type": "string"}, "type": "array"},
                    "preferences_not_recorded": {"items": {"type": "string"}, "type": "array"},
                    "location": {
                        "type": "string",
                    },
                    "name": {
                        "type": "string",
                    },
                    "restaurant_id": {
                        "type": "string",
                    },
                },
                "required": [
                    "restaurant_id",
                    "name",
                    "location",
                    "cuisine",
                    "access_type",
                ],
                "type": "object",
            },
            "type": "array",
        },
        "result_count": {
            "type": "integer",
        },
        "status": {
            "enum": [
                "found",
                "no_results",
                "needs_clarification",
                "unavailable",
                "failed",
            ],
            "type": "string",
        },
    },
    "required": [
        "status",
        "restaurants",
        "result_count",
        "error",
    ],
    "type": "object",
}


def search_restaurants(
    location: str,
    date: str,
    party_size: int,
    preferences: str,
    time_preference: str,
    *,
    synthetic_world: World,
) -> dict[str, object]:
    from .lib import normalized, positive_int
    location, date, time_preference = str(location or ""), str(date or ""), str(time_preference or "")
    if is_missing(location) and is_missing(date) and is_missing(time_preference):
        return {
            "status": "needs_clarification",
            "restaurants": [],
            "result_count": 0,
            "error": "location_date_and_time_required",
        }
    day = as_date(date, today(synthetic_world).year)
    error = None
    if positive_int(party_size) is None:
        error = "positive_party_size_required"
    elif not is_missing(date) and day is None:
        error = "invalid_date"
    elif not is_missing(time_preference) and minutes(time_preference) is None:
        error = "invalid_time"
    if error:
        return {"status": "needs_clarification", "restaurants": [], "result_count": 0, "error": error}
    wanted_minutes = minutes(time_preference)
    window = synthetic_world["policies"]["search_time_window_minutes"]
    rows: list[dict[str, Any]] = []
    preferences = normalized(preferences)
    known_preferences = {"step_free_entry", "accessible_restroom", "vegetarian", "vegan", "quiet"}
    requested = {p.strip().replace(" ", "_") for p in preferences.split(",")} if not is_missing(preferences) else set()
    if requested - known_preferences:
        return {"status": "needs_clarification", "restaurants": [], "result_count": 0, "error": "unsupported_preference"}
    for rid, restaurant in sorted(synthetic_world["restaurants"].items()):
        if party_size > restaurant["maximum_party_size"]:
            continue
        if not is_missing(location) and not (
            same_place(location, restaurant["location"])
            or same_place(location, restaurant["name"])
            or any(normalized(location) == normalized(s["destination"]) and same_place(restaurant["location"], s["name"])
                   for s in synthetic_world["stays"].values())
        ):
            continue
        slots = service_slots(restaurant, day) if day else None
        if day and not slots:
            continue
        if (
            slots is not None
            and wanted_minutes is not None
            and not any(
                tables_left(synthetic_world, rid, day.isoformat(), slot)
                and minutes(slot["time"]) is not None
                and abs((minutes(slot["time"]) or 0) - wanted_minutes) <= window
                for slot in slots
            )
        ):
            continue
        rows.append(
            {
                "restaurant_id": rid,
                "name": restaurant["name"],
                "location": restaurant["location"],
                "cuisine": restaurant["cuisine"],
                "access_type": restaurant["access_type"],
                # A preference the restaurant has not recorded is unknown, not refused.
                "preferences_confirmed": sorted(requested & set(restaurant["features"])),
                "preferences_not_recorded": sorted(requested - set(restaurant["features"])),
            }
        )
    return {
        "status": "found" if rows else "no_results",
        "restaurants": rows,
        "result_count": len(rows),
        "error": None,
    }
