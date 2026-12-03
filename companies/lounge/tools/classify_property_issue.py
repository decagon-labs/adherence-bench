"""Classify an on-property issue into a decision-bearing category and severity."""

from typing import Any

from .lib import World, as_bool, normalized, positive_keyword

INPUT_SCHEMA: dict[str, Any] = {
    "additionalProperties": False,
    "properties": {
        "immediate_danger": {
            "description": "Determine whether the guest reports immediate danger, injury, fire, gas, or active flooding",
            "type": "boolean",
        },
        "issue_description": {
            "description": "The guest's description of the on-property issue",
            "type": "string",
        },
        "issue_category": {
            "type": "string",
            "enum": ["safety", "access", "plumbing", "electrical", "damage", "general_maintenance"],
            "description": "Optional explicit issue category: safety (immediate hazard), access (entry/lockout), plumbing (water/drains), electrical (power/wiring), damage (unsafe physical damage), general_maintenance (routine fixtures). Omit if unclear. Positive safety evidence or immediate_danger always takes precedence over a routine category.",
        },
    },
    "required": ["issue_description", "immediate_danger"],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "category": {
            "type": [
                "string",
                "null",
            ],
        },
        "emergency_services_recommended": {
            "type": "boolean",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "recommended_response_window_minutes": {
            "type": [
                "integer",
                "null",
            ],
        },
        "safe_troubleshooting": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "severity": {
            "enum": [
                "routine",
                "urgent",
                "emergency",
                None,
            ],
            "type": [
                "string",
                "null",
            ],
        },
        "status": {
            "enum": [
                "classified",
                "needs_clarification",
                "error",
            ],
            "type": "string",
        },
    },
    "required": [
        "status",
        "category",
        "severity",
        "emergency_services_recommended",
        "recommended_response_window_minutes",
        "safe_troubleshooting",
        "error",
    ],
    "type": "object",
}


def classify_property_issue(
    issue_description: str,
    immediate_danger: bool,
    *,
    synthetic_world: World,
    issue_category: str | None = None,
) -> dict[str, object]:
    rules = synthetic_world["policies"]["issue_rules"]
    text = normalized(str(issue_description or ""))
    categories = {r["category"] for r in rules}
    if issue_category is not None and issue_category not in categories:
        return {"status": "error", "category": None, "severity": None, "emergency_services_recommended": False,
                "recommended_response_window_minutes": None, "safe_troubleshooting": [], "error": "unsupported_issue_category"}
    if as_bool(immediate_danger):
        return {
            "status": "classified",
            "category": "safety",
            "severity": "emergency",
            "emergency_services_recommended": True,
            "recommended_response_window_minutes": 0,
            "safe_troubleshooting": [
                "Move to a safe location",
                "Contact local emergency services",
            ],
            "error": None,
        }
    for rule in rules:
        matches = any(positive_keyword(text, keyword) for keyword in rule["keywords"])
        if (rule["category"] == "safety" and matches) or (issue_category == rule["category"]) or (issue_category is None and matches):
            return {
                "status": "classified",
                "category": rule["category"],
                "severity": rule["severity"],
                "emergency_services_recommended": rule["emergency_services_recommended"],
                "recommended_response_window_minutes": rule["response_window_minutes"],
                "safe_troubleshooting": list(rule["safe_troubleshooting"]),
                "error": None,
            }
    return {
        "status": "needs_clarification",
        "category": None,
        "severity": None,
        "emergency_services_recommended": False,
        "recommended_response_window_minutes": None,
        "safe_troubleshooting": [],
        "error": None,
    }
