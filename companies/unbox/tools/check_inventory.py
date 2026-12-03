"""Check current stock and fulfillment options for one product and destination. Use it before promising availability or a delivery window; it returns operational facts and does not decide whether the customer should order."""

from datetime import timedelta

from .lib import World, find_product, today

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "destination_postal_code": {
            "description": "The destination postal code for fulfillment",
            "type": "string",
        },
        "product_code": {
            "description": "The public product code for the selected product",
            "type": "string",
        },
    },
    "required": [
        "product_code",
        "destination_postal_code",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "available_quantity": {
            "type": "integer",
        },
        "destination_postal_code": {
            "type": "string",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "fulfillment_options": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "delivery_end_date": {
                        "type": "string",
                    },
                    "delivery_start_date": {
                        "type": "string",
                    },
                    "price_usd": {
                        "type": "number",
                    },
                    "service": {
                        "type": "string",
                    },
                },
                "required": [
                    "service",
                    "delivery_start_date",
                    "delivery_end_date",
                    "price_usd",
                ],
                "type": "object",
            },
            "type": "array",
        },
        "in_stock": {
            "type": "boolean",
        },
        "product_code": {
            "type": "string",
        },
    },
    "required": [
        "product_code",
        "destination_postal_code",
        "in_stock",
        "available_quantity",
        "fulfillment_options",
        "error",
    ],
    "type": "object",
}


def check_inventory(product_code: str, destination_postal_code: str, *, synthetic_world: World):
    normalized_code = (product_code or "").strip().upper()
    postal_code = (destination_postal_code or "").strip()
    found = find_product(synthetic_world, normalized_code)
    if found is None:
        return _unavailable(normalized_code, postal_code, "product_not_found")
    if len(postal_code) != 5 or not postal_code.isdigit():
        return _unavailable(normalized_code, postal_code, "invalid_destination_postal_code")
    code, product = found
    quantity = product["available_quantity"]
    return {
        "product_code": code,
        "destination_postal_code": postal_code,
        "in_stock": quantity > 0,
        "available_quantity": quantity,
        "fulfillment_options": fulfillment_options(synthetic_world, product) if quantity > 0 else [],
        "error": None,
    }


def fulfillment_options(world: World, product: dict) -> list[dict]:
    """The delivery services the product ships by, each with today's delivery window and its price."""
    current = today(world)
    return [
        {
            "service": option["service"],
            "delivery_start_date": (current + timedelta(days=option["lead_days_min"])).isoformat(),
            "delivery_end_date": (current + timedelta(days=option["lead_days_max"])).isoformat(),
            "price_usd": world["policies"]["shipping_usd"][option["service"]],
        }
        for option in product["fulfillment_options"]
    ]


def _unavailable(product_code: str, postal_code: str, error: str):
    return {
        "product_code": product_code or None,
        "destination_postal_code": postal_code or None,
        "in_stock": False,
        "available_quantity": 0,
        "fulfillment_options": [],
        "error": error,
    }
