"""Search Shuffle's catalog by a customer's stated content constraints.

Call this before recommending or selecting content; failures return an explicit error."""

from typing import Any

from .caller import Caller
from .lib import World, account_world, content_status, normalized, tokens
INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "content_type": {
            "description": "The requested content type, or NONE when it is unspecified.",
            "enum": [
                "movie",
                "series",
                "music",
                "podcast",
                "audiobook",
                "live",
                "NONE",
            ],
            "type": "string",
        },
        "query": {
            "description": "The title, creator, genre, mood, or topic the customer wants.",
            "type": "string",
        },
    },
    "required": [
        "query",
        "content_type",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "complete": {
            "type": "boolean",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "matches": {
            "items": {
                "additionalProperties": False,
                "properties": {
                    "availability": {
                        "type": "string",
                    },
                    "content_id": {
                        "type": "string",
                    },
                    "content_type": {
                        "type": "string",
                    },
                    "title": {
                        "type": "string",
                    },
                },
                "required": [
                    "content_id",
                    "title",
                    "content_type",
                    "availability",
                ],
                "type": "object",
            },
            "type": "array",
        },
    },
    "required": [
        "matches",
        "complete",
        "error",
    ],
    "type": "object",
}


def search_content_catalog(
    query: str,
    content_type: str,
    *,
    synthetic_world: World,
    caller: Caller,
) -> dict[str, Any]:
    synthetic_world = account_world(synthetic_world, caller)
    wanted_type = normalized(str(content_type or ""))
    words = tokens(str(query or ""))
    matches = [
        {
            "content_id": content_id,
            "title": content["title"],
            "content_type": content["content_type"],
            "availability": content_status(synthetic_world, content_id),
        }
        for content_id, content in synthetic_world["catalog"].items()
        if (wanted_type in ("", "none") or normalized(content["content_type"]) == wanted_type)
        and (not words or words & tokens(content["search_text"]) or words & tokens(content["title"]))
    ]
    return {"matches": matches, "complete": True, "error": None}
