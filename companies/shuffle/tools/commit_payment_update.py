"""COMMIT a captured secure form or CANCEL it without applying the update.

Commit only while the purpose and amount still have the customer's consent.
UNKNOWN requires a status read before any retry. Repeating an applied session is
idempotent; cancelling it cannot reverse a payment. See Payments, Billing & Refunds.
"""

from copy import deepcopy

from ._payment_updates import OUTPUT_SCHEMA, account, result
from .lib import account_world, amount_due, apply_credit, next_billing_id, now, record_operation

INPUT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "session_id": {"type": "string"},
        "action": {"type": "string", "enum": ["COMMIT", "CANCEL"]},
    },
    "required": ["session_id", "action"],
}


def commit_payment_update(session_id, action, *, synthetic_world, caller):
    synthetic_world = account_world(synthetic_world, caller)
    state = account(synthetic_world)
    session = state["sessions"].get(session_id) if state is not None else None
    if session is None:
        return result("REJECTED", error="Payment session unavailable")
    if action == "CANCEL" and session["status"] != "APPLIED":
        session["status"] = "CANCELLED"
        return result("CANCELLED", session)
    if action != "COMMIT":
        return result("REJECTED", error="Unsupported action or already applied")
    if session["status"] == "APPLIED":
        return result("APPLIED", session)
    if session["status"] != "CAPTURED":
        return result("REJECTED", error="Session has not captured a payment method")
    if session["purpose"] == "PAY_AND_RESTART":
        invoice = synthetic_world["invoices"].get(session["invoice_id"])
        if (not invoice or invoice["status"] != "OPEN"
                or amount_due(synthetic_world, invoice) != session["amount_to_collect"]
                or invoice["currency"] != session["currency"]
                or synthetic_world["subscription"]["pending_change"]):
            return result("REJECTED", error="Billing state changed; cancel the session and review current state")
        transaction_id = next_billing_id(synthetic_world, "transactions", "txn")
        synthetic_world["transactions"][transaction_id] = {
            "amount": session["amount_to_collect"], "currency": invoice["currency"],
            "date": now(synthetic_world).date().isoformat(),
            "status": "COMPLETED", "category": "SUBSCRIPTION", "invoice_id": session["invoice_id"],
        }
        apply_credit(synthetic_world, invoice)
        invoice["status"] = "PAID"
        synthetic_world["subscription"]["status"] = "ACTIVE"
        session["transaction_id"] = transaction_id
    state["method"] = deepcopy(session["method"])
    session["status"] = "APPLIED"
    record_operation(synthetic_world, f"payment_{session['purpose'].lower()}", session_id)
    if state.pop("lose_commit_ack_once", False):
        return result("UNKNOWN", error="Payment response interrupted; read the session to establish the outcome")
    return result("APPLIED", session)
