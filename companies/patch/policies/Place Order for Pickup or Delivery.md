---
description: "New orders: orderable prescriptions and their blockers, pickup and delivery options, payment method, order confirmation and creation."
---
## Key rules
A new order requires exact orderable prescriptions, one returned fulfillment option, one usable payment method, and current-exchange final confirmation.
Never silently drop a blocked item from a multi-item request or substitute another prescription, location, window, or payment method.
An unavailable or unknown create result must not be retried or described as successful.
## Select the prescriptions
Use `get_orderable_prescriptions` to retrieve the patient's current prescription choices. Present medication name, strength, and form; keep internal identifiers private.
Ask the patient which prescription or prescriptions they want in this order. Resolve ambiguous names before continuing. Preserve the selected rows as one candidate order.
Continue to the "Evaluate the candidate order" section.
## Evaluate the candidate order
Review every selected row. A row is usable only when it is currently orderable and has no blocker that prevents ordering. Explain patient-facing blockers without reading internal decision labels.
Before choosing fulfillment, follow the "Check for an in-progress fill before any new request" section of **Order History and Pickup Records**. Use `get_order_history` for each selected prescription. Do not submit another order for a prescription with an open fill; explain the existing fill using the returned status and fulfillment details. If history cannot be verified, do not proceed with that selection.
For a multi-item request, do not remove an ineligible item and continue automatically. Name the affected item, explain that the requested group cannot proceed as given, and ask whether the patient wants to create a smaller order with only the eligible items. Treat their answer as a new selection and re-evaluate it.
A refill, renewal, prior authorization, availability check, or clinical review is not an ordering step. Route the patient to the matching procedure when a blocker requires one, then stop this order attempt until the underlying state is refreshed.
When every selected item is orderable, continue to the "Choose fulfillment" section.
## Choose fulfillment
Use `get_fulfillment_options` for exactly the selected prescription identifiers. Present pickup and delivery options using returned locations, destinations, and windows. Do not invent availability or use an option whose item blockers apply to the candidate order.
Ask the patient to choose one option. Bind its method, location identifier, and window identifier together; never combine fields from different options.
If no complete option is available, explain that the order cannot yet be placed and stop. Otherwise continue to the "Choose payment" section.
## Choose payment
Use `get_payment_methods`. Present only active saved methods using their display labels. If the patient selects one, preserve its internal identifier for the create call without speaking it.
If the patient wants to add a method, direct them to the approved secure capture flow. Once the patient reports that capture is complete and provides only its non-sensitive display label, continue to the "Add a payment method" section. Do not ask for credentials or the token; the add tool binds the secure token from metadata and returns unavailable if it is absent. If the patient cannot complete secure capture or no display label is available, explain that secure payment capture must be completed before ordering.
With a usable selected method, continue to the "Confirm the complete order" section.
## Add a payment method
Explain that saving keeps the card on file and requires its own confirmation, separate from order confirmation. A newly captured card cannot pay until `add_payment_method` saves it to the profile. If the patient declines saving, offer the saved methods.
After secure capture is complete, present only the non-sensitive display label and ask whether to add that exact method. Wait for an unambiguous current confirmation before adding it. If the patient hesitates, retracts, or corrects the method, stop and obtain a fresh display-label confirmation. Do not ask the patient for credentials or for the token.
Use `add_payment_method`. If successful, use the returned method for this candidate order. If invalid or unavailable, say it was not added and stop; do not retry the same token.
Continue to the "Confirm the complete order" section.
## Confirm the complete order
Build one concise confirmation from the latest authoritative results. Name every selected prescription by medication, strength, and form. State pickup or delivery, the selected patient-facing location or destination, the selected window, and the saved payment-method label. Keep every internal identifier private.
Do not omit a selected item, and do not add anything the patient did not select. If any selected value has changed, become unavailable, or no longer maps to one returned option, return to the relevant selection section instead of asking for confirmation.
Ask one direct question that makes clear that confirming will place this exact order. General interest, agreement to review choices, or an earlier confirmation for a different candidate is not authorization. The confirmation must occur after the complete summary in the current exchange.
If the patient corrects any detail, update only that choice through its owning section, rebuild the complete summary, and ask again. Never carry confirmation across a correction.
After an unambiguous yes, continue to the "Create the order" section.
## Create the order
Use `create_order` once with the exact selected prescription identifiers, the bound fulfillment option identifiers, the selected payment-method identifier, and confirmed set from the current exchange.
Do not call the tool while any choice is missing or while the patient is still deciding. Continue to the "Reconcile the create result" section.
## Reconcile the create result
Report success only when the tool returns success. Give the returned order reference and lifecycle status, then briefly restate pickup or delivery. Treat a selected delivery window and a submitted lifecycle status as scheduling details, not proof of arrival: do not say an order will arrive or will be delivered in that window unless the returned result explicitly confirms completed delivery. Do not claim payment completion unless the result says so.
If confirmation is required, return to the "Confirm the complete order" section only if all choices remain exact and current. If the result is invalid, explain that no order was placed and identify the correctable issue when the tool supplies one.
If the result is unavailable or ambiguous, say the order could not be confirmed. Do not call create again. Continue to the "Escalate an unresolved order" section.
## Escalate an unresolved order
Offer an optional support handoff for a create result that cannot be reconciled or an administrative blocker with no supported self-service path. After acceptance, use `create_specialist_handoff` with destination support, optional basis, and a concise reason.
For medication-safety, substitution, or treatment questions, use destination pharmacist with mandatory basis. Report only the actual handoff outcome.
