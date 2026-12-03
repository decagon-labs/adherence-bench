"""Retrieve available pay and tax document types and the caller's access state.

Call for current or former workers asking for a pay statement or tax form. It returns document
availability and supported access route without exposing document contents."""

from .caller import Caller
from .lib import World, as_of, lookup, not_found, reference

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {},
    "required": [],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "allOf": [
        {
            "else": {
                "properties": {
                    "error": {
                        "type": "null",
                    },
                },
                "required": [
                    "status",
                    "employment_status",
                    "available_document_types",
                    "access_state",
                    "supported_route",
                    "as_of",
                    "error",
                    "document_candidates",
                ],
            },
            "if": {
                "properties": {
                    "status": {
                        "const": "error",
                    },
                },
                "required": [
                    "status",
                ],
            },
            "then": {
                "properties": {
                    "error": {
                        "type": "string",
                    },
                },
            },
        },
    ],
    "properties": {
        "access_state": {
            "type": "string",
        },
        "as_of": {
            "type": "string",
        },
        "available_document_types": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "document_candidates": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "employment_status": {
            "type": "string",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "status": {
            "enum": [
                "found",
                "error",
            ],
            "type": "string",
        },
        "supported_route": {
            "type": "string",
        },
    },
    "required": [
        "status",
        "as_of",
        "error",
    ],
    "type": "object",
}


def get_pay_and_tax_documents(*, synthetic_world: World, caller: Caller):
    worker_id = reference(caller.employee_id, "EMP")
    docs = lookup(synthetic_world, "pay_documents", worker_id)
    worker = lookup(synthetic_world, "workers", worker_id)
    if docs is None or worker is None:
        return not_found(synthetic_world, "employee")
    status = docs["employment_status"]
    return {
        "status": "found",
        "employment_status": status,
        "available_document_types": list(docs["available_document_types"]),
        "access_state": docs["access_state"],
        "supported_route": "employee portal" if status == "active" else "former employee portal",
        "as_of": as_of(synthetic_world),
        "document_candidates": list(docs["document_candidates"]),
        "error": None,
    }
