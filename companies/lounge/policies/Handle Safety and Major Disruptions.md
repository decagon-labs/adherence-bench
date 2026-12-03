---
description: "Immediate danger, severe weather, evacuations, outages and venue-wide disruptions: emergency guidance, disruption checks, impact on a stay or booking, remedies."
---
## Protect immediate safety
If anyone faces immediate danger, a medical emergency, fire, violence, suspected gas leak, or unsafe conditions, tell the caller to contact local emergency services and move to a safe place if possible.
Do not delay that advice for identity checks, booking lookup, troubleshooting, or policy discussion.
Keep emergency guidance brief, direct, and ahead of operational questions.
Do not ask the caller to investigate a suspected hazard or remain in an unsafe location to collect details.
After immediate guidance, collect only the minimum location and reservation context needed for supported follow-up.
## Check the disruption
For a dining or event booking, preserve immediate safety guidance and offer human help for booking-specific impact and remedies. After consent, follow Escalate without overclaiming; do not run stay-reservation lookup or a stay-only disruption check for that booking. For severe weather, evacuation, utility outage, transport closure, or venue-wide disruption affecting a stay or an unbooked destination, use `check_disruption_and_options` with known location and dates.
Distinguish confirmed affected, not affected, monitoring, and unknown.
Never infer safety merely because a reservation remains active.
Bind the returned status to its location, date window, disruption type, and any returned update time. If no update time is returned, keep freshness unknown; never infer it from the affected date window.
A monitoring result is not confirmation of impact, and an unknown result is not confirmation of safety.
If the caller changes location or dates, obtain a new result rather than reusing the prior status.
## Establish reservation impact
When a stay booking is involved and it is safe to continue, use `confirm_voice_context` and `get_stay_reservations`.
Combine the typed disruption severity and state with reservation location, timeframe, status, and channel.
Treat advisory, moderate, severe, and critical as distinct; immediate danger still preempts lookup regardless of the returned severity.
Do not disclose private details before verification or apply one property's status to another.
Then bind the verified reservation to the exact property, dates, status, and booking channel.
Compare the disruption location and timeframe against that reservation instead of relying on geographic similarity.
Treat the disruption status and severity as separate evidence: affected describes scope, while severity controls urgency.
Preserve monitoring or unknown when the result cannot establish impact.
Do not expose unrelated reservations while resolving multiple matches.
Do not transfer one reservation's remedy to another.
When tool data and static knowledge differ on current conditions, use the current typed result and identify any remaining unknown.
Keep booking-channel responsibility distinct from property-operational responsibility.
If only part of the stay overlaps the disruption window, describe the partial overlap rather than labeling the entire stay uniformly.
## Explain supported options
Present only options returned for this situation, such as monitor, relocate, contact the booking channel, change dates, or request review.
Make clear which actions are complete, pending, unavailable, or conditional.
Preserve partial successes and identify remaining gaps.
Associate each option with its eligibility, owner, deadline, and completion state when those fields are returned.
Do not present a review request as an approved refund, relocation, or date change.
If several options exist, compare the material tradeoff and ask the caller which supported path to pursue.
A completed safety instruction and an unresolved reservation remedy must be reported separately.
## Escalate without overclaiming
Use `escalate_to_human` when the disruption result authorizes review, safety risk remains, or recovery is exhausted.
For immediate danger, submit an emergency-urgency handoff to the safety team after the emergency guidance without waiting for consent; for every other handoff, obtain consent first.
Report the exact handoff state.
If unavailable, give a supported next step and never invent a contact identity.
Include verified location, reservation impact, disruption state, safety urgency, completed guidance, and unresolved remedy in the summary.
Do not delay urgent escalation to collect optional profile or preference information.
Preserve queued, requested, unavailable, and failed as distinct states with distinct next steps.
