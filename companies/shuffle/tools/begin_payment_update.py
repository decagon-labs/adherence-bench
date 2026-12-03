"""Send a secure form for an agreed payment-method update.

SAVE_ONLY stores a card without collecting money or changing membership; use invoice_id NONE.
PAY_AND_RESTART collects the selected OPEN invoice and restarts membership with renewal.
Read the current invoice and follow Payments, Billing & Refunds before asking for consent.
Creating a session does not collect money. Never request card credentials in chat.
"""

from ._payment_updates import OUTPUT_SCHEMA, account, result
from .lib import account_world, amount_due, next_id

INPUT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "purpose": {"type": "string", "enum": ["SAVE_ONLY", "PAY_AND_RESTART"]},
        "invoice_id": {"type": "string", "description": "Exact OPEN invoice ID for payment, or NONE for SAVE_ONLY."},
    },
    "required": ["purpose", "invoice_id"],
}


def begin_payment_update(purpose, invoice_id, *, synthetic_world, caller):
    synthetic_world = account_world(synthetic_world, caller)
    state = account(synthetic_world)
    if state is None:
        return result("REJECTED", error="Authenticated direct-billed payment account required")
    invoice = synthetic_world["invoices"].get(invoice_id)
    if purpose == "PAY_AND_RESTART":
        if not invoice or invoice["status"] != "OPEN" or invoice["amount"] <= 0:
            return result("REJECTED", error="Select a current open invoice with an amount due")
        if synthetic_world["subscription"]["pending_change"]:
            return result("REJECTED", error="A scheduled membership change requires billing review before restart")
    elif purpose != "SAVE_ONLY" or invoice_id != "NONE":
        return result("REJECTED", error="SAVE_ONLY requires invoice_id NONE")
    sessions = state["sessions"]
    session_id = next_id(sessions, "payment_session")
    session = {
        "session_id": session_id, "purpose": purpose, "status": "WAITING",
        "invoice_id": invoice_id if invoice else None,
        "amount_to_collect": amount_due(synthetic_world, invoice) if invoice else 0,
        "currency": invoice["currency"] if invoice else synthetic_world["subscription"]["billing_currency"],
        "method": None, "transaction_id": None,
        "secure_url": f"https://payments.shuffle.example/update/{session_id}",
    }
    sessions[session_id] = session
    return result("SENT", session)
