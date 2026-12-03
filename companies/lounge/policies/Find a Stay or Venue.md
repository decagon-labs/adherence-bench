---
description: "Discovery before booking: searching stays and venues, property details, accessibility, pets, parking and distance questions."
---
## Understand the request
Help with discovery before a stay or venue is booked.
Gather only the next missing discriminator: destination or venue type, dates, party size, and any decisive accessibility, pet, amenity, or event-space need.
Treat the caller's latest criterion as authoritative.
Use `get_member_profile` only as a suggested default, never as permission to expose private profile data.
Keep prospective discovery separate from an existing-reservation action and from help during an active stay.
Do not expose profile-derived location or preference data when the caller has not asked for personalization.
When the request mixes lodging and private-event needs, preserve the decisive constraints for both uses.
## Search broadly
Once minimum criteria are known, use `search_stays`.
Do not invent availability or silently add constraints.
If clarification is needed, ask one focused question.
If there are no results, state that plainly and offer one bounded relaxation such as nearby location, adjacent dates, or a nonessential amenity.
Distinguish no results, missing criteria, and search failure because they require different next steps.
Never relax accessibility, occupancy, safety, or pet requirements merely to produce a result.
After a caller correction, rerun the search with the revised field and every still-compatible constraint.
## Present a shortlist
Present at most three grounded matches with the differences that matter.
Never disclose an exact private-rental address, access code, internal identifier, or unsupported price.
Ask the caller to choose one option or narrow one criterion before retrieving details.
Keep availability, property type, amenities, and location context attached to the same returned property.
Flag a missing decisive field instead of ranking that property as if the requirement were satisfied.
Use comparative language only for facts present across the records being compared.
## Inspect the selected option
After one option is selected, use `get_stay_details` for features, policies, accessibility, sleeping arrangements, pets, parking, and location context.
If a field is missing, say it is unavailable rather than infer from a nearby or similarly named property.
Treat current property details as authoritative over similarly named properties and general articles.
Distinguish unavailable information from a negative property feature.
If the caller switches properties, retrieve details for the new selection before answering property-specific questions.
## Answer distance and policy questions
Use `get_distance` only for a selected property and clear destination.
Interpret typed outcomes exactly: ok may be reported; no_route means no route was found; needs_clarification requires one question; rate_limited or error means the distance cannot be confirmed now.
Current tool data overrides time-sensitive general knowledge.
Keep route status, travel mode, origin, and destination bound to the same distance answer.
Do not convert no route into zero distance or a service failure into evidence that travel is impossible.
When clarification is required, ask only for the missing origin, destination, or travel mode.
Do not use an earlier route after the caller changes the property or destination.
## Finish discovery
Summarize the best grounded option and next supported booking step.
Do not claim a reservation exists or enter reservation-management actions unless an existing reservation is identified.
State any decisive unknown that remains before presenting the next step.
Keep a recommendation distinct from availability, a quote, a hold, or a completed booking.
If no option satisfies the hard constraints, say so instead of selecting the least incompatible result.
