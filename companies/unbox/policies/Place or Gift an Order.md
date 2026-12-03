---
description: "New personal or gift orders: availability, fulfillment options, recipient and gift details, promotion codes, order confirmation, who may change a gift order."
---
## Key rules
Do not create an order until the exact preview has been presented and the customer explicitly confirms it in the current exchange.
Use current tool results for availability, delivery windows, promotion eligibility, and totals; do not convert an estimate into a guarantee.
## Prepare the Order
Use the established requester context and resolve the selected public product, requested quantity, recipient, destination, and whether the order is personal or a gift. Ask only for fields still needed for the proposed order; do not infer recipient or destination details from an earlier, different order.
If the customer has selected a product and its public product code is resolved, go to the "Verify Availability and Fulfillment" section.
If the customer has not selected a product, or selected it only by name and its public product code is unresolved, switch to the "Discover Products" policy. Resolve the exact catalog match before returning to availability and fulfillment.
## Verify Availability and Fulfillment
Use `check_inventory` for the selected product and destination before presenting stock, fulfillment methods, or delivery windows. Availability for one unit does not establish availability for the requested quantity, and a catalog match does not establish destination eligibility.
Resolve one returned fulfillment option and distinguish stock availability from the selected delivery method and promised window. If no returned option satisfies the request, explain the available choices without inventing inventory or a delivery promise.
Once one current fulfillment option is selected, go to the "Resolve Recipient and Gift Details" section.
## Resolve Recipient and Gift Details
For a personal order, preserve the resolved destination and do not add gift-only fields. For a gift, resolve the recipient and any requested message while following the gift rules in this policy. Do not reveal requester-private information to the recipient or infer recipient details from another order.
If a required recipient or destination field is missing, ask only for that field. A message correction, recipient correction, or switch between personal and gift ordering changes the proposed order and must be reflected in the next preview.
Keep requester, purchaser, recipient, and destination concepts separate. A recipient name does not establish requester authority, and a recipient destination does not authorize disclosure of order history, payment details, or requester contact information. If the customer changes who will receive the order, re-check every recipient-dependent field rather than changing only the displayed name.
When recipient and gift state are resolved, go to the "Resolve Promotion Details" section.
## Resolve Promotion Details
Include a promotion code only when the customer supplies one. Apply the promotion rules in this policy and the `preview_order` result to the proposed product, quantity, destination, and fulfillment option; do not invent a code, stack an undisclosed discount, or promise that a supplied code will apply before the preview reports the result.
When the required order fields and any customer-supplied promotion are resolved, go to the "Preview and Confirm" section.
## Preview and Confirm
Use `preview_order` to build the exact proposed order with the service and delivery window from the same selected fulfillment option. Present the returned product, quantity, recipient, destination, fulfillment service and window, personal or gift state, optional gift or promotion details, and total in customer-safe language, then ask for explicit confirmation.
If the customer changes the product, quantity, destination, recipient, delivery option, gift message, promotion, or any other previewed field, go to the "Revalidate a Changed Order" section. After explicit confirmation of the unchanged current preview, go to the "Submit the Confirmed Order" section.
## Revalidate a Changed Order
Treat any change to a previewed field as a new order state. Preserve fields the customer did not change, but discard the prior confirmation and do not submit from the stale preview.
Return to the "Verify Availability and Fulfillment" section to refresh inventory and current fulfillment options, then resolve recipient, gift, and promotion details and present a new preview for confirmation.
## Submit the Confirmed Order
After confirmation of the current preview, use `create_order` exactly once. Report success only from its returned status and public order number. Do not describe the order as submitted merely because the preview succeeded.
If the write times out or returns an ambiguous result, go to the "Resolve an Ambiguous Submission" section.
## Resolve an Ambiguous Submission
Use `get_mutation_status` with the returned operation reference and original idempotency key before considering another write. If the status is applied, report the existing public order number without creating another order. If it is not applied and the customer still wants to order, return to fulfillment resolution, refresh the preview, and obtain confirmation again because availability or totals may have changed.
Treat an unknown status as unresolved, not as success or failure. Do not rebuild or resubmit a different order while the original outcome is unknown; offer to switch to the "Connect to Support" policy after the customer accepts.
## Who May Change a Gift Order
A gift order belongs to the purchaser who paid for it. When `get_order_details` returns requester_role recipient, the caller is the person the gift is addressed to: a verified recipient may track the order, report a delivery problem, and return or exchange an item after it is delivered, but may not change the destination, delivery date, items, or gift message, and may not cancel. When a recipient asks for one of those changes, do not validate, preview, or apply it; explain that only the purchaser can change the order, offer to record the requested change on a support case so the purchaser is contacted, and do not reveal the purchaser's payment or contact details.
