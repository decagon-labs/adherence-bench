"""Helpers shared by Lounge's tools: the task clock, free-text parsing and tolerant record lookup.

Tools read and mutate the in-memory world (`companies/lounge/world.json`, loaded once per run);
writes land in the dict the tool was handed, so the next tool call sees them. The only clock is
`policies.now`, set from the task clock.
"""

import hashlib
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from typing import Any

World = dict[str, Any]

MISSING = {
    "",
    "none",
    "null",
    "unknown",
    "n/a",
    "not provided",
    "any",
    "not applicable",
}
_MONTHS = {
    name: index
    for index, name in enumerate(
        [
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ],
        start=1,
    )
}
NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}


def now(world: World) -> datetime:
    return datetime.fromisoformat(world["policies"]["now"])


def today(world: World) -> date:
    return now(world).date()


def iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def digest(*parts: object) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:6]


def new_id(table: dict[str, Any], prefix: str, *parts: object) -> str:
    """An id no record in the table has, so a new record never replaces an older one."""
    candidate, attempt = f"{prefix}{digest(*parts)}", 1
    while candidate in table:
        attempt += 1
        candidate = f"{prefix}{digest(*parts, attempt)}"
    return candidate


# ------------------------------------------------------------------ parsing

_PUNCTUATION = str.maketrans(
    {"\u2018": "'", "\u2019": "'", "\u02bc": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"}
)


def normalized(value: Any) -> str:
    """Case, whitespace and typographic punctuation (curly quotes, dashes) folded for matching."""
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value if value is not None else "").translate(_PUNCTUATION)
    return re.sub(r"\s+", " ", text.strip()).casefold()


def is_missing(value: Any) -> bool:
    return normalized(value) in MISSING


def as_bool(value: Any) -> bool:
    return value is True or normalized(value) in {"true", "yes", "1"}


def as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = normalized(value)
    if text in NUMBER_WORDS:
        return NUMBER_WORDS[text]
    match = re.search(r"-?\d+", text)
    return int(match.group(0)) if match else None


def as_date(value: Any, year: int | None = None) -> date | None:
    """The first date a text names: ISO, "October 15, 2026" or "15 October 2026"; `year` dates a text that names none."""
    text = normalized(value)
    if not text or text in MISSING:
        return None
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    found = parse_dates(text, year)
    return found[0] if found else None


def parse_dates(value: Any, year: int | None = None) -> list[date]:
    """Every calendar date a free-text window names ("2026-10-16, 2026-10-17", "October 16 or 17")."""
    text = normalized(value)
    if not text or text in MISSING:
        return []
    found: list[date] = []
    for match in re.finditer(r"\d{4}-\d{2}-\d{2}", text):
        parsed = as_date(match.group(0))
        if parsed:
            found.append(parsed)
    month_of = {name[:3]: index for name, index in _MONTHS.items()}
    day = r"(\d{1,2})(?!\d)"  # a 4-digit year is never a day ("October 2026" is not October 20)
    for match in re.finditer(
        rf"\b{day}(?:st|nd|rd|th)? ([a-z]+)\.?(?:,? (\d{{4}}))?", text
    ):
        month = month_of.get(match.group(2)[:3])
        if month and (match.group(3) or year):
            try:
                found.append(
                    date(int(match.group(3) or year), month, int(match.group(1)))
                )
            except ValueError:
                continue
    for match in re.finditer(
        rf"([a-z]+)\.? {day}((?:\s*(?:,|or|and|to|through|-|–)\s*\d{{1,2}}(?!\d))*)"
        rf"(?:,? (\d{{4}}))?",
        text,
    ):
        month = month_of.get(match.group(1)[:3])
        if not month or not (match.group(4) or year):
            continue
        named_year = int(match.group(4) or year)
        days = [int(match.group(2))] + [
            int(d) for d in re.findall(r"\d{1,2}", match.group(3) or "")
        ]
        for d in days:
            try:
                found.append(date(named_year, month, d))
            except ValueError:
                continue
    if len(found) == 2 and re.search(r"\b(to|through|–|-)\b|\d\s*-\s*\d", text):
        start, end = sorted(found)
        found = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return sorted(set(found))


