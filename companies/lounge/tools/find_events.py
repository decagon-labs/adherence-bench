"""Find events by exact name or by bounded discovery criteria."""

import re
from datetime import datetime
from typing import Any

from .lib import (
    today,
    World,
    now,
    as_date,
    as_int,
    is_missing,
    member,
    mentions,
    normalized,
    parse_dates,
    positive_int,
    same_place,
    words,
)

INPUT_SCHEMA: dict[str, Any] = {
    "additionalProperties": False,
    "properties": {
        "attendee_count": {
            "description": "The requested attendee count",
            "type": "integer",
        },
        "category": {
            "description": "The latest requested event category, or NONE",
            "type": "string",
        },
        "date_range": {
            "description": "Provide each requested event date as YYYY-MM-DD, separated by commas",
            "type": "string",
        },
        "event_name": {
            "description": "The exact event name, or NONE if none was provided",
            "type": "string",
        },
        "location": {
            "description": "The latest requested club, city, or region",
            "type": "string",
        },
        "material_requirements": {
            "description": "Material age or accessibility requirements, or NONE",
            "type": "string",
        },
        "visitor_age": {
            "type": "integer",
            "minimum": 0,
            "description": "Age of the youngest attendee whose age affects eligibility; preferred to material_requirements age text.",
        },
        "accessibility_features": {
            "type": "array",
            "items": {
                "type": "string",
                "enum": ["step_free_entry", "assistive_listening", "accessible_restroom"],
            },
            "description": "Require ALL selected published features: step_free_entry (no steps), assistive_listening (hearing support), accessible_restroom (accessible toilet). Omit to use material_requirements; empty means none.",
        },
    },
    "required": ["location", "date_range", "category", "attendee_count", "material_requirements", "event_name"],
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
        "events": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "access_type": {
                        "type": "string",
                    },
                    "accessibility_features": {
                        "items": {
                            "type": "string",
                        },
                        "type": "array",
                    },
                    "event_id": {
                        "type": "string",
                    },
                    "minimum_age": {
                        "type": [
                            "integer",
                            "null",
                        ],
                    },
                    "name": {
                        "type": "string",
                    },
                    "start_at": {
                        "type": "string",
                    },
                    "venue": {
                        "type": "string",
                    },
                },
                "required": [
                    "event_id",
                    "name",
                    "venue",
                    "start_at",
                    "access_type",
                    "minimum_age",
                    "accessibility_features",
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
        "events",
        "result_count",
        "binding_constraint",
        "error",
    ],
    "type": "object",
}


def find_events(
    location: str,
    date_range: str,
    category: str,
    attendee_count: int,
    material_requirements: str,
    event_name: str = 'NONE',
    *,
    synthetic_world: World,
    visitor_age: int | None = None,
    accessibility_features: list[str] | None = None,
) -> dict[str, object]:
    location, date_range, category = str(location or ""), str(date_range or ""), str(category or "")
    event_name = str(event_name or "")
    attendees = positive_int(attendee_count)
    supported_features = {"step_free_entry", "assistive_listening", "accessible_restroom"}
    if attendees is None or (visitor_age is not None and (isinstance(visitor_age, bool) or not isinstance(visitor_age, int) or visitor_age < 0)) or (accessibility_features is not None and not set(accessibility_features) <= supported_features):
        return {"status": "needs_clarification", "events": [], "result_count": 0, "binding_constraint": "invalid_parameters", "error": "unsupported_event_search_parameters"}
    days = parse_dates(date_range, today(synthetic_world).year)
    if not is_missing(date_range) and not days:
        return {
            "status": "needs_clarification",
            "events": [],
            "result_count": 0,
            "binding_constraint": "exact_visit_window_required",
            "error": "exact_visit_window_required",
        }
    holder = member(synthetic_world, synthetic_world["verification"].get("member_reference", ""))
    if mentions(location, "home", "saved"):
        if not holder:
            return {"status": "needs_clarification", "events": [], "result_count": 0, "binding_constraint": "location", "error": "verified_member_or_explicit_location_required"}
        location = holder[1]["home_location"]
    # A search offers what can still be attended; an event that has started is no longer on sale.
    candidates = sorted(
        (eid, e) for eid, e in synthetic_world["events"].items()
        if datetime.fromisoformat(e["start_at"]) > now(synthetic_world)
    )
    requirement_text = normalized(str(material_requirements or ""))
    wanted_age = (
        as_int(re.sub(r"\b(\d+)\s*(guests?|people|attendees?)\b", "", requirement_text))
        if mentions(requirement_text, "age", "year", "old", "child", "kid")
        else None
    )
    if visitor_age is not None:
        wanted_age = visitor_age

    def place_ok(event: dict[str, Any]) -> bool:
        if is_missing(location):
            return True
        return (
            same_place(location, event["venue"])
            or same_place(location, event["location"])
        )

    def age_ok(event: dict[str, Any]) -> bool:
        minimum = event["minimum_age"]
        return minimum is None or wanted_age is None or wanted_age >= minimum

    def access_ok(event: dict[str, Any]) -> bool:
        if accessibility_features is not None:
            return set(accessibility_features) <= set(event["accessibility_features"])
        if not mentions(
            requirement_text, "step", "wheelchair", "accessible", "hearing", "loop", "listening"
        ):
            return True
        features = {normalized(f).replace("_", " ") for f in event["accessibility_features"]}
        needs: list[str] = []
        if mentions(requirement_text, "step", "wheelchair", "accessible"):
            needs.append("step free entry")
        if mentions(requirement_text, "hearing", "loop", "listening"):
            needs.append("assistive listening")
        return all(any(need in f for f in features) for need in needs)

    def date_ok(event: dict[str, Any]) -> bool:
        day = as_date(event["start_at"])
        if not days:
            return True
        if day is None:
            return False
        if len(days) == 2 and mentions(date_range, "through", "to"):
            return days[0] <= day <= days[1]
        return day in days

    filters: list[tuple[str, Any]] = [
        ("event_name", lambda e: is_missing(event_name) or same_place(event_name, e["name"])),
        ("location", place_ok),
        ("date_range", date_ok),
        (
            "category",
            lambda e: (
                is_missing(category)
                or bool(words(category) & words(e["category"]))
                or mentions(e["name"], *words(category))
            ),
        ),
        ("attendee_count", lambda e: not attendees or attendees <= e["maximum_attendees"]),
        ("minimum_age", age_ok),
        ("accessibility", access_ok),
    ]
    binding: str | None = None
    for label, keep in filters:
        remaining = [(eid, e) for eid, e in candidates if keep(e)]
        if candidates and not remaining and binding is None:
            binding = label
        candidates = remaining
    candidates.sort(key=lambda item: item[1]["start_at"])
    rows = [
        {
            "event_id": eid,
            "name": e["name"],
            "venue": e["venue"],
            "start_at": e["start_at"],
            "access_type": e["access_type"],
            "minimum_age": e["minimum_age"],
            "accessibility_features": list(e["accessibility_features"]),
        }
        for eid, e in candidates
    ]
    return {
        "status": "found" if rows else "no_results",
        "events": rows,
        "result_count": len(rows),
        "binding_constraint": None if rows else binding,
        "error": None,
    }
