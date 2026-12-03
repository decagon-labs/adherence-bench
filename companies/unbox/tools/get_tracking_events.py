"""Retrieve current carrier events and the destination-local delivery window for a bound order. Use it for status and arrival questions; report only the returned events and do not infer delivery from elapsed time alone."""

from zoneinfo import ZoneInfo

from .lib import World, destination_timezone, find_order, now

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "order_number": {
            "description": "The selected public order number",
            "type": "string",
        },
        "shipment_label": {
            "description": "The customer-safe shipment label when the order has multiple shipments",
            "type": ["string", "null"],
        },
    },
    "required": [
        "order_number",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "current_status": {
            "type": "string",
        },
        "destination_local_time": {
            "type": "string",
        },
        "destination_timezone": {
            "type": ["string", "null"],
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
                    "status": {
                        "type": "string",
                    },
                    "time": {
                        "type": "string",
                    },
                },
                "required": [
                    "time",
                    "status",
                ],
                "type": "object",
            },
            "type": "array",
        },
        "order_number": {
            "type": "string",
        },
        "promised_end": {
            "type": [
                "string",
                "null",
            ],
        },
        "promised_start": {
            "type": [
                "string",
                "null",
            ],
        },
        "shipment_label": {
            "type": "string",
        },
    },
    "required": [
        "order_number",
        "shipment_label",
        "current_status",
        "destination_timezone",
        "destination_local_time",
        "promised_start",
        "promised_end",
        "events",
        "error",
    ],
    "type": "object",
}


def get_tracking_events(order_number: str, shipment_label: str | None = None, *, synthetic_world: World):
    normalized_order_number = (order_number or "").strip().upper()
    label = (shipment_label or "").strip()
    found = find_order(synthetic_world, normalized_order_number)
    if found is None:
        return _not_found(synthetic_world, normalized_order_number, label)
    number, order = found
    if label:
        shipment = next(
            (s for s in order["shipments"] if s["shipment_label"].lower() == label.lower()), None
        )
    else:
        shipment = order["shipments"][0] if order["shipments"] else None
    if shipment is None:
        return _not_found(synthetic_world, normalized_order_number, label)
    return {
        "order_number": number,
        "shipment_label": shipment["shipment_label"],
        "current_status": shipment["status"],
        "destination_timezone": destination_timezone(order),
        "destination_local_time": now(synthetic_world)
        .astimezone(ZoneInfo(destination_timezone(order)))
        .isoformat(),
        "promised_start": shipment["promised_start"],
        "promised_end": shipment["promised_end"],
        "events": [dict(event) for event in shipment["events"]],
        "error": None,
    }


def _not_found(world: World, order_number: str, label: str):
    return {
        "order_number": order_number or None,
        "shipment_label": label or None,
        "current_status": "unknown",
        "destination_timezone": None,
        "destination_local_time": now(world).isoformat(),
        "promised_start": None,
        "promised_end": None,
        "events": [],
        "error": "shipment_not_found",
    }
