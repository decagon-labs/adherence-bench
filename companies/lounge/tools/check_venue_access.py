"""Resolve access for the exact venue, amenity, date, role, age, and guest count."""

from typing import Any

from .lib import (
    today,
    World,
    as_date,
    as_int,
    guest_reservations,
    is_missing,
    member,
    mentions,
    normalized,
    restaurant,
    same_place,
    stay,
)

_BASIS_LABELS = {
    "member": "active_house_member",
    "hotel_guest": "registered_hotel_guest",
    "event_invitee": "named_event_invitation",
    "accompanying_guest": "accompanying_guest",
    "visitor": "prospective_visitor",
}

INPUT_SCHEMA: dict[str, Any] = {
    "additionalProperties": False,
    "properties": {
        "amenity": {
            "description": "The kind of space the person wants to use: pool, restaurant, bar, lounge, courtyard or workspace; NONE for general entry to the venue",
            "enum": ["pool", "restaurant", "bar", "lounge", "courtyard", "workspace", "NONE"],
            "type": "string",
        },
        "guest_count": {
            "description": "The number of accompanying guests the person brings, not counting the person themselves; 0 when they come alone",
            "type": "integer",
        },
        "venue": {
            "description": "The specific venue the guest wants to access",
            "type": "string",
        },
        "visit_date": {
            "description": "The requested access date or date and time",
            "type": "string",
        },
        "visitor_age": {
            "description": "The age relevant to eligibility, or UNKNOWN when age is not material or not supplied",
            "type": "string",
        },
        "visitor_role": {
            "description": "Whether the person is a member, hotel guest, accompanying guest, event invitee, or prospective visitor",
            "type": "string",
        },
        "role": {
            "type": "string",
            "enum": ["member", "hotel_guest", "event_invitee", "accompanying_guest", "visitor"],
            "description": "member: verified active member; hotel_guest: verified stay covering date; event_invitee: caller-owned dated invitation; accompanying_guest: guest of an eligible host (conditional); visitor: prospective/non-member without established access. Prefer this to visitor_role text.",
        },
        "query_type": {
            "type": "string",
            "enum": ["admission", "accessibility"],
            "description": "admission (default): check role-specific entry; accessibility: public physical-accessibility facts only, never an admission decision. Unknown facts return unavailable.",
        },
    },
    "required": ["venue"],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "access_basis": {
            "type": [
                "string",
                "null",
            ],
        },
        "alternatives": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "conditions": {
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
        "guest_limit": {
            "type": [
                "integer",
                "null",
            ],
        },
        "hours": {
            "type": [
                "string",
                "null",
            ],
        },
        "reason": {
            "type": [
                "string",
                "null",
            ],
        },
        "requested_guest_count": {
            "type": "integer",
        },
        "status": {
            "enum": [
                "allowed",
                "allowed_with_conditions",
                "denied",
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
        "conditions",
        "guest_limit",
        "requested_guest_count",
        "hours",
        "reason",
        "alternatives",
        "error",
    ],
    "type": "object",
}


def check_venue_access(
    venue: str,
    amenity: str = "NONE",
    visit_date: str = "UNKNOWN",
    visitor_role: str = "NONE",
    visitor_age: str = "UNKNOWN",
    guest_count: int = 0,
    *,
    synthetic_world: World,
    role: str | None = None,
    query_type: str = "admission",
) -> dict[str, object]:
    venue, amenity, visit_date = str(venue or ""), str(amenity or ""), str(visit_date or "")
    guests = as_int(guest_count) or 0
    if isinstance(guest_count, bool) or str(guest_count) != str(guests) or guests < 0:
        return _result("failed", requested_guest_count=0, error="invalid_guest_count")
    found = _venue(synthetic_world, venue)
    if not found:
        return _result(
            "needs_clarification",
            reason="No venue matched that name.",
            requested_guest_count=guests,
            error="venue_not_found",
        )
    _, record = found
    if query_type not in {"admission", "accessibility"}:
        return _result("failed", requested_guest_count=guests, error="unsupported_query_type")
    if query_type == "accessibility":
        located = restaurant(synthetic_world, venue)
        facts = (located[1] if located else record).get("accessibility_notes")
        return _result("allowed" if facts else "unavailable", requested_guest_count=guests,
                       conditions=[facts] if facts else [], reason="public_information_only_not_admission",
                       error=None if facts else "accessibility_information_unavailable")
    if guests < 0:
        return _result("failed", requested_guest_count=guests, error="invalid_guest_count")
    rule = _amenity_rule(record, amenity, dining=restaurant(synthetic_world, venue) is not None)
    if rule is None:
        return _result(
            "needs_clarification",
            reason="That amenity is not offered at this venue.",
            requested_guest_count=guests,
            error="amenity_not_found",
        )
    day = as_date(visit_date, today(synthetic_world).year)
    if is_missing(visit_date) or day is None:
        return _result(
            "needs_clarification",
            reason="The visit date is ambiguous",
            requested_guest_count=guests,
        )
    role = role or _role_key(str(visitor_role or ""))
    if role not in _BASIS_LABELS:
        return _result("failed", requested_guest_count=guests, error="unsupported_visitor_role")
    session = synthetic_world["verification"]
    public = not rule.get("roles")
    if role == "member" and not public:
        holder = member(synthetic_world, session.get("member_reference", ""))
        if not holder:
            return _result("needs_clarification", requested_guest_count=guests, error="verified_member_required")
        if holder[1]["account_status"] != "active":
            return _result("denied", requested_guest_count=guests, reason="membership_not_active", error="membership_not_active")
    if role == "hotel_guest" and not public and not any(
        r["stay_id"] == found[0] and r["check_in_date"] <= day.isoformat() < r["check_out_date"]
        for _, r in guest_reservations(synthetic_world, session.get("guest_reference", ""))
    ):
        return _result("denied", requested_guest_count=guests, reason="no_verified_stay_on_visit_date", error="no_verified_stay_on_visit_date")
    if role == "event_invitee" and not public:
        from .lib import owned_by_caller
        if not any(owned_by_caller(synthetic_world, invitation)
                   and synthetic_world["events"][invitation["event_id"]]["venue"] == record["name"]
                   and synthetic_world["events"][invitation["event_id"]]["start_at"][:10] == day.isoformat()
                   for invitation in synthetic_world["invitations"].values()):
            return _result("denied", requested_guest_count=guests, error="named_invitation_required")
    basis = _BASIS_LABELS[role]
    hours = rule.get("hours")
    limit = rule["guest_limits"].get(role, rule["guest_limits"]["*"])
    denial: str | None = None
    allowed_roles = rule["roles"]
    if allowed_roles and role not in allowed_roles:
        denial = rule.get("denied_reason") or "visitor_role_not_admitted"
    age = as_int(str(visitor_age or ""))
    minimum_age = rule.get("minimum_age")
    if minimum_age is not None and age is None:
        return _result("needs_clarification", requested_guest_count=guests, error="visitor_age_required")
    if denial is None and minimum_age is not None and age is not None and age < minimum_age:
        denial = rule.get("denied_reason") or "minimum_age_not_met"
    if denial is None and guests > limit:
        denial = rule.get("denied_reason") or "guest_limit_exceeded"
    conditions = list(rule["conditions"])
    if role == "accompanying_guest":
        conditions.append("The host must hold valid access for this venue, amenity and date; host eligibility is not verified by this check.")
    alternatives = list(rule["alternatives"])
    if denial:
        return _result(
            "denied",
            access_basis=basis,
            guest_limit=limit,
            hours=hours,
            reason=denial,
            alternatives=alternatives,
            requested_guest_count=guests,
        )
    return _result(
        "allowed_with_conditions" if conditions else "allowed",
        access_basis=basis,
        conditions=conditions,
        guest_limit=limit,
        hours=hours,
        alternatives=alternatives,
        requested_guest_count=guests,
    )


def _result(
    status: str,
    *,
    access_basis: str | None = None,
    conditions: list[str] | tuple[str, ...] = (),
    guest_limit: int | None = None,
    hours: Any = None,
    reason: str | None = None,
    alternatives: list[str] | tuple[str, ...] = (),
    requested_guest_count: int,
    error: str | None = None,
) -> dict[str, object]:
    return {
        "status": status,
        "access_basis": access_basis,
        "conditions": list(conditions),
        "guest_limit": guest_limit,
        "hours": hours,
        "reason": reason,
        "alternatives": list(alternatives),
        "requested_guest_count": requested_guest_count,
        "error": error,
    }


def _venue(world: World, venue: str) -> tuple[str, dict[str, Any]] | None:
    """A venue is a stay, a restaurant on a stay's grounds, or the one property that publishes access rules."""
    if found := stay(world, venue):
        return found
    stays = world["stays"]
    if located := restaurant(world, venue):
        location = located[1]["location"]
        if found := stay(world, location):
            return found
        for stay_id, record in stays.items():
            if same_place(location, record["area"]) or same_place(location, record["destination"]):
                return stay_id, record
    return None


def _amenity_rule(record: dict[str, Any], amenity: str, dining: bool) -> dict[str, Any] | None:
    rules = record["access"]
    if is_missing(amenity):
        return rules.get("restaurant", rules.get("*")) if dining else rules.get("*")
    return next((rule for key, rule in rules.items() if key != "*" and same_place(amenity, key)), None)


def _role_key(visitor_role: str) -> str:
    text = normalized(visitor_role)
    if mentions(text, "accompany"):
        return "accompanying_guest"
    if "accompanying" in text:
        return "accompanying_guest"
    if mentions(text, "non-member", "not a member", "prospective", "visitor"):
        return "visitor"
    if mentions(text, "member"):
        return "member"
    if "invit" in text:
        return "event_invitee"
    if mentions(text, "hotel", "guest", "registered", "staying"):
        return "hotel_guest"
    return text if text in _BASIS_LABELS else "unsupported"
