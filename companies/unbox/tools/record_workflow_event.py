"""Record one typed workflow event and return how many of each have been recorded in this conversation. Use it only where a policy explicitly needs durable multi-turn recovery state; thresholds and business decisions remain in the policy."""

from .lib import World

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "event_type": {
            "description": "lookup_failure = lookup failed; verification_failure = identity verification failed; mutation_failure = write failed; customer_pushback = customer challenges the outcome.",
            "enum": [
                "lookup_failure",
                "verification_failure",
                "mutation_failure",
                "customer_pushback",
            ],
            "type": "string",
        },
    },
    "required": [
        "event_type",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "customer_pushback_count": {
            "type": "integer",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "lookup_failure_count": {
            "type": "integer",
        },
        "mutation_failure_count": {
            "type": "integer",
        },
        "recorded_event": {
            "enum": [
                "lookup_failure",
                "verification_failure",
                "mutation_failure",
                "customer_pushback",
                None,
            ],
            "type": [
                "string",
                "null",
            ],
        },
        "verification_failure_count": {
            "type": "integer",
        },
    },
    "required": [
        "recorded_event",
        "lookup_failure_count",
        "verification_failure_count",
        "mutation_failure_count",
        "customer_pushback_count",
        "error",
    ],
    "type": "object",
}

_COUNT_KEYS = {
    "lookup_failure": "lookup_failure_count",
    "verification_failure": "verification_failure_count",
    "mutation_failure": "mutation_failure_count",
    "customer_pushback": "customer_pushback_count",
}


def record_workflow_event(event_type: str, *, synthetic_world: World):
    requested_event = event_type if isinstance(event_type, str) else ""
    event_type = requested_event
    state = synthetic_world["workflow_events"]
    counts = {output_key: int(state.get(output_key) or 0) for output_key in _COUNT_KEYS.values()}
    output_key = _COUNT_KEYS.get(event_type)
    if output_key is not None:
        counts[output_key] += 1
        state[output_key] = counts[output_key]


    return {
        "recorded_event": requested_event if event_type in _COUNT_KEYS else None,
        **counts,
        "error": None if event_type in _COUNT_KEYS else "unsupported_event_type",
    }
