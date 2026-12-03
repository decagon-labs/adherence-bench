"""List the account's credits, such as redeemed gift cards, with their remaining amounts.

Credits pay subscription renewals before the card on file."""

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
        "complete": {"type": "boolean"},
        "credits": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "applies_to": {"type": "string"},
                    "credit_id": {"type": "string"},
                    "currency": {"type": "string"},
                    "description": {"type": "string"},
                    "original_amount": {"type": "number"},
                    "redeemed_at": {"type": "string"},
                    "remaining_amount": {"type": "number"},
                    "source": {"type": "string"},
                    "status": {"type": "string"},
                },
                "required": [
                    "credit_id",
                    "source",
                    "description",
                    "original_amount",
                    "remaining_amount",
                    "currency",
                    "redeemed_at",
                    "applies_to",
                    "status",
                ],
                "type": "object",
            },
            "type": ["array", "null"],
        },
        "error": {"type": ["string", "null"]},
    },
    "required": ["credits", "complete", "error"],
    "type": "object",
}


def get_account_credits(*, synthetic_world: World, caller: Caller) -> dict[str, Any]:
    synthetic_world = account_world(synthetic_world, caller)
    if not synthetic_world["account"]["authenticated"]:
        return {"credits": None, "complete": False, "error": "unauthenticated"}

    credits = synthetic_world["account_credits"]
    rows = [
        {"credit_id": credit_id, **credit}
        for credit_id, credit in credits.items()
    ]
    rows.sort(key=lambda row: row["redeemed_at"], reverse=True)
    return {"credits": rows, "complete": True, "error": None}