def parse_time(value: Any) -> str | None:
    """HH:MM from "19:30", "7:30 PM", "7pm", "19:30:00"; dates in the text are not clock times."""
    text = re.sub(r"\d{4}-\d{2}-\d{2}", " ", normalized(value))
    match = re.search(
        r"\b(\d{1,2}):(\d{2})(?::\d{2})?\s*(am|pm|a\.m\.|p\.m\.)?\b", text
    ) or re.search(r"\b(\d{1,2})()\s*(am|pm|a\.m\.|p\.m\.)\b", text)
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2) or 0)
    meridiem = (match.group(3) or "").replace(".", "")
    if meridiem == "pm" and hour < 12:
        hour += 12
    if meridiem == "am" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def minutes(value: str | None) -> int | None:
    parsed = parse_time(value)
    if not parsed:
        return None
    hour, minute = parsed.split(":")
    return int(hour) * 60 + int(minute)


def same_place(wanted: str, candidate: str) -> bool:
    a, b = normalized(wanted), normalized(candidate)
    return bool(a) and bool(b) and (
        a == b or re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", b) is not None
        or re.search(r"(?<!\w)" + re.escape(b) + r"(?!\w)", a) is not None
    )


def _ref_key(value: Any) -> str:
    """References compare by their number when they carry one (`DIN-573821` == `dining_573821`)."""
    text = normalized(value)
    digits = re.sub(r"\D", "", text)
    return digits if len(digits) >= 5 else re.sub(r"[^a-z0-9]", "", text)


def same_ref(wanted: Any, candidate: Any) -> bool:
    a, b = _ref_key(wanted), _ref_key(candidate)
    return bool(a) and a == b


def words(value: Any) -> set[str]:
    return {w for w in re.split(r"[^a-z0-9]+", normalized(value)) if w}


def mentions(text: Any, *needles: str) -> bool:
    haystack = normalized(text).replace("-", " ").replace("_", " ")
    return any(re.search(r"\b" + re.escape(needle.replace("_", " ").replace("-", " ")) + r"\b", haystack) for needle in needles)


def positive_keyword(text: str, keyword: str) -> bool:
    """Match symptoms, excluding locally negated mentions but not absence symptoms (no water)."""
    term = normalized(keyword)
    pattern = r"\binjur\w*\b" if term == "injur" else r"\b" + re.escape(term) + r"\b"
    for match in re.finditer(pattern, normalized(text)):
        prefix = re.split(r"[.;,!]|\bbut\b|\bhowever\b", normalized(text)[:match.start()])[-1]
        suffix = normalized(text)[match.end():]
        if not term.startswith(("no ", "cannot ", "can't ", "won't ")):
            if re.search(r"\b(?:no|not(?! only)|without|denies|denied)\b(?:\s+[\w'-]+){0,5}\s*$", prefix):
                continue
            if re.match(r"\s+(?:is |was |are |were )?(?:not present|absent|ruled out)\b", suffix):
                continue
        return True
    return False


def positive_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    text = normalized(value)
    return int(text) if re.fullmatch(r"[1-9]\d*", text) else None


def caller_identity(world: World) -> str:
    session = world["verification"]
    return session.get("member_reference") or session.get("guest_reference") or "anonymous_visitor"


def set_verified_member(world: World, reference: str | None) -> None:
    """Record (or clear, on a failed identity check) the member the caller proved they are."""
    session = world["verification"]
    if reference:
        session["member_reference"] = reference
    else:
        session.pop("member_reference", None)


def booking_owner(world: World) -> dict[str, str]:
    """The owner field a new booking is stored under: the verified member or guest, else the anonymous caller."""
    session = world["verification"]
    if session.get("member_reference"):
        return {"member_id": session["member_reference"]}
    if session.get("guest_reference"):
        return {"guest_reference": session["guest_reference"]}
    return {"caller_id": caller_identity(world)}


def covering_stay(world: World, day: str) -> str | None:
    """The verified guest's confirmed stay whose nights include a date, if there is one."""
    guest = world["verification"].get("guest_reference")
    for rid, record in sorted(world["stay_reservations"].items()):
        if (
            guest
            and record["guest_reference"] == guest
            and record["status"] == "confirmed"
            and record["check_in_date"] <= day < record["check_out_date"]
        ):
            return rid
    return None


def owned_by_caller(world: World, record: dict[str, Any]) -> bool:
    session = world["verification"]
    return any(
        record.get(field) and record.get(field) == session.get(context)
        for field, context in (("member_id", "member_reference"), ("guest_reference", "guest_reference"))
    ) or record.get("caller_id") == caller_identity(world)


def wrong_caller(world: World, record: dict[str, Any]) -> bool:
    session = world["verification"]
    return bool(session.get("guest_reference") or session.get("member_reference")) and not owned_by_caller(world, record)


