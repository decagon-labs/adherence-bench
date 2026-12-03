"""Preview skipping the selected existing lines on the next subscription shipment. This tool does not determine policy eligibility."""

from typing import Any

from .get_subscription import find_subscription
from .lib import World, parse_labels, stable_reference

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "subscription_id": {"description": "Provide the public subscription ID", "type": "string"},
        "line_labels": {
            "description": "Provide the exact existing line labels to skip as a comma-separated list.",
            "type": "string",
        },
    },
    "required": ["subscription_id", "line_labels"],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "customer_summary": {"type": "string"},
        "error": {"type": ["string", "null"]},
        "preview_token": {"type": "string"},
        "selected_lines": {"items": {"type": "string"}, "type": "array"},
        "subscription_id": {"type": ["string", "null"]},
    },
    "required": ["preview_token", "subscription_id", "selected_lines", "customer_summary", "error"],
    "type": "object",
}


def preview_subscription_skip(subscription_id: str, line_labels: str, *, synthetic_world: World) -> dict[str, Any]:
    found = find_subscription(synthetic_world, subscription_id)
    if found is None:
        return _invalid((subscription_id or "").strip() or None, [], "subscription_not_found")
    key, subscription = found
    requested = [label for label in parse_labels(line_labels) if label]
    by_label = {line["line_label"].casefold(): line["line_label"] for line in subscription["lines"]}
    selected = list(dict.fromkeys(by_label[label.casefold()] for label in requested if label.casefold() in by_label))
    if not requested or len(selected) != len({label.casefold() for label in requested}):
        return _invalid(key, selected, "subscription_lines_not_found")
    return {
        "preview_token": stable_reference("PREVIEW-SUBSCRIPTION-SKIP", key, *selected),
        "subscription_id": key,
        "selected_lines": selected,
        "customer_summary": f"Skip {', '.join(selected)} from the {subscription['next_ship_date']} shipment.",
        "error": None,
    }


def _invalid(subscription_id: str | None, selected: list[str], error: str) -> dict[str, Any]:
    return {
        "preview_token": "PREVIEW-SUBSCRIPTION-SKIP-INVALID",
        "subscription_id": subscription_id,
        "selected_lines": selected,
        "customer_summary": "No subscription skip was previewed.",
        "error": error,
    }
