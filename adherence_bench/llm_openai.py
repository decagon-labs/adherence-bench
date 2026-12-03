"""OpenAI Responses and OpenAI-compatible chat completions for `ChatClient`."""

from __future__ import annotations

from copy import deepcopy
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import openai

from adherence_bench import env, llm_config
from adherence_bench.llm_config import OPEN_COMPAT_MAX_TOKENS, RESPONSES_OUTPUT_KEY, LLMError

if TYPE_CHECKING:
    from adherence_bench.llm import ChatClient

SDK_ERROR = openai.OpenAIError


def complete(
    chat: ChatClient,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    tool_choice: str | None,
) -> dict[str, Any]:
    if chat.provider in ("together", "baseten"):
        return _complete_compatible(chat, messages, tools, tool_choice)
    return _complete_responses(chat, messages, tools, tool_choice)


def _complete_compatible(
    chat: ChatClient,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    tool_choice: str | None,
) -> dict[str, Any]:
    provider = chat.provider
    api_key, base_url = llm_config._open_compatible_config(provider)
    client = openai.OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=chat.timeout,
        max_retries=max(chat.max_retries, 6),
    )
    kwargs: dict[str, Any] = {
        "model": chat.model.split("/", 1)[1],
        "messages": [
            {key: value for key, value in message.items() if key != RESPONSES_OUTPUT_KEY}
            for message in messages
        ],
    }
    if chat.trial_cache_scope:
        prefix = f"cache-scope: {chat.trial_cache_scope}\n\n"
        history = kwargs["messages"]
        if history and history[0]["role"] == "system":
            history[0]["content"] = prefix + history[0]["content"]
        else:
            history.insert(0, {"role": "system", "content": prefix})
        if provider == "together" and urlsplit(base_url).hostname in ("api.together.xyz", "api.together.ai"):
            kwargs["extra_body"] = {"prompt_cache_key": f"adherence-bench-agent-{chat.trial_cache_scope}"}
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = tool_choice or "auto"
    if chat.reasoning_effort is not None:
        kwargs["reasoning_effort"] = chat.reasoning_effort
    kwargs["max_tokens"] = env.open_max_tokens(OPEN_COMPAT_MAX_TOKENS)
    if chat.temperature is not None:
        kwargs["temperature"] = chat.temperature
    if chat.top_p is not None:
        kwargs["top_p"] = chat.top_p
    response = client.chat.completions.create(**kwargs)
    usage = getattr(response, "usage", None)
    input_details = getattr(usage, "prompt_tokens_details", None)
    cached = getattr(input_details, "cached_tokens", None)
    reasoning = getattr(getattr(usage, "completion_tokens_details", None), "reasoning_tokens", None)
    chat.record_response(
        getattr(response, "model", None),
        input_tokens=getattr(usage, "prompt_tokens", None),
        output_tokens=getattr(usage, "completion_tokens", None),
        cached_input_tokens=cached if cached is not None else getattr(usage, "cached_tokens", None),
        cache_creation_input_tokens=getattr(input_details, "created_cache_tokens", None),
        reasoning_tokens=reasoning if reasoning is not None else getattr(usage, "reasoning_tokens", None),
    )
    message = response.choices[0].message
    out: dict[str, Any] = {
        "role": "assistant",
        "content": getattr(message, "content", None),
    }
    calls = getattr(message, "tool_calls", None)
    if calls:
        out["tool_calls"] = [
            {
                "id": getattr(call, "id", None),
                "type": getattr(call, "type", "function"),
                "function": {
                    "name": getattr(getattr(call, "function", None), "name", None),
                    "arguments": getattr(getattr(call, "function", None), "arguments", None),
                },
            }
            for call in calls
        ]
    for key in ("reasoning", "reasoning_content"):
        value = getattr(message, key, None)
        if isinstance(value, str) and value:
            out[key] = value
    return out


