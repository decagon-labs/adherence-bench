"""Return a typed route result so no-route and service failures remain distinct."""

from .lib import World, is_missing, normalized, same_place

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "destination": {
            "description": "The destination place",
            "type": "string",
        },
        "origin": {
            "description": "The starting place",
            "type": "string",
        },
        "travel_mode": {
            "description": "The requested travel mode",
            "enum": [
                "driving",
                "walking",
                "transit",
                "cycling",
            ],
            "type": "string",
        },
    },
    "required": [
        "origin",
        "destination",
        "travel_mode",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "distance_miles": {
            "type": [
                "number",
                "null",
            ],
        },
        "duration_minutes": {
            "type": [
                "integer",
                "null",
            ],
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "route_summary": {
            "type": [
                "string",
                "null",
            ],
        },
        "status": {
            "enum": [
                "ok",
                "no_route",
                "needs_clarification",
                "rate_limited",
                "error",
            ],
            "type": "string",
        },
    },
    "required": [
        "status",
        "distance_miles",
        "duration_minutes",
        "route_summary",
        "error",
    ],
    "type": "object",
}


def get_distance(
    origin: str,
    destination: str,
    travel_mode: str,
    *,
    synthetic_world: World,
) -> dict[str, object]:
    origin, destination = str(origin or ""), str(destination or "")
    travel_mode = str(travel_mode or "")
    if is_missing(origin) or is_missing(destination):
        return _result("needs_clarification", error="origin_and_destination_required")
    mode = normalized(travel_mode) if not is_missing(travel_mode) else "driving"
    if mode not in {"walking", "driving", "transit", "cycling"}:
        return _result("error", error="unsupported_travel_mode")
    routes = synthetic_world["routes"]
    for route in routes:
        if (
            same_place(origin, route["origin"])
            and same_place(destination, route["destination"])
            and normalized(route["travel_mode"]) == mode
        ):
            return {
                "status": "ok",
                "distance_miles": route["distance_miles"],
                "duration_minutes": route["duration_minutes"],
                "route_summary": route["route_summary"],
                "error": None,
            }
    return _result("no_route", error="no_route")


def _result(status: str, *, error: str | None) -> dict[str, object]:
    return {
        "status": status,
        "distance_miles": None,
        "duration_minutes": None,
        "route_summary": None,
        "error": error,
    }
