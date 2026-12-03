"""Read recent invoices and receipts for the authenticated account.

Call this for invoice or receipt requests; incomplete results cannot prove a record is absent."""

from typing import Any

from .caller import Caller
from .lib import World, account_world
INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {},
    "required": [],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "complete": {
            "type": "boolean",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "invoices": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "description": {"type": "string"},
                    "credit_applied": {"type": "number"},
                    "amount": {
                        "type": "number",
                    },
                    "currency": {
                        "type": "string",
                    },
                    "date": {
                        "type": "string",
                    },
                    "invoice_id": {
                        "type": "string",
                    },
                    "status": {
                        "type": "string",
                    },
                },
                "required": [
                    "invoice_id",
                    "date",
                    "amount",
                    "currency",
                    "status",
                ],
                "type": "object",
            },
            "type": "array",
        },
    },
    "required": [
        "invoices",
        "complete",
        "error",
    ],
    "type": "object",
}


def get_invoices(*, synthetic_world: World, caller: Caller) -> dict[str, Any]:
    synthetic_world = account_world(synthetic_world, caller)
    rows = sorted(
        ({"invoice_id": key, **item} for key, item in synthetic_world["invoices"].items()),
        key=lambda row: row["date"],
        reverse=True,
    )
    return {"invoices": rows, "complete": True, "error": None}
