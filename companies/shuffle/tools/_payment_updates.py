"""Shared response contract for the task-scoped secure payment form."""

from copy import deepcopy

METHOD_SCHEMA = {
    "type": ["object", "null"], "additionalProperties": False,
    "properties": {"brand": {"type": "string"}, "last4": {"type": "string"}},
    "required": ["brand", "last4"],
}
SESSION_PROPERTIES = {
    "session_id": {"type": "string"},
    "purpose": {"type": "string", "enum": ["SAVE_ONLY", "PAY_AND_RESTART"]},
    "status": {"type": "string", "enum": ["WAITING", "CAPTURED", "APPLIED", "CANCELLED"]},
    "invoice_id": {"type": ["string", "null"]},
    "amount_to_collect": {"type": "number"},
    "currency": {"type": "string"},
    "method": METHOD_SCHEMA,
    "transaction_id": {"type": ["string", "null"]},
    "secure_url": {"type": "string"},
}
OUTPUT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "status": {"type": "string", "enum": ["SENT", "WAITING", "CAPTURED", "APPLIED", "CANCELLED", "REJECTED", "UNKNOWN"]},
        "session": {"type": ["object", "null"], "additionalProperties": False,
                    "properties": SESSION_PROPERTIES, "required": list(SESSION_PROPERTIES)},
        "error": {"type": ["string", "null"]},
    },
    "required": ["status", "session", "error"],
}


def result(status, session=None, error=None):
    return {"status": status, "session": deepcopy(session), "error": error}


def account(world):
    if world["account"]["authenticated"] and world["subscription"]["billing_provider"] == "SHUFFLE":
        return world["payment_updates"]
    return None
