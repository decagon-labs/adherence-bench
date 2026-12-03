"""Retrieve bounded pay-run, earnings, deduction, and correction state for one employee.

Call when the caller asks about missing or incorrect pay. It distinguishes scheduled, open,
completed, and correction states without calculating tax or deciding policy."""


from .caller import Caller
from .lib import World, as_of, location_of, lookup, not_found, reference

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
                    "pay_period",
                    "run_status",
                    "payment_status",
                    "issue_category",
                    "correction_status",
                    "as_of",
                    "error",
                    "pay_run_id",
                    "pay_date",
                    "earning_items",
                    "deduction_items",
                    "deduction_category",
                    "document_availability",
                    "regular_hours",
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
        "allowances": {"type": "array", "items": {"type": "object"}},
        "unpaid_leave_deduction": {"type": "string"},
        "location_pay_rules": {
            "description": "What in this pay depends on the current work location.",
            "type": "array",
            "items": {"type": "string"},
        },
        "as_of": {
            "type": "string",
        },
        "correction_status": {
            "type": "string",
        },
        "correction_request": {
            "description": "Present once a correction has been requested for this pay run.",
            "properties": {"summary": {"type": "string"}, "requested_at": {"type": "string"}},
            "type": "object",
        },
        "deduction_category": {
            "type": "string",
        },
        "deduction_items": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "document_availability": {
            "type": "string",
        },
        "earning_items": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "issue_category": {
            "type": "string",
        },
        "pay_date": {
            "type": "string",
        },
        "pay_period": {
            "type": "string",
        },
        "pay_run_id": {
            "type": "string",
        },
        "payment_status": {
            "type": "string",
        },
        "run_status": {
            "type": "string",
        },
        "regular_hours": {
            "description": "The employee's scheduled regular hours per pay period, or null when unspecified.",
            "type": [
                "number",
                "null",
            ],
        },
        "status": {
            "description": "found means the caller's payroll case is available; error means no matching case was found.",
            "enum": [
                "found",
                "error",
            ],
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


def get_payroll_case_context(*, synthetic_world: World, caller: Caller):
    worker_id = reference(caller.employee_id, "EMP")
    case = lookup(synthetic_world, "payroll_cases", worker_id)
    if case is None or lookup(synthetic_world, "workers", worker_id) is None:
        return not_found(synthetic_world, "employee")
    result = {
        "status": "found",
        "pay_period": case["pay_period"],
        "run_status": case["run_status"],
        "payment_status": case["payment_status"],
        "issue_category": case["issue_category"],
        "correction_status": case["correction_status"],
        "as_of": as_of(synthetic_world),
        "pay_run_id": case["pay_run_id"],
        "pay_date": case["pay_date"],
        "earning_items": list(case["earning_items"]),
        "deduction_items": list(case["deduction_items"]),
        "deduction_category": case["deduction_category"],
        "document_availability": case["document_availability"],
        "regular_hours": case["regular_hours"],
        "error": None,
    }
    optional_fields = ("allowances", "unpaid_leave_deduction", "correction_request")
    result.update({key: case[key] for key in optional_fields if key in case})
    worker = synthetic_world["workers"][worker_id]
    place = location_of(synthetic_world, worker)
    rules = [
        f"State withholding: {place['state']}; it follows the work location, and a location "
        "change applies from the first pay date after it takes effect.",
        f"Location pay zone: {place['pay_zone']}.",
    ]
    differential = case.get("location_differential")
    if differential:
        rules.append(
            f"{differential['name']}: {differential['currency']} {differential['amount']:.2f} per "
            f"pay period; paid only while the work location is in pay zone "
            f"{differential['pay_zone']}; included in the currently {result['payment_status']} "
            f"{result['pay_date']} pay."
        )
    result["location_pay_rules"] = rules
    return result