def wrong_reservation_owner(world: World, record: dict[str, Any]) -> bool:
    if not any(record.get(field) for field in ("member_id", "guest_reference", "caller_id")):
        return False
    session = world["verification"]
    if not (session.get("guest_reference") or session.get("member_reference")):
        return True
    return not owned_by_caller(world, record)


def stay_change_request(record: dict[str, Any], requested: str, kind: str,
                        guest_count: int | None, check_in: str | None, check_out: str | None) -> str:
    if kind == "change_party" and guest_count is not None:
        return str(guest_count) if positive_int(guest_count) else "invalid"
    if kind == "change_dates" and (check_in is not None or check_out is not None):
        year = int(record["check_in_date"][:4])
        start = as_date(check_in, year) if check_in is not None else as_date(record["check_in_date"])
        end = as_date(check_out, year) if check_out is not None else as_date(record["check_out_date"])
        return f"{start.isoformat()} through {end.isoformat()}" if start and end else "invalid"
    return requested


# ------------------------------------------------------------------ records


def stay(world: World, reference: str) -> tuple[str, dict[str, Any]] | None:
    stays = world["stays"]
    if reference in stays:
        return reference, stays[reference]
    for stay_id, record in stays.items():
        if same_place(reference, record["name"]):
            return stay_id, record
    return None


def stay_available(stay: dict[str, Any], check_in: date | None, check_out: date | None) -> bool:
    """Whether a property's availability calendar covers the nights from check-in to check-out."""
    ranges = stay.get("available_ranges")
    if ranges is None:
        return True
    if check_in is None:
        return bool(ranges)
    end = check_out or check_in + timedelta(days=1)
    for window in ranges:
        start, stop = as_date(window[0]), as_date(window[1])
        if start and stop and start <= check_in and end <= stop:
            return True
    return False


def service_slots(restaurant: dict[str, Any], day: str | date | None) -> list[dict[str, Any]]:
    """The table times a restaurant serves on a date, from its weekly service pattern."""
    when = as_date(day) if isinstance(day, str) else day
    if when is None:
        return []
    return restaurant["weekly_slots"][when.strftime("%A").lower()]


def tables_left(world: World, restaurant_id: str, day: str, slot: dict[str, Any], ignore_booking: str | None = None) -> int:
    """Tables still open in a slot: its tables minus confirmed bookings and unexpired holds at that time."""
    at = parse_time(slot["time"])

    def here(record: dict[str, Any]) -> bool:
        return record.get("restaurant_id") == restaurant_id and record.get("date") == day and parse_time(str(record.get("time"))) == at

    booked = sum(
        1 for bid, booking in world["dining_bookings"].items()
        if bid != ignore_booking and booking.get("status") == "confirmed" and here(booking)
    )
    held = sum(
        1 for hold in world["table_holds"].values()
        if hold.get("status") == "held" and here(hold) and datetime.fromisoformat(hold["expires_at"]) > now(world)
    )
    return max(0, slot["tables"] - booked - held)


def stay_name(world: World, stay_id: str) -> str:
    return (
        stays[stay_id]["name"]
        if stay_id in (stays := world["stays"])
        else stay_id
    )


def reservation(world: World, reference: str) -> tuple[str, dict[str, Any]] | None:
    """A stay reservation by id or confirmation code."""
    reservations = world["stay_reservations"]
    if reference in reservations:
        return reference, reservations[reference]
    for rid, record in reservations.items():
        if same_ref(reference, rid) or same_ref(reference, record["confirmation_code"]):
            return rid, record
    return None


def guest_reservations(
    world: World, guest_reference: str
) -> list[tuple[str, dict[str, Any]]]:
    return [
        (rid, r)
        for rid, r in sorted(world["stay_reservations"].items())
        if r["guest_reference"] == guest_reference and r["status"] != "cancelled"
    ]


def member(world: World, identifier: str) -> tuple[str, dict[str, Any]] | None:
    members = world["members"]
    wanted = normalized(identifier)
    if not wanted or wanted in MISSING:
        return None
    if identifier in members:
        return identifier, members[identifier]
    for reference, record in members.items():
        if same_ref(identifier, reference) or any(
            same_ref(identifier, i) for i in record["identifiers"]
        ):
            return reference, record
    return None


def restaurant(world: World, reference: str) -> tuple[str, dict[str, Any]] | None:
    restaurants = world["restaurants"]
    if reference in restaurants:
        return reference, restaurants[reference]
    wanted = normalized(reference)
    for rid, record in restaurants.items():
        if wanted and (wanted == normalized(rid) or same_place(reference, record["name"])):
            return rid, record
    return None