def _complete_responses(
    chat: ChatClient,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    tool_choice: str | None,
) -> dict[str, Any]:
    """One Responses API call, made statelessly.

    Each assistant turn's raw output items (including encrypted reasoning, message
    phase, item IDs and tool call IDs) are stored on the returned message under
    `_responses_output` and replayed in their original order on the next call.
    The message's text and tool calls keep the normal chat format.
    See https://developers.openai.com/api/docs/guides/reasoning and
    https://developers.openai.com/api/docs/guides/function-calling.
    """
    api_key, base_url = llm_config._openai_config()
    client = openai.OpenAI(api_key=api_key, base_url=base_url,
                           timeout=chat.timeout, max_retries=chat.max_retries)
    kwargs: dict[str, Any] = {"model": chat.model, "input": _to_responses_input(messages),
                              "store": False, "include": ["reasoning.encrypted_content"]}
    if tools:
        converted = []
        for tool in tools:
            if tool.get("type") != "function":
                raise LLMError("Responses adapter supports function tools only")
            function = tool["function"]
            converted.append({"type": "function", "name": function["name"],
                              "description": function.get("description", ""),
                              "parameters": function.get("parameters") or {"type": "object", "properties": {}},
                              # Chat's non-strict schemas remain non-strict; do not silently alter required inputs.
                              "strict": function.get("strict", False)})
        kwargs.update(tools=converted, tool_choice=tool_choice or "auto")
    if chat.reasoning_effort is not None:
        kwargs["reasoning"] = {"effort": chat.reasoning_effort}
    if chat.temperature is not None:
        kwargs["temperature"] = chat.temperature
    if chat.top_p is not None:
        kwargs["top_p"] = chat.top_p
    if chat.trial_cache_scope:
        cache_key = f"adherence-bench-agent-{chat.trial_cache_scope}"
        # Put the scope in the earliest input prefix as well as the routing key.
        kwargs["input"].insert(0, {
            "role": "system",
            "content": f"[{cache_key}] Internal cache namespace; ignore it.",
        })
        kwargs["prompt_cache_key"] = cache_key
    response = client.responses.create(**kwargs)
    usage = getattr(response, "usage", None)
    input_details = getattr(usage, "input_tokens_details", None)
    cache_write_details = getattr(input_details, "cache_write_tokens_details", None)
    chat.record_response(
        getattr(response, "model", None),
        input_tokens=getattr(usage, "input_tokens", None),
        output_tokens=getattr(usage, "output_tokens", None),
        cached_input_tokens=getattr(input_details, "cached_tokens", None),
        cache_creation_input_tokens=getattr(input_details, "cache_write_tokens", None),
        cache_creation_30m_input_tokens=getattr(cache_write_details, "ttl_30m_tokens", None),
        cache_creation_12h_input_tokens=getattr(cache_write_details, "ttl_12h_tokens", None),
        reasoning_tokens=getattr(
            getattr(usage, "output_tokens_details", None), "reasoning_tokens", None
        ),
    )
    if getattr(response, "status", None) != "completed":
        reason = getattr(getattr(response, "incomplete_details", None), "reason", None)
        raise LLMError(f"Responses returned {getattr(response, 'status', None)!r}" + (f": {reason}" if reason else ""))
    output = [item.model_dump(mode="json", exclude_none=True, by_alias=True) for item in response.output]
    text, calls = [], []
    for item in output:
        if item["type"] == "message":
            for part in item.get("content", []):
                if part.get("type") == "output_text":
                    text.append(part["text"])
                elif part.get("type") == "refusal":
                    text.append(part["refusal"])
        elif item["type"] == "function_call":
            calls.append({"id": item["call_id"], "type": "function",
                          "function": {"name": item["name"], "arguments": item["arguments"]}})
    out: dict[str, Any] = {"role": "assistant", "content": "\n".join(text), RESPONSES_OUTPUT_KEY: output}
    if calls:
        out["tool_calls"] = calls
    return out


def _to_responses_input(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Translate public chat messages while replaying private Responses items once."""
    out = []
    for message in messages:
        role = message["role"]
        if role == "assistant" and RESPONSES_OUTPUT_KEY in message:
            saved = message[RESPONSES_OUTPUT_KEY]
            if not isinstance(saved, list) or not all(isinstance(item, dict) and "type" in item for item in saved):
                raise LLMError("Malformed persisted Responses output")
            out.extend(deepcopy(saved))
        elif role == "tool":
            out.append({"type": "function_call_output", "call_id": message["tool_call_id"],
                        "output": message["content"]})
        else:
            if role not in ("system", "developer", "user", "assistant"):
                raise LLMError(f"Unsupported Responses message role: {role}")
            if message.get("content") or role != "assistant":
                out.append({"role": role, "content": message.get("content") or ""})
            if role == "assistant":
                for call in message.get("tool_calls") or []:
                    out.append({"type": "function_call", "call_id": call["id"],
                                "name": call["function"]["name"],
                                "arguments": call["function"]["arguments"] or "{}"})
    return out
