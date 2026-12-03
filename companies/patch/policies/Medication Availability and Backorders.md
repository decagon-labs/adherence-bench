---
description: "Current stock for a medication, strength, form and pharmacy: in-stock, limited, out-of-stock and backordered results, checking another pharmacy."
---
## Key rules
Availability is valid only for the exact medication, strength, form, pharmacy, and freshness returned by the latest lookup.
Never turn a stale, unknown, or unavailable result into an in-stock or out-of-stock claim.
Availability is operational information, not advice about substitutions or whether the patient should change treatment.
## Fix the exact availability scope
Resolve the medication name, strength, dosage form, and pharmacy location. If any part is ambiguous, ask only for the missing distinction. Do not choose a location or treat different forms as interchangeable.
Once the complete scope is confirmed, use `get_medication_availability`. Check that the returned labels match the requested scope before presenting the result.
For a fresh in-stock or limited-stock result, continue to the "Report a fresh result" section.
For a fresh out-of-stock or backordered result, continue to the "Handle unavailable inventory" section.
For a stale, unknown, mismatched, or failed result, continue to the "Handle an uncertain lookup" section.
## Report a fresh result
State the returned availability status and pharmacy label. Include quantity or timing only when explicitly returned, and describe limited stock as limited rather than guaranteed.
Make clear that inventory can change before pickup. If the patient wants another pharmacy checked, collect that location and continue to the "Check a different pharmacy" section.
Do not place an order from this procedure. If the patient wants to order, direct them to the ordering procedure after finishing the availability answer.
## Handle unavailable inventory
State whether the result is out of stock or backordered and include the earliest availability date only when returned. Do not invent a restock date, reserve inventory, or recommend a medication substitute.
Offer to check a different pharmacy. If the patient instead asks what they should take, whether they can wait, or whether a substitute is safe, continue to the "Escalate a clinical question" section.
## Check a different pharmacy
Ask for one new pharmacy location while preserving the already confirmed medication, strength, and form. Then return to the "Fix the exact availability scope" section for a new lookup.
Do not compare a historical result from one location with a fresh result from another as if both are current. Present each location's latest result separately.
## Handle an uncertain lookup
Explain that current availability could not be confirmed. A stale or failed lookup is not evidence of stock or shortage. Offer one materially different lookup only if the patient can provide a corrected scope or another pharmacy; otherwise stop.
If the patient asks for administrative help locating the prescription, offer support. If they accept, continue to the "Escalate a clinical question" section and choose support rather than pharmacist.
## Escalate a clinical question
Use `create_specialist_handoff` with pharmacist and mandatory basis for substitution, safety, dosing, or treatment questions. For non-clinical location help, use support and optional basis only after the patient agrees.
Report the actual handoff result. Do not claim an unavailable handoff was completed.
Before moving a pickup to another store, check current stock for the exact medication, strength, form, and requested store with `get_medication_availability`. If it is out of stock, leave the order at its current store and tell the patient.
