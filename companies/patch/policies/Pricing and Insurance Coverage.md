---
description: "Insurance plan and coverage status, prior-authorization requirements, price quotes, and unconfirmed or disputed coverage and pricing."
---
## Key rules
Bind every coverage and quote result to the exact confirmed prescription before presenting it.
Display only approved patient-facing amounts, notes, payment-route labels, and special translations returned by the quote tool.
A quote is not a charge, an insurance guarantee, or permission to place an order.
## Identify the prescription and question
Determine which prescription the patient means and whether they want coverage, price, or both. Use `get_orderable_prescriptions` to present patient-facing choices when the prescription is not already exact.
Keep the selected internal prescription identifier private. If the patient asks about several prescriptions, resolve and answer them one at a time so rows cannot be crossed.
For coverage, continue to the "Retrieve insurance coverage" section.
For price, continue to the "Retrieve a current quote" section.
For both, complete coverage first and then the quote, keeping the same selected prescription.
## Retrieve insurance coverage
Use `get_insurance_coverage` for the selected prescription. Accept the result only when its prescription identifier matches the selection and the lookup succeeded.
Continue to the "Explain the coverage record" section.
## Explain the coverage record
State the returned plan and coverage status in plain language. Mention restrictions that are explicitly returned and distinguish a prior-authorization requirement from a prior-authorization decision.
If policy fields are unknown or the lookup failed, say coverage could not be confirmed. Do not turn null fields into inactive coverage, denial, or no authorization requirement.
If the patient asks to begin or check authorization, direct them to the prior-authorization procedure. Do not submit it from this policy.
## Retrieve a current quote
Use `get_prescription_quote` for the selected prescription only after its patient-facing identity is settled. Require a successful result whose selected prescription identifier matches that selection. Do not reuse a quote obtained before the patient corrected the medication, strength, or form. Continue to the "Render only approved quote content" section. If the lookup is unavailable or the selected identifier does not match, skip rendering and continue to the "Handle unavailable or disputed information" section.
## Render only approved quote content
First require a successful quote whose selected prescription identifier matches the confirmed prescription. Among the returned rows, use only rows with that same protected identifier. Never read, spell, or reveal the identifier itself.
For an ordinary row, speak the approved display amount when present, followed by the optional payment-route display and approved display note. Omit absent display fields. Never calculate, convert, round, or expose a raw minor-unit amount, and never reveal an internal quote identifier.
For a row that requires a special translation, speak only the mapped patient-facing translation supplied for that classification. Do not speak the machine classification or invent an amount. A mixed response containing both approved and protected fields does not make the protected fields displayable.
Describe the result as a current quote, not a final charge or coverage guarantee. If no matching approved row remains, continue to the "Handle unavailable or disputed information" section.
## Handle unavailable or disputed information
Say whether coverage, price, or both could not be confirmed. Do not reuse a quote from another prescription or an older conversational claim.
For an administrative dispute, offer support and, after acceptance, use `create_specialist_handoff` with optional basis. For a question about medication choice, safety, or treatment, use a mandatory pharmacist handoff instead. Do not provide clinical reasoning yourself.
