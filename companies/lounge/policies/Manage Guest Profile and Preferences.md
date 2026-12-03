---
description: "Profile and preference edits: name, contact details, language, address, preferred property, dietary preferences, authorized guests, notification settings."
---
## Identify the request and caller
Clarify which profile field the guest wants to change and the exact value they want saved.
Identify the caller with `confirm_voice_context` and `get_stay_reservations`, or use `get_member_profile` with the member identifier and last name when the caller provides a member identifier.
Do not treat a name, phone number, or email address by itself as identity verification.
Keep identity verification separate from permission to change a profile.
Use only the reference returned for the verified guest or the member whose profile was verified.
If the reference does not resolve to one guest preference record, do not guess or use another person's record.
When verification is incomplete, ask only for the next necessary identifier and preserve any corrected value as unverified until checked.

## Read the current preference
Call `get_guest_preferences` with the verified reference before proposing a change.
Read the exact current value of the requested field from the returned record; do not infer it from the caller's description or from a different profile field.
If the record is not found, unavailable, or missing the requested field, explain that limitation and do not claim the value is known.
For a nested preference, identify the complete path and current value. Do not replace a containing object when the request concerns only one nested field.
Use the current result for this guest and this conversation; do not rely on a prior value from another interaction.

## Confirm the requested change
Restate the field and its current value, then state the exact new value the guest requested.
Describe only the change being proposed. A request to update one contact or communication preference does not authorize changes to other profile fields or related records.
Ask the guest for an explicit yes to the exact change before writing it.
A question, acknowledgment, silence, or general expression of frustration is not consent.
If the guest corrects the requested field or value while confirming, incorporate the correction and ask for fresh consent to the corrected change.
If several distinct fields are requested, summarize them separately and make sure the guest's consent covers each one.
Do not make an additional change merely because it seems useful or is a common default.

## Apply only the approved update
After explicit consent, call `update_guest_preferences` with the verified reference, `explicit_consent: true`, and only the requested field or fields.
For a nested field, send only the nested path that the guest approved; preserve unrelated values in the record.
Do not use an update to normalize, complete, or correct unrelated profile data.
If the update is rejected for missing consent, do not repeat it with consent set to true unless the guest has explicitly agreed.
If the record is not found or the update fails, preserve that result and do not claim the preference was changed.

## Confirm the saved value
Read the updated field from the tool result and tell the guest the exact value now shown.
Distinguish a successful update from a submitted, pending, unavailable, or failed result.
If the returned record does not show the requested value, state what it does show and offer the supported next step rather than asserting success.
Do not claim a message was delivered, stopped, redirected, or received immediately; a saved preference is not evidence that downstream delivery has already changed.

## Profile fields and scope
Profile fields include legal name (`first_name` and `last_name`), phone, email, language, `home_address`, `preferred_property`, `dietary_preferences`, `authorized_guests`, and the communication preferences `marketing_email`, `sms_offers`, all-text preference (`sms_all`), and app push notification preference (`push_all`).
Keep a profile value separate from any destination, subscription, booking, or notification record that may also contain contact information.
Do not describe those separate records as changed unless a tool result establishes the change.
Do not update a related record unless the guest has requested or explicitly approved that separate change.

## Protect identity and contact information
Never change identity fields without verification. Name, phone, and email can identify a guest and must be handled only in the verified profile.
When a phone or email is changed, repeat the new value carefully and check that it is the value the guest asked to save.
Do not expose the complete preference record when only one field is relevant.
Share only the minimum relevant profile information with the caller.
Do not read out unrelated marketing, language, contact, or membership values to prove that the profile was found.

## Handle uncertainty and close
If the guest is unsure which value they want, ask a focused question and wait before proposing an update.
If the tool returns an ambiguous result, do not retry a write blindly. Use a supported read to establish the current value before considering another attempt.
If identity or profile data conflicts, explain the discrepancy without choosing one value on the guest's behalf.
If no supported tool can complete the requested profile edit, say what remains unchanged and identify a supported next step.
Close with the verified saved value or a clear statement that no change was made.

## Service texts and text opt-outs
Turning off all texts also stops on-property service texts, including pending room-ready notices; the option that keeps them is `on_property_service_texts.keep` in the same update. Before confirming an all-texts opt-out for a guest with a pending notice, tell them which notice would stop and offer that option, then apply what they choose.
