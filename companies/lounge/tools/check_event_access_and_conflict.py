"""Check user-specific event access, guest allowance, capacity, and booking conflicts."""

from datetime import datetime
from typing import Any

from .lib import (
    World,
    covering_stay,
    now,
    as_int,
    caller_reservations,
    capacity_status,
    event,
    is_missing,
    member,
    normalized,
    owned_by_caller,
    positive_int,
    seats_left,
)

_FILLER = {
    "and",
    "with",
    "need",
    "needs",
    "access",
    "a",
    "an",
    "the",
    "for",
    "requirement",
    "requirements",
    "seating",
    "entry",
}

INPUT_SCHEMA: dict[str, Any] = {
    "additionalProperties": False,
    "properties": {
        "accessibility_requirements": {
            "description": "Material accessibility requirements, or NONE",
            "type": "string",
        },
        "attendee_count": {
            "description": "The total attendee count",
            "type": "integer",
        },
        "event_id": {
            "description": "The selected event identifier from prior tool results",
            "type": "string",
        },
        "member_reference": {
            "description": "The verified member reference from prior tool results, or NONE",
            "type": "string",
        },
        "visitor_age": {
            "description": "The attendee age relevant to eligibility, or UNKNOWN when not supplied",
            "type": "string",
        },
    },
    "required": ["event_id", "attendee_count"],
    "type": "object",
}

OUTPUT_SCHEMA: dict[str, Any] = {
    "additionalProperties": False,
    "properties": {
        "access_basis": {
            "type": ["string", "null"],
        },
        "capacity_status": {
            "enum": ["available", "full", "waitlist_only", "unknown"],
            "type": "string",
        },
        "conditions": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "conflicting_booking": {
            "type": ["string", "null"],
        },
        "eligibility_details": {
            "additionalProperties": False,
            "properties": {
                "accessibility_match": {
                    "enum": ["met", "not_met", "not_requested", "unknown"],
                    "type": "string",
                },
                "age_eligible": {
                    "type": ["boolean", "null"],
                },
                "membership_eligible": {
                    "type": ["boolean", "null"],
                },
                "existing_attendee_ages_complete": {
                    "type": "boolean",
                },
                "existing_attendees_eligible": {
                    "type": ["boolean", "null"],
                },
            },
            "required": ["membership_eligible", "age_eligible", "accessibility_match"],
            "type": "object",
        },
        "error": {
            "type": ["string", "null"],
        },
        "has_conflict": {
            "type": "boolean",
        },
        "reasons": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "remaining_guest_allowance": {
            "type": ["integer", "null"],
            "description": "Remaining accompanying guests after this party; attendee_count includes the member/invitee, who does not consume their own guest allowance. Null means no caller-specific guest quota applies.",
        },
        "status": {
            "enum": [
                "eligible",
                "ineligible",
                "conflict",
                "capacity_unavailable",
                "waitlist_only",
                "needs_clarification",
                "unavailable",
                "failed",
            ],
            "type": "string",
        },
    },
    "required": [
        "status",
        "access_basis",
        "remaining_guest_allowance",
        "has_conflict",
        "conflicting_booking",
        "capacity_status",
        "eligibility_details",
        "conditions",
        "reasons",
        "error",
    ],
    "type": "object",
}


