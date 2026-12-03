"""Anthropic Messages API for `ChatClient`."""

from __future__ import annotations

import json
from copy import deepcopy
from typing import TYPE_CHECKING, Any

import anthropic

from adherence_bench import llm_config
from adherence_bench.llm_config import (
    ANTHROPIC_CONTENT_KEY,
    ANTHROPIC_KEY_VAR,
    ANTHROPIC_MAX_TOKENS,
    LLMError,
)

if TYPE_CHECKING:
    from adherence_bench.llm import ChatClient

SDK_ERROR = anthropic.AnthropicError


def complete(
    chat: ChatClient,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    tool_choice: str | None,
) -> dict[str, Any]:
    structured_tool = None
    if tool_choice == "required":
        if len(tools or []) != 1:
            raise ValueError("Anthropic structured output requires exactly one tool")
        structured_tool = tools[0]
        parameters = structured_tool["function"].get("parameters")
        if not isinstance(parameters, dict):
            raise ValueError("Anthropic structured output requires an object parameters schema")
        schema = deepcopy(parameters)
        _require_closed_objects(schema)
    client = anthropic.Anthropic(
        api_key=llm_config._api_key(ANTHROPIC_KEY_VAR),
        timeout=chat.timeout,
        max_retries=chat.max_retries,
    )
    system, converted = _to_anthropic_messages(messages)
    kwargs: dict[str, Any] = {
        "model": chat.model,
        "max_tokens": ANTHROPIC_MAX_TOKENS,
        "messages": converted,
    }
    if system:
        kwargs["system"] = system
    if chat.trial_cache_scope:
        # The automatic breakpoint comes after this scope and follows the growing conversation.
        kwargs["system"] = [{"type": "text", "text": f"cache-scope: {chat.trial_cache_scope}"}]
        if system:
            kwargs["system"].append({"type": "text", "text": system})
        kwargs["cache_control"] = {"type": "ephemeral"}
    if tools and tool_choice != "required":
        kwargs["tools"] = [
            {
                "name": tool["function"]["name"],
                "description": tool["function"].get("description", ""),
                "input_schema": tool["function"].get("parameters")
                or {"type": "object", "properties": {}},
            }
            for tool in tools
        ]
    if chat.reasoning_effort not in (None, "none"):
        kwargs["thinking"] = {"type": "adaptive"}
        kwargs["output_config"] = {"effort": chat.reasoning_effort}
    if structured_tool is not None:
        kwargs.setdefault("output_config", {})["format"] = {
            "type": "json_schema",
            "schema": schema,
        }
    if chat.temperature is not None:
        kwargs["temperature"] = chat.temperature
    if chat.top_p is not None:
        kwargs["top_p"] = chat.top_p
    response = client.messages.create(**kwargs)
    usage = getattr(response, "usage", None)
    cache_creation = getattr(usage, "cache_creation", None)
    # Anthropic input_tokens excludes cache reads and writes.
    chat.record_response(
        getattr(response, "model", None),
        input_tokens=getattr(usage, "input_tokens", None),
        output_tokens=getattr(usage, "output_tokens", None),
        cached_input_tokens=getattr(usage, "cache_read_input_tokens", None),
        cache_creation_input_tokens=getattr(usage, "cache_creation_input_tokens", None),
        cache_creation_5m_input_tokens=getattr(cache_creation, "ephemeral_5m_input_tokens", None),
        cache_creation_1h_input_tokens=getattr(cache_creation, "ephemeral_1h_input_tokens", None),
        reasoning_tokens=None,
    )
    if structured_tool is not None:
        if getattr(response, "stop_reason", None) == "max_tokens":
            raise LLMError("Anthropic structured output truncated at max_tokens")
        text_block = next(
            (
                block
                for block in (getattr(response, "content", None) or [])
                if (
                    block.get("type") if isinstance(block, dict)
                    else getattr(block, "type", None)
                ) == "text"
            ),
            None,
        )
        if text_block is None:
            raise LLMError("Anthropic structured output response contained no text block")
        text = text_block["text"] if isinstance(text_block, dict) else text_block.text
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_structured",
                    "type": "function",
                    "function": {
                        "name": structured_tool["function"]["name"],
                        "arguments": text,
                    },
                }
            ],
        }
    return _from_anthropic_response(response.content)


def _to_anthropic_messages(
    messages: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """OpenAI chat messages -> (system prompt, Anthropic messages).

    Assistant turns from this client replay their saved blocks, thinking included.
    Tool results become `tool_result` blocks inside a user message; consecutive
    results are merged into one message, as the Anthropic API requires.
    """
    system_parts: list[str] = []
    out: list[dict[str, Any]] = []
    for message in messages:
        role = message["role"]
        if role == "system":
            system_parts.append(message["content"])
        elif role == "user":
            out.append({"role": "user", "content": message["content"]})
        elif role == "assistant" and ANTHROPIC_CONTENT_KEY in message:
            out.append({"role": "assistant", "content": deepcopy(message[ANTHROPIC_CONTENT_KEY])})
        elif role == "assistant":
            blocks: list[dict[str, Any]] = []
            if message.get("content"):
                blocks.append({"type": "text", "text": message["content"]})
            for call in message.get("tool_calls") or []:
                try:
                    arguments = json.loads(call["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": call["id"],
                        "name": call["function"]["name"],
                        "input": arguments,
                    }
                )
            out.append({"role": "assistant", "content": blocks})
        elif role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": message["tool_call_id"],
                "content": message["content"],
            }
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
    return "\n\n".join(system_parts), out


def _from_anthropic_response(content: list[Any]) -> dict[str, Any]:
    """Anthropic content blocks -> one OpenAI-format assistant message."""
    text_parts: list[str] = []
    tool_calls: list[dict[str, Any]] = []
    for block in content:
        if block.type == "text":
            text_parts.append(block.text)
        elif block.type == "tool_use":
            tool_calls.append(
                {
                    "id": block.id,
                    "type": "function",
                    "function": {"name": block.name, "arguments": json.dumps(block.input)},
                }
            )
    message: dict[str, Any] = {
        "role": "assistant",
        "content": "\n".join(text_parts),
        ANTHROPIC_CONTENT_KEY: [block.model_dump(mode="json", exclude_none=True) for block in content],
    }
    if tool_calls:
        message["tool_calls"] = tool_calls
    return message


def _require_closed_objects(schema: dict[str, Any]) -> None:
    """Close every object in a JSON schema without changing the caller's schema."""
    def visit(value: Any) -> None:
        if isinstance(value, dict):
            if value.get("type") == "object":
                if "additionalProperties" in value and value["additionalProperties"] is not False:
                    raise ValueError("Anthropic structured output requires additionalProperties: false")
                value["additionalProperties"] = False
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(schema)
