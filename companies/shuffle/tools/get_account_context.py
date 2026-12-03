"""Read safe account and intended-profile context for an authenticated session.

Call this before profile-specific guidance; an error leaves account facts unknown. Language,
region, notifications, and content_filter are account-level settings shared by every profile.
The saved-content list, watch queue, hidden recommendations, and shuffle state describe the
active profile's library and playback preferences."""

from typing import Any

from .caller import Caller
from .lib import World, account_world, region_settings

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {},
    "required": [],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
    "email": {"type": "string"},
    "email_settings": {
        "additionalProperties": False,
        "properties": {
            "address": {"type": "string"},
            "claim_links": {
                "items": {
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string"},
                        "kind": {"type": "string"},
                        "sent_to": {"type": "string"},
                        "status": {"type": "string"},
                    },
                    "required": ["id", "kind", "sent_to", "status"],
                    "type": "object",
                },
                "type": "array",
            },
            "verified": {"type": "boolean"},
        },
        "required": ["address", "verified", "claim_links"],
        "type": "object",
    },
    "region_changes_left": {"type": "integer"},
    "region_settings": {
        "additionalProperties": False,
        "properties": {
            "linked_balance": {
                "additionalProperties": False,
                "properties": {
                    "currency": {"type": "string"},
                    "type": {"type": "string"},
                },
                "required": ["type", "currency"],
                "type": ["object", "null"],
            },
            "region": {"type": "string"},
            "storefront_currency": {"type": "string"},
        },
        "required": ["region", "storefront_currency", "linked_balance"],
        "type": "object",
    },
    "region_window_resets_on": {"type": "string"},

        "household_role": {"type": ["string", "null"]},
        "authenticated": {
            "type": "boolean",
        },
        "content_filter": {
            "type": [
                "string",
                "null",
            ],
        },
        "saved_content_ids": {
            "items": {
                "type": "string",
            },
            "type": [
                "array",
                "null",
            ],
        },
        "queue_content_ids": {
            "items": {
                "type": "string",
            },
            "type": [
                "array",
                "null",
            ],
        },
        "hidden_recommendation_ids": {
            "items": {
                "type": "string",
            },
            "type": [
                "array",
                "null",
            ],
        },
        "shuffle_state": {
            "type": [
                "string",
                "null",
            ],
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "language": {
            "type": [
                "string",
                "null",
            ],
        },
        "notifications": {
            "type": [
                "string",
                "null",
            ],
        },
        "profile_id": {
            "type": [
                "string",
                "null",
            ],
        },
        "profile_label": {
            "type": [
                "string",
                "null",
            ],
        },
        "recovery_channel_available": {
            "type": "boolean",
        },
        "recovery_step": {
            "type": [
                "string",
                "null",
            ],
        },
        "region": {
            "type": [
                "string",
                "null",
            ],
        },
        "security_hold": {
            "type": "boolean",
        },
    },
    "required": [
        "authenticated",
        "profile_id",
        "profile_label",
        "region",
        "language",
        "recovery_channel_available",
        "saved_content_ids",
        "queue_content_ids",
        "hidden_recommendation_ids",
        "shuffle_state",
        "security_hold",
        "error",
    ],
    "type": "object",
}

def get_account_context(*, synthetic_world: World, caller: Caller) -> dict[str, Any]:
    synthetic_world = account_world(synthetic_world, caller)
    account = synthetic_world["account"]
    profile = synthetic_world["profiles"][account["active_profile_id"]]
    result = {
        "authenticated": account["authenticated"],
        "profile_id": account["active_profile_id"],
        "profile_label": profile["label"],
        "region": account["region"],
        "language": account["language"],
        "notifications": account["notifications"],
        "content_filter": account["content_filter"],
        "saved_content_ids": list(profile["content_preferences"]),
        "queue_content_ids": list(profile["queue"]),
        "hidden_recommendation_ids": list(profile["hidden_recommendations"]),
        "shuffle_state": profile["shuffle_state"],
        "recovery_channel_available": account["recovery_channel_available"],
        "recovery_step": account["recovery_step"],
        "security_hold": account["security_hold"],
        "error": None,
    }
    for key in ("email", "email_settings", "region_changes_left", "region_window_resets_on"):
        result[key] = account[key]
    result["region_settings"] = region_settings(synthetic_world)
    result["household_role"] = synthetic_world["household"]["role"]
    return result
