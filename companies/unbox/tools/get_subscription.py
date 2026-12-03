"""Return the current subscription record and its refill lines: quantities, usage facts, last delivery dates, next ship date."""

from typing import Any

from .lib import World

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "subscription_id": {
            "description": "Provide the public subscription ID",
            "type": "string",
        },
    },
    "required": ["subscription_id"],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "customer_email": {"type": ["string", "null"]},
        "destination": {"type": "string"},
        "status": {"type": "string"},
        "error": {"type": ["string", "null"]},
        "interval_days": {"type": "integer"},
        "lines": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "days_per_unit": {"type": "integer"},
                    "last_delivery_date": {"type": "string"},
                    "line_label": {"type": "string"},
                    "pods_per_day": {"type": "integer"},
                    "product_code": {"type": "string"},
                    "product_notices": {"type": "integer"},
                    "skipped_next": {"type": "boolean"},
                    "units_per_shipment": {"type": "integer"},
                },
                "required": ["line_label", "product_code", "units_per_shipment", "last_delivery_date", "skipped_next"],
                "type": "object",
            },
            "type": "array",
        },
        "name": {"type": "string"},
        "next_ship_date": {"type": "string"},
        "subscription_id": {"type": ["string", "null"]},
        "transit_days": {"type": "integer"},
    },
    "required": ["subscription_id", "customer_email", "name", "interval_days", "next_ship_date", "transit_days", "destination", "lines", "error"],
    "type": "object",
}


def find_subscription(world: World, subscription_id: str) -> tuple[str, dict[str, Any]] | None:
    wanted = (subscription_id or "").strip().casefold()
    for key, subscription in world["subscriptions"].items():
        if wanted == key.casefold():
            return key, subscription
    return None


def get_subscription(subscription_id: str, *, synthetic_world: World) -> dict[str, Any]:
    found = find_subscription(synthetic_world, subscription_id)
    if found is None:
        return {
            "subscription_id": (subscription_id or "").strip() or None,
            "customer_email": None,
            "name": "",
            "interval_days": 0,
            "next_ship_date": "",
            "transit_days": 0,
            "destination": "",
            "lines": [],
            "error": "subscription_not_found",
        }
    key, subscription = found
    return {
        "subscription_id": key,
        "customer_email": subscription["customer_email"],
        "name": subscription["name"],
        "interval_days": subscription["interval_days"],
        "next_ship_date": subscription["next_ship_date"],
        "transit_days": subscription["transit_days"],
        "destination": subscription["destination"],
        "status": subscription["status"],
        "lines": [
            # a notice on the product a line refills counts against that line
            {**line, "product_notices": int("availability_notice" in synthetic_world["products"][line["product_code"]])}
            for line in subscription["lines"]
        ],
        "error": None,
    }
