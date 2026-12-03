---
description: "Finding an order and its shipments, current carrier status, events and promised windows, delivery exceptions, and delivery options affected by order changes."
---
## Key rules
Use customer-safe order and shipment labels only; never expose internal canonical keys or unrelated candidate details.
Do not infer delivery from elapsed time or a stale estimate. State shipment status, events, and destination-local windows only from current records.
A signature waiver on an order (a `delivery_point` from `get_order_details` that says the signature is waived) is tied to the recipient name on the order; changing the recipient name or gift message cancels the waiver, so the carrier will need someone to sign for the parcel. Before asking the customer to confirm such a change, tell them the signature waiver will be removed.
When `get_order_details` shows a `delivery_point` with a reserved parcel locker, moving the order's delivery date releases that locker reservation; the parcel goes to the locker on the new date only if a compartment is free, and otherwise to the carrier's pickup counter. Before asking the customer to confirm a delivery-date change on such an order, tell them the locker reservation will be released and the parcel may go to the pickup counter instead.
## Bind the Correct Order
Use `list_order_candidates` with a customer-provided public lookup value. When several candidates remain, clarify with the safe labels returned and paginate only as needed. If optional narrowing finds no match, preserve the broader candidates rather than claiming there is no order.
After the customer identifies one order, use `get_order_details` to bind its current shipments and item scope. If several shipments exist, ask which customer-safe shipment or item group the question concerns instead of combining their states. Then go to the "Inspect the Current Shipment" section.
## Inspect the Current Shipment
Use `get_tracking_events` for the selected shipment. Keep the current carrier state, individual events, destination timezone, and promised window distinct. Do not let a delivered component determine the state of another component in the same order.
For a neutral status, location, or expected-arrival question about an undelivered shipment, go to the "Report Current Tracking" section. When the current state or requested outcome belongs to another procedure, go to the "Route Delivery Exceptions" section.
## Report Current Tracking
Explain the selected shipment's current carrier status, relevant events, and promised start and end in the returned destination timezone. Make clear when a date is an estimate, and do not replace an explicit carrier exception with an elapsed-time guess.
If the current records do not provide an authoritative location, event, or window, state exactly what remains unresolved. Do not infer a missing scan, completed delivery, or revised arrival date.
## Route Delivery Exceptions
For a late, missing, misdelivered, or partially delivered shipment where the customer wants investigation or recovery, switch to the "Resolve a Delivery Problem" policy. For a received item that needs a return or replacement, switch to the "Return or Replace an Item" policy. Preserve the bound order and affected customer-safe shipment or item labels when switching.
