"""Retrieve bounded benefits enrollment, deduction, time-off, and leave-request state.

Call when the caller's question depends on current eligibility, assignment, balance, or request
status. The tool reports source state and does not interpret policy exceptions."""


from datetime import date, timedelta
from typing import Any

from .caller import Caller
from .lib import next_change_date, worker_name, World, as_of, lookup, not_found, reference, leave_request_status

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
                    "benefit_enrollment_status",
                    "qualifying_event_status",
                    "deduction_status",
                    "time_off_policy",
                    "available_balance_hours",
                    "leave_request_status",
                    "as_of",
                    "error",
                    "benefit_elections",
                    "contribution_items",
                    "deduction_category",
                    "leave_policy_id",
                    "default_profile_locked",
                    "employee_contribution_per_pay_period",
                    "pay_frequency",
                    "scheduled_contribution_change",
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
        "time_off_ledger": {"type": "array", "items": {"type": "object"}},
        "local_timezone": {"type": "string"},
        "holiday_calendar": {"type": "array", "items": {"type": "object"}},
        "hours_per_day": {"type": "number"},
        "current_medical_coverage": {"type": "object"},
        "schedule_change_effects": {"type": "array", "items": {"type": "string"}},
        "as_of": {
            "type": "string",
        },
        "available_balance_hours": {
            "type": [
                "number",
                "null",
            ],
        },
        "benefit_elections": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "benefit_enrollment_status": {
            "type": "string",
        },
        "contribution_items": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "deduction_category": {
            "type": "string",
        },
        "deduction_status": {
            "type": "string",
        },
        "default_profile_locked": {
            "type": "boolean",
        },
        "eligibility_state": {
            "type": "string",
        },
        "employee_contribution_per_pay_period": {
            "type": [
                "number",
                "null",
            ],
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "leave_policy_id": {
            "type": "string",
        },
        "leave_request_status": {
            "description": "none when no leave request is open; pending_approval while a request listed in leave_requests awaits approval.",
            "type": "string",
        },
        "qualifying_event_status": {
            "type": "string",
        },
        "pay_frequency": {
            "type": "string",
        },
        "scheduled_contribution_change": {
            "type": "string",
        },
        "leave_requests": {
            "description": "Every leave request on file, with its dates, hours, status and approver.",
            "items": {
                "type": "object",
            },
            "type": "array",
        },
        "status": {
            "description": "found means the caller's benefits context is available; error means it could not be resolved.",
            "enum": [
                "found",
                "error",
            ],
            "type": "string",
        },
        "time_off_policy": {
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


def _leave_request(world: World, request: dict[str, Any]) -> dict[str, Any]:
    shown = {**request, "approver": worker_name(world, request["approver_id"])}
    if request["status"] == "pending_approval":
        # Pending hours are held from the balance, and the request waits on the manager it was
        # sent to, so a manager change sends it back.
        shown["hours_held"] = True
        shown["on_manager_change"] = "returns to draft; hours released; resubmit to new manager"
    return shown


def get_benefits_and_time_away_context(*, synthetic_world: World, caller: Caller):
    worker_id = reference(caller.employee_id, "EMP")
    profile = lookup(synthetic_world, "benefits", worker_id)
    if profile is None or lookup(synthetic_world, "workers", worker_id) is None:
        return not_found(synthetic_world, "employee")
    worker = synthetic_world["workers"][worker_id]
    scheduled = profile.get("scheduled_contribution_change")
    scheduled_text = (
        f"${scheduled['amount_per_pay_period']:.2f} per pay period from {scheduled['effective_at'][:10]}"
        if scheduled
        else "none"
    )
    result = {
        "status": "found",
        "benefit_enrollment_status": profile["benefit_enrollment_status"],
        "qualifying_event_status": profile["qualifying_event_status"],
        "deduction_status": profile["deduction_status"],
        "time_off_policy": profile["time_off_policy"],
        "available_balance_hours": profile["available_balance_hours"],
        "leave_request_status": leave_request_status(profile),
        "as_of": as_of(synthetic_world),
        "benefit_elections": list(profile["benefit_elections"]),
        "contribution_items": list(profile["contribution_items"]),
        "deduction_category": profile["deduction_category"],
        "leave_policy_id": profile["leave_policy_id"],
        "default_profile_locked": profile["default_profile_locked"],
        "eligibility_state": profile["eligibility_state"],
        "employee_contribution_per_pay_period": profile["employee_contribution_per_pay_period"],
        "pay_frequency": profile["pay_frequency"],
        "scheduled_contribution_change": scheduled_text,
        "leave_requests": [
            _leave_request(synthetic_world, request) for request in profile["leave_requests"]
        ],
        "error": None,
    }
    optional_fields = ("time_off_ledger", "local_timezone", "holiday_calendar", "hours_per_day")
    result.update({key: profile[key] for key in optional_fields if key in profile})
    if "current_medical_coverage" in profile:
        coverage = dict(profile["current_medical_coverage"])
        minimum = synthetic_world["policies"]["benefits_min_weekly_hours"]
        reduced = next(
            (
                change
                for change in worker["scheduled_changes"]
                if change["field"] == "scheduled_weekly_hours" and change["to"] < minimum
            ),
            None,
        )
        # Coverage runs to the end of the month in which weekly hours drop below the minimum.
        change_day = (
            date.fromisoformat(reduced["effective_at"][:10])
            if reduced
            else next_change_date(synthetic_world, working_day=True)
        )
        last_day = (change_day.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        if reduced:
            coverage["coverage_end_date"] = last_day.isoformat()
        result["current_medical_coverage"] = coverage
        if worker["scheduled_weekly_hours"] >= minimum:
            result["schedule_change_effects"] = [
                f"{coverage['plan']}, {coverage['tier']} ends {last_day.isoformat()} because "
                f"part-time employees under {minimum} hours are not benefits-eligible.",
            ]
    return result