def event(world: World, reference: str) -> tuple[str, dict[str, Any]] | None:
    events = world["events"]
    if reference in events:
        return reference, events[reference]
    wanted = normalized(reference)
    for eid, record in events.items():
        if wanted and (wanted == normalized(eid) or wanted == normalized(record.get("name"))):
            return eid, record
    return None


def seats_left(record: dict[str, Any]) -> int:
    return max(int(record["capacity"]) - int(record["seats_reserved"]), 0)


def capacity_status(record: dict[str, Any]) -> str:
    """An event's capacity standing, worked out from its capacity and the seats reserved so far."""
    if seats_left(record) > 0:
        return "available"
    return "waitlist_only" if record.get("waitlist_open") else "full"


def return_event_seats(world: World, reservation: dict[str, Any]) -> None:
    record = world["events"].get(reservation.get("event_id"))
    if record is not None:
        record["seats_reserved"] = max(int(record["seats_reserved"]) - int(reservation["attendee_count"]), 0)


# A cancelled booking, or one released with its stay, holds nothing: it can be read but not changed.
INACTIVE_BOOKING = {"cancelled", "released"}


def caller_reservations(world: World) -> list[tuple[str, dict[str, Any]]]:
    return [
        (rid, r)
        for rid, r in sorted(world["event_reservations"].items())
        if r["status"] not in INACTIVE_BOOKING and owned_by_caller(world, r)
    ]


# ------------------------------------------------------------- stay changes


def _nights(check_in: str, check_out: str) -> int:
    start, end = as_date(check_in), as_date(check_out)
    return max((end - start).days, 0) if start and end else 0


def new_dates(reservation: dict[str, Any], requested: str) -> tuple[str, str] | None:
    """New (check_in, check_out): "check-out from 10-17 to 10-18" moves only the check-out."""
    dates = parse_dates(requested, int(reservation["check_in_date"][:4]))
    if not dates:
        return None
    check_in, check_out = reservation["check_in_date"], reservation["check_out_date"]
    text = normalized(requested)
    moves_in = mentions(text, "check-in", "check in", "checkin", "arrival", "arrive")
    moves_out = mentions(
        text, "check-out", "check out", "checkout", "departure", "depart", "leave"
    )
    if (
        moves_out != moves_in
    ):  # one named date moves; the dates the stay already has are context
        new = [
            d.isoformat() for d in dates if d.isoformat() not in (check_in, check_out)
        ]
        new = new or [dates[-1].isoformat()]
        return (check_in, new[-1]) if moves_out else (new[0], check_out)
    named = re.findall(r"\d{4}-\d{2}-\d{2}", text) or [d.isoformat() for d in dates]
    if (
        len(named) > 2
    ):  # "from <current range> to <new range>": the current dates are context
        named = [d for d in named if d not in (check_in, check_out)] or named
    if len(named) >= 2:  # "X to Y" is the new range, literally
        return named[0], named[-1]
    return check_in, named[0]


def _requested_party(requested: str, current: int) -> int | None:
    """The party size a free-text change asks for ("add two guests" -> current + 2, "party of 4" -> 4)."""
    text = re.sub(
        r"\d{4}-\d{2}-\d{2}(?:t[\d:+\-.z]*)?|\d{1,2}:\d{2}", " ", normalized(requested)
    )
    if re.search(r"(?<!\w)-\d|\d+\.\d+", text):
        return None
    words = {**NUMBER_WORDS, "a": 1, "an": 1, "another": 1}
    text = re.sub(
        r"\b(" + "|".join(words) + r")\b", lambda m: str(words[m.group(1)]), text
    )
    totals = re.findall(r"\b(?:making|total(?:\s+of)?|to|of|for|party[_ ]size:?)\s+(?:party\s+)?(?:size\s+)?(?:of\s+|to\s+)?(\d{1,2})\b", text)
    if totals:
        return int(totals[-1])
    if m := re.search(r"\b(\d{1,2})\s+(?:guests?\s+)?(?:in\s+)?total\b", text):
        return int(m.group(1))
    if m := re.search(
        r"\b(?:add(?:ing)?|plus|increase(?:\s+(?:the\s+)?party(?:\s+size)?)?\s+by|bring)\s+(\d{1,2})\b|\b(\d{1,2})\s+(?:more|additional|extra)\b",
        text,
    ):
        return current + int(m.group(1) or m.group(2))
    if m := re.search(
        r"\b(?:remove|drop|reduce(?:\s+(?:the\s+)?party(?:\s+size)?)?\s+by|minus)\s+(\d{1,2})\b|\b(\d{1,2})\s+fewer\b",
        text,
    ):
        return max(current - int(m.group(1) or m.group(2)), 1)
    numbers = [int(n) for n in re.findall(r"\b(\d{1,2})\b", text)]
    return numbers[0] if len(numbers) == 1 else None


