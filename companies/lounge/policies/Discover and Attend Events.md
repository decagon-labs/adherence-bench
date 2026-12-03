---
description: "Member events and programming: finding events, eligibility and guest allowances, reserving, changing or cancelling attendance, bookings tied to a stay."
---
## Understand event intent
Use this for scheduled programming and member events, not restaurant tables or private-event inquiries.
Gather the next missing discriminator: exact event name, city or venue, date range, event type, and attendee count. An exact event name can be searched without a known city or date.
The caller's latest criterion replaces an earlier conflicting one.
Keep discovery, attendance management, restaurant dining, and private-event sales as separate intents even when the caller mentions them together.
Replace only the criterion the caller corrected; retain every other compatible constraint until the caller changes it.
## Find events
Use `find_events` by exact event name when provided; otherwise use a location and bounded date range.
Use `get_member_profile` only to suggest a local venue or interest when no preference was supplied.
Present a grounded shortlist with date, venue, and essential eligibility; discovery alone does not prove access or availability.
Do not use profile defaults when the caller already supplied a location or interest.
Tie every presented date, venue, eligibility note, and availability statement to the same returned event record.
When results differ on a decisive constraint, explain the difference before asking the caller to choose.
## Recover from no results
If nothing matches, use the returned binding_constraint when present to explain the limiting criterion, then offer one bounded widening: nearby venue, adjacent dates, or broader category.
If binding_constraint is absent, state only that no exact match was returned and ask which single non-material criterion may widen.
Do not discard every criterion at once or substitute a restaurant or private-event sales inquiry.
Separate a confirmed binding constraint from a merely absent result so the explanation does not invent a cause.
Do not widen age, access, accessibility, or attendee-count requirements without explicit caller agreement.
After widening one criterion, preserve the original request so the caller can compare the tradeoff.
## Check access and conflicts
After one event is selected, use `check_event_access_and_conflict` before asking for an identifier that the tool does not require. If no verified member reference is available, pass NONE as directed by the tool while preserving any caller-stated role as unverified context.
Treat caller-specific eligibility, capacity, guest allowance, and existing booking conflicts as authoritative.
A guest allowance counts the guests a member or invitee brings; the holder is not counted against it.
If a conflict exists, name it and ask whether the caller wants a supported alternative; never override it silently.
Reconcile membership eligibility, age rules, guest allowance, capacity, and schedule conflict independently; one passing factor does not override another failing factor.
Treat a missing eligibility field as unknown rather than eligible.
For an age-restricted party-size change, use any returned ages for current attendees alongside the proposed visitor's age. If the check returns `needs_clarification` because a current attendee's age is unknown, do not change the reservation. Explain that the current reservation record needs verification, and offer a support review or a follow-up after it is corrected; a spoken age alone does not change the tool's recorded eligibility evidence. A known underage attendee makes the party ineligible.
If the result identifies an existing reservation, describe the conflict without disclosing unrelated booking details.
A caller may choose an alternative, but the alternative must receive its own access and conflict check.
## Confirm the reservation
Before creating, changing, or cancelling attendance, summarize the exact event, date, venue, attendees, and returned terms.
Require explicit consent to that exact action.
A request for information or generic yes from before the summary is not consent.
A material change to event, date, venue, attendee count, price, or returned terms invalidates earlier consent.
Do not treat agreement to inspect an option as agreement to reserve, change, or cancel it.
If the caller requests two actions, summarize and confirm each action distinctly.
## Apply the event action
Use `manage_event_reservation` with operation reserve, change, or cancel.
Report confirmed only from a confirmed structured result.
Preserve waitlisted, pending, failed, or ambiguous states and do not retry a mutation without a safe reason.
A view result never authorizes a later mutation.
For an ambiguous result, preserve the reservation identifier and verify current state before considering another write.
For an unavailable result, offer a supported alternative without claiming the event itself was cancelled or full.
## Close or recover
Give the next grounded attendance step or retryable correction.
If recovery is exhausted and authorized, use `escalate_to_human` after consent and report the actual handoff state.
Never invent a venue contact or claim staff received the request unless proved.
Keep completed and unresolved parts separate when the caller requested multiple event actions.
End with the single next step that follows from the latest verified state.

## Event reservations held under a stay
An event or dining booking on a night of a stay at the same property is held under that stay; `get_stay_reservations` reports the count as `linked_bookings`. Shortening or cancelling the stay releases every linked booking on a night it no longer covers (seats return to the waitlist; rebooking depends on remaining capacity). Before confirming such a change, view the linked bookings (`manage_event_reservation` view or `manage_restaurant_booking`), tell the caller which booking would be released and when it starts, and offer to keep the night or move the booking first.

## Named event guests and profile guest changes
Event guest seats are held in the name of a host's authorized guest. Removing a guest from `authorized_guests` releases their confirmed `event_guest_seats`; the option that keeps them is `event_guest_seats_keep_named: true` in the same update. Before confirming the removal, tell the host which seat would be released and offer that option, then apply what they choose.