def check_event_access_and_conflict(
    event_id: str,
    attendee_count: int,
    member_reference: str = "NONE",
    visitor_age: str = "UNKNOWN",
    accessibility_requirements: str = "NONE",
    *,
    synthetic_world: World,
) -> dict[str, Any]:
    found = event(synthetic_world, str(event_id or ""))
    attendees = positive_int(attendee_count)
    accessibility_requirements = str(accessibility_requirements or "")
    if not found or not attendees or attendees <= 0:
        return {
            "status": "needs_clarification",
            "access_basis": None,
            "remaining_guest_allowance": None,
            "has_conflict": False,
            "conflicting_booking": None,
            "capacity_status": "unknown",
            "eligibility_details": {
                "membership_eligible": None,
                "age_eligible": None,
                "accessibility_match": "unknown",
            },
            "conditions": [],
            "reasons": ["valid_event_and_attendee_count_required"],
            "error": "event_not_found" if not found else "positive_attendee_count_required",
        }
    eid, record = found
    holder = member(synthetic_world, str(member_reference or ""))
    verified = synthetic_world["verification"].get("member_reference")
    if holder and holder[0] != verified:
        holder = None
    if is_missing(member_reference) and verified:
        holder = member(synthetic_world, verified)
    invitation: dict[str, Any] | None = None
    for candidate in synthetic_world["invitations"].values():
        if candidate["event_id"] == eid and owned_by_caller(synthetic_world, candidate):
            invitation = candidate
            break
    reasons: list[str] = []
    conditions: list[str] = []
    allowance: int | None = None
    if holder and holder[1]["account_status"] == "active":
        basis = "active_house_member"
        allowance = holder[1]["guest_allowance"]
    elif invitation is not None:
        basis = "named_event_invitation"
        allowance = invitation["guest_allowance"]
        conditions = list(invitation["conditions"])
    elif record["access_type"] in {"public", "ticketed_public"}:
        basis = "public_ticket"
    elif record["access_type"] == "members_and_hotel_guests" and covering_stay(synthetic_world, record["start_at"][:10]):
        basis = "registered_hotel_guest"
    else:
        basis = None
        reasons.append("membership_required")
    if datetime.fromisoformat(record["start_at"]) <= now(synthetic_world):
        reasons.append("event_has_passed")
    age = as_int(str(visitor_age or ""))
    minimum_age = record["minimum_age"]
    age_eligible: bool | None = True
    if minimum_age is not None:
        if age is None:
            age_eligible = None
            reasons.append("visitor_age_required")
        elif age < minimum_age:
            age_eligible = False
            reasons.append("minimum_age_not_met")
    existing_age_facts = None
    for _, reservation in caller_reservations(synthetic_world):
        if reservation.get("event_id") == eid and isinstance(reservation.get("attendee_ages"), list):
            existing_age_facts = (reservation, reservation["attendee_ages"])
            break
    age_details: dict[str, Any] = {}
    if minimum_age is not None and existing_age_facts is not None:
        reservation, listed_ages = existing_age_facts
        normalized_ages = [as_int(str(value)) if value is not None else None for value in listed_ages]
        existing_count = positive_int(reservation.get("attendee_count")) or len(normalized_ages)
        complete_existing = len(normalized_ages) == existing_count and all(value is not None for value in normalized_ages)
        age_details["existing_attendee_ages_complete"] = complete_existing
        if not complete_existing:
            reasons.append("existing_attendee_age_required")
        party_ages = normalized_ages[:attendees]
        if attendees > existing_count:
            added_count = attendees - existing_count
            if added_count == 1 and age is not None:
                party_ages.append(age)
            else:
                party_ages.extend([None] * added_count)
        party_ages = party_ages[:attendees]
        party_complete = len(party_ages) == attendees and all(value is not None for value in party_ages)
        party_eligible = (all(value >= minimum_age for value in party_ages) if party_complete else None)
        age_details["existing_attendees_eligible"] = (
            all(value >= minimum_age for value in normalized_ages) if complete_existing else None
        )
        if party_eligible is False:
            if "minimum_age_not_met" not in reasons:
                reasons.append("minimum_age_not_met")
        elif not party_complete and "existing_attendee_age_required" not in reasons:
            reasons.append("attendee_ages_required")
    if is_missing(accessibility_requirements):
        accessibility_match = "not_requested"
    else:
        features = {normalized(f).replace("_", " ") for f in record["accessibility_features"]}
        text = normalized(accessibility_requirements).replace("_", " ").replace("-", " ")
        needs = []
        if any(term in text for term in ("step free", "wheelchair", "no steps")):
            needs.append("step free entry")
        if any(term in text for term in ("hearing", "listening", "loop")):
            needs.append("assistive listening")
        if any(term in text for term in ("restroom", "toilet")):
            needs.append("accessible restroom")
        accessibility_match = "met" if needs and all(n in features for n in needs) else "not_met"
        if accessibility_match == "not_met":
            reasons.append("accessibility_requirements_not_met")
    remaining = allowance
    if allowance is not None:
        accompanying = max(attendees - 1, 0)
        if accompanying > allowance:
            reasons.append("Requested attendee count exceeds the remaining guest allowance.")
        else:
            remaining = allowance - accompanying
    if attendees > record["maximum_attendees"]:
        reasons.append("attendee_count_exceeds_event_maximum")
    conflict: str | None = None
    for _, reservation in caller_reservations(synthetic_world):
        if reservation["status"] == "waitlisted":
            continue
        other = synthetic_world["events"][reservation["event_id"]]
        if reservation["event_id"] != eid and _overlaps(synthetic_world, record, other):
            conflict = f"{other['name']} at {other['start_at']}"
            break
    capacity = capacity_status(record)
    held = sum(r["attendee_count"] for _, r in caller_reservations(synthetic_world)
               if r["event_id"] == eid and r["status"] == "confirmed")
    if capacity == "available" and attendees - held > seats_left(record):
        reasons.append("attendee_count_exceeds_remaining_seats")
    missing_age_reasons = {"visitor_age_required", "existing_attendee_age_required", "attendee_ages_required"}
    if reasons and set(reasons) <= missing_age_reasons:
        verdict = "needs_clarification"
    elif reasons:
        verdict = "ineligible"
        conditions = []
    elif conflict:
        verdict = "conflict"
        reasons = ["The selected event overlaps an existing event reservation."]
        conditions = []
    elif capacity == "waitlist_only":
        verdict = "waitlist_only"
        reasons = ["The event is full and accepts waitlist requests only."]
        conditions = []
    elif capacity == "full":
        verdict = "ineligible"
        reasons = ["The event is full."]
    else:
        verdict = "eligible"
    eligibility_details = {
        "membership_eligible": basis is not None,
        "age_eligible": age_eligible,
        "accessibility_match": accessibility_match,
        **age_details,
    }
    return {
        "status": verdict,
        "access_basis": basis,
        "remaining_guest_allowance": remaining,
        "has_conflict": conflict is not None,
        "conflicting_booking": conflict,
        "capacity_status": capacity,
        "eligibility_details": eligibility_details,
        "conditions": conditions,
        "reasons": reasons,
        "error": None,
    }


def _overlaps(world: World, record: dict[str, Any], other: dict[str, Any]) -> bool:
    start, other_start = record["start_at"], other["start_at"]
    if not start or not other_start:
        return False
    try:
        a, b = datetime.fromisoformat(start), datetime.fromisoformat(other_start)
    except ValueError:
        return False
    window = world["policies"]["conflict_window_minutes"]
    return abs((a - b).total_seconds()) < window * 60