def change_plan(
    world: World, reservation: dict[str, Any], change_type: str, requested: str
) -> tuple[str, str, float] | None:
    """(kind, summary, price_difference) for a requested stay change, or None when unparseable."""
    policies = world["policies"]
    stay = world["stays"][reservation["stay_id"]]
    name = stay["name"]
    rate = stay["nightly_rate"]
    kind = normalized(change_type)
    if kind not in {"cancel", "change_party", "change_dates"}:
        return None
    if kind.startswith("cancel"):
        refund = reservation["amount_paid"]
        return (
            "cancel",
            f"Cancel {name} reservation with {refund:g} {reservation['currency']} refund",
            -float(refund),
        )
    if "party" in kind or "guest" in kind:
        count = _requested_party(requested, reservation["guest_count"])
        if count is None:
            return None
        if count <= 0 or count > stay["sleeps"]:
            return None
        nights = _nights(reservation["check_in_date"], reservation["check_out_date"])
        added = count - reservation["guest_count"]
        fee = policies["extra_guest_fee_per_night"]
        return (
            "change_party",
            f"Change party size from {reservation.get('guest_count', count)} to {count}",
            round(max(added, 0) * nights * fee, 2),
        )
    new = new_dates(reservation, requested)
    if not new:
        return None
    if not as_date(new[0]) or not as_date(new[1]) or new[0] >= new[1]:
        return None
    nights_before = _nights(reservation["check_in_date"], reservation["check_out_date"])
    nights_after = _nights(new[0], new[1])
    difference = (nights_after - nights_before) * rate
    fee, waived = stay_change_fee(world, reservation)
    difference += fee
    if new[0] == reservation["check_in_date"]:
        summary = (
            f"Move {name} check-out from {reservation['check_out_date']} to {new[1]}"
        )
    else:
        summary = f"Move {name} stay from {reservation['check_in_date']} through {reservation['check_out_date']} to {new[0]} through {new[1]}"
    if waived:
        summary += " without change fee"
    return "change_dates", summary, round(difference, 2)


def change_deadline(world: World, reservation: dict[str, Any]) -> str:
    """Last moment a stay can be changed without the property's approval, under its rate plan."""
    rule = world["policies"]["rate_plans"][reservation["rate_plan"]]["change_deadline"]
    day = date.fromisoformat(reservation[rule["relative_to"]]) - timedelta(days=rule["days_before"])
    zone = ZoneInfo(world["stays"][reservation["stay_id"]]["timezone"])
    return iso(datetime.combine(day, time.fromisoformat(rule["time"]), zone))


def stay_change_fee(world: World, reservation: dict[str, Any]) -> tuple[float, str | None]:
    """(change fee for moving this stay's dates, reason it is waived or None)."""
    fee = float(world["policies"]["change_fee"])
    if reservation.get("change_fee_waived"):
        return 0.0, "waived"
    if not fee or reservation.get("booking_channel") != "direct":
        return fee, None
    name = stay_name(world, reservation["stay_id"])
    check_in, check_out = as_date(reservation["check_in_date"]), as_date(reservation["check_out_date"])
    for place, disruption in world["disruptions"].items():
        if not same_place(name, place):
            continue
        if disruption["status"] != "affected":
            continue
        affected = parse_dates(disruption.get("affected_window"))
        if affected and check_in and check_out and (check_in > max(affected) or check_out - timedelta(days=1) < min(affected)):
            continue
        return 0.0, str(disruption.get("disruption_type") or "disruption")
    return fee, None


def release_linked_bookings(world: World, reservation_id: str, check_in: str | None, check_out: str | None) -> list[str]:
    """Bookings held under a stay are released when the stay no longer covers their date."""
    released: list[str] = []
    for table in ("event_reservations", "dining_bookings"):
        for booking_id, booking in world[table].items():
            if booking.get("stay_reservation_id") != reservation_id or booking.get("status") != "confirmed":
                continue
            date = booking.get("date")
            if date is None and table == "event_reservations":
                date = str((world["events"].get(booking.get("event_id")) or {}).get("start_at", ""))[:10]
            covered = check_in is not None and check_out is not None and date is not None and check_in <= date < check_out
            if not covered:
                if table == "event_reservations":
                    return_event_seats(world, booking)
                booking["status"] = "released"
                booking["release_reason"] = "stay_no_longer_covers_date"
                released.append(booking_id)
    return released
