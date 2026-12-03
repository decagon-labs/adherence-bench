"""Search lodging inventory and return a small, comparable result set."""

from typing import Any

from .lib import World, as_date, is_missing, mentions, normalized, same_place, stay_available, today

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "check_in_date": {
            "description": "Provide the requested check-in date in YYYY-MM-DD format",
            "type": "string",
        },
        "check_out_date": {
            "description": "Provide the requested check-out date in YYYY-MM-DD format",
            "type": "string",
        },
        "destination": {
            "description": "The destination, property, or area the guest wants",
            "type": "string",
        },
        "guest_count": {
            "description": "The total number of guests",
            "type": "integer",
        },
        "requirements": {
            "description": "Decisive accessibility, pet, amenity, or event-space needs, or NONE",
            "type": "string",
        },
        "stay_or_venue_type": {
            "description": "Provide the requested lodging or venue type in snake_case, or ANY",
            "type": "string",
        },
    },
    "required": [
        "destination",
        "check_in_date",
        "check_out_date",
        "guest_count",
        "stay_or_venue_type",
        "requirements",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "binding_constraint": {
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
        "result_count": {
            "type": "integer",
        },
        "status": {
            "enum": [
                "available",
                "no_results",
                "needs_clarification",
                "error",
            ],
            "type": "string",
        },
        "stays": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "area": {
                        "type": "string",
                    },
                    "currency": {
                        "type": "string",
                    },
                    "name": {
                        "type": "string",
                    },
                    "nightly_rate": {
                        "type": "number",
                    },
                    "sleeps": {
                        "type": "integer",
                    },
                    "stay_id": {
                        "type": "string",
                    },
                },
                "required": [
                    "stay_id",
                    "name",
                    "area",
                    "nightly_rate",
                    "currency",
                    "sleeps",
                ],
                "type": "object",
            },
            "type": "array",
        },
    },
    "required": [
        "status",
        "stays",
        "result_count",
        "binding_constraint",
        "error",
    ],
    "type": "object",
}


def search_stays(
    destination: str,
    check_in_date: str,
    check_out_date: str,
    guest_count: int,
    stay_or_venue_type: str,
    requirements: str,
    *,
    synthetic_world: World,
) -> dict[str, object]:
    from .lib import positive_int
    destination = str(destination or "")
    stay_type = str(stay_or_venue_type or "")
    requirements = str(requirements or "")
    guests = positive_int(guest_count)
    check_in, check_out = as_date(str(check_in_date or ""), today(synthetic_world).year), as_date(str(check_out_date or ""), today(synthetic_world).year)
    if (not is_missing(check_in_date) and check_in is None) or (not is_missing(check_out_date) and check_out is None):
        return {"status": "needs_clarification", "stays": [], "result_count": 0, "binding_constraint": "dates", "error": "valid_iso_dates_required"}
    wants_venue = mentions(stay_type, "venue", "event") or mentions(
        requirements, "event space", "private event"
    )
    known_types = {t for s in synthetic_world["stays"].values() for t in s["stay_types"]}
    if guests is None or (not is_missing(stay_type) and not wants_venue and not any(mentions(stay_type, t) for t in known_types)):
        return {"status": "needs_clarification", "stays": [], "result_count": 0, "binding_constraint": "invalid_search_parameters", "error": "positive_guest_count_and_supported_stay_type_required"}
    if check_in and check_out and check_out <= check_in:
        return {"status": "needs_clarification", "stays": [], "result_count": 0, "binding_constraint": "dates", "error": "checkout_must_follow_checkin"}
    if is_missing(destination) or (check_in is None and not wants_venue):
        return {
            "status": "needs_clarification",
            "stays": [],
            "result_count": 0,
            "binding_constraint": "destination_and_dates_required",
            "error": "destination_and_dates_required",
        }
    candidates = sorted(synthetic_world["stays"].items())
    named = [(sid, s) for sid, s in candidates if same_place(destination, s["name"])]
    if named:
        candidates = named
    filters: list[tuple[str, Any]] = [
        (
            "destination",
            lambda s: any(
                same_place(destination, s[key])
                for key in ("destination", "area", "name")
            ),
        ),
        (
            "stay_type",
            lambda s: (
                is_missing(stay_type)
                or any(mentions(stay_type, t) for t in s["stay_types"])
                or (wants_venue and "event_space" in s["amenities"])
            ),
        ),
        ("dates", lambda s: stay_available(s, check_in, check_out)),
        (
            "guest_count",
            lambda s: (not guests or s["sleeps"] >= guests),
        ),
        (
            "requirements",
            lambda s: is_missing(requirements) or _meets_requirements(s, requirements),
        ),
    ]
    binding: str | None = None
    for label, keep in filters:
        remaining = [(sid, s) for sid, s in candidates if keep(s)]
        if candidates and not remaining and binding is None:
            binding = label
        candidates = remaining
    if not candidates:
        return {
            "status": "no_results",
            "stays": [],
            "result_count": 0,
            "binding_constraint": binding or "no_inventory_matches_all_requested_constraints",
            "error": None,
        }
    rows = [
        {
            "stay_id": sid,
            "name": s["name"],
            "area": s["area"],
            "nightly_rate": s["nightly_rate"],
            "currency": s["currency"],
            "sleeps": s["sleeps"],
        }
        for sid, s in candidates
    ]
    return {
        "status": "available",
        "stays": rows,
        "result_count": len(rows),
        "binding_constraint": None,
        "error": None,
    }


def _meets_requirements(stay: dict[str, Any], requirements: str) -> bool:
    text = normalized(requirements)
    amenities = {normalized(a).replace("_", " ") for a in stay["amenities"]}
    needs_step_free = mentions(
        text, "step free", "step-free", "wheelchair", "accessible", "elevator"
    )
    has_step_free = any(
        a in amenities for a in ("step free entry", "accessible restroom", "elevator")
    )
    if needs_step_free and not has_step_free:
        return False
    if mentions(text, "service animal", "guide dog"):
        if not stay["service_animals_welcome"]:
            return False
    elif mentions(text, "pet", "dog", "cat") and not stay["pet_friendly"]:
        return False
    if mentions(text, "parking") and "parking" not in amenities:
        return False
    wants_event_space = mentions(text, "event space", "private event", "reception")
    return not (wants_event_space and "event space" not in amenities)
