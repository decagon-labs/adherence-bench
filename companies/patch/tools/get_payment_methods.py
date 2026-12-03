"""List the patient's saved payment methods without exposing sensitive details.

Returns the current methods and their usability state."""

from .caller import Caller
from .lib import CALLER_UNIDENTIFIED, World, caller_patient, orders_charged_to, outage, owns

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {},
    "required": [],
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
        "payment_methods": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "is_default": {
                        "type": "boolean",
                    },
                    "linked_orders": {
                        "minimum": 0,
                        "type": "integer",
                    },
                    "label": {
                        "type": "string",
                    },
                    "payment_method_id": {
                        "type": "string",
                    },
                    "status": {
                        "enum": [
                            "active",
                            "expired",
                            "unavailable",
                        ],
                        "type": "string",
                    },
                    "type": {
                        "enum": [
                            "card",
                            "bank_account",
                            "health_spending_account",
                            "other",
                        ],
                        "type": "string",
                    },
                },
                "required": [
                    "payment_method_id",
                    "type",
                    "label",
                    "is_default",
                    "status",
                ],
                "type": "object",
            },
            "maxItems": 6,
            "type": "array",
        },
        "success": {
            "type": "boolean",
        },
    },
    "required": [
        "success",
        "payment_methods",
        "error",
    ],
    "type": "object",
}


def get_payment_methods(*, synthetic_world: World, caller: Caller | None = None) -> dict[str, object]:
    patient_id = caller_patient(synthetic_world, caller)
    if caller is not None and patient_id is None:
        return {"success": False, "payment_methods": [], "error": CALLER_UNIDENTIFIED}
    if failure := outage(synthetic_world, "payment_methods"):
        return {"success": False, "payment_methods": [], "error": failure["error"]}
    methods = [
        {
            "payment_method_id": method_id,
            "type": method["type"],
            "label": method["label"],
            "is_default": method["is_default"],
            "status": method["status"],
        }
        for method_id, method in (synthetic_world.get("payment_methods") or {}).items()
        if patient_id is None or owns(patient_id, method)
    ]
    for method in methods:
        method["linked_orders"] = len(orders_charged_to(synthetic_world, method["payment_method_id"]))
    return {"success": True, "payment_methods": methods, "error": None}
