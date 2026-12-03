"""Gemini generateContent adapter for the CX agent."""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING, Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from uuid import uuid4

from adherence_bench.llm_config import GEMINI_KEY_VAR, LLMError, OPEN_COMPAT_MAX_TOKENS, _api_key

if TYPE_CHECKING:
    from adherence_bench.llm import ChatClient

SDK_ERROR = (URLError, TimeoutError)
CONTENT_KEY = "_gemini_parts"


def complete(
    chat: ChatClient,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    tool_choice: str | None,
) -> dict[str, Any]:
    model = quote(chat.model.split("/", 1)[1], safe="")
    system, contents = _to_contents(messages)
    if chat.trial_cache_scope:
        system.insert(0, {"text": f"cache-scope: {chat.trial_cache_scope}"})
    generation: dict[str, Any] = {"maxOutputTokens": OPEN_COMPAT_MAX_TOKENS}
    if chat.reasoning_effort is not None:
        level = chat.reasoning_effort.upper()
        if level not in ("MINIMAL", "LOW", "MEDIUM", "HIGH"):
            raise LLMError(f"Gemini does not support the requested thinking level: {level}")
        generation["thinkingConfig"] = {"thinkingLevel": level}
    if chat.temperature is not None:
        generation["temperature"] = chat.temperature
    if chat.top_p is not None:
        generation["topP"] = chat.top_p
    payload: dict[str, Any] = {"contents": contents, "generationConfig": generation}
    if system:
        payload["systemInstruction"] = {"parts": system}
    if tools:
        payload["tools"] = [{"functionDeclarations": [
            {"name": f["name"], "description": f.get("description", ""),
             "parametersJsonSchema": f.get("parameters") or {"type": "object"}}
            for f in (tool["function"] for tool in tools)
        ]}]
        payload["toolConfig"] = {"functionCallingConfig": {
            "mode": {None: "AUTO", "auto": "AUTO", "required": "ANY", "none": "NONE"}[tool_choice],
        }}
    request = Request(f"{chat.endpoint}/models/{model}:generateContent",
                      data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "x-goog-api-key": _api_key(GEMINI_KEY_VAR)})
    response = _send(request, chat.timeout, chat.max_retries)
    usage = response.get("usageMetadata") or {}
    visible = usage.get("candidatesTokenCount")
    thinking = usage.get("thoughtsTokenCount")
    chat.record_response(
        response.get("modelVersion"),
        input_tokens=usage.get("promptTokenCount"),
        output_tokens=(visible or 0) + (thinking or 0) if visible is not None or thinking is not None else None,
        cached_input_tokens=usage.get("cachedContentTokenCount", 0) if usage else None,
        reasoning_tokens=thinking,
    )
    candidates = response.get("candidates") or []
    if not candidates:
        raise LLMError("Gemini returned no candidates")
    parts = candidates[0].get("content", {}).get("parts", [])
    out: dict[str, Any] = {"role": "assistant", CONTENT_KEY: parts, "content": "".join(
        part.get("text", "") for part in parts if not part.get("thought")
    )}
    calls = [
        {"id": call.get("id") or f"gemini-{uuid4().hex}", "type": "function",
         "function": {"name": call["name"], "arguments": json.dumps(call.get("args") or {})}}
        for call in (part["functionCall"] for part in parts if "functionCall" in part)
    ]
    if calls:
        out["tool_calls"] = calls
    return out


def _send(request: Request, timeout: float, max_retries: int) -> dict[str, Any]:
    for attempt in range(max_retries + 1):
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            try:
                detail = json.load(exc).get("error", {}).get("message", "")
            except (ValueError, AttributeError):
                detail = ""
            if attempt == max_retries or exc.code not in (408, 429, 500, 502, 503, 504):
                raise LLMError(f"Gemini HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError):
            if attempt == max_retries:
                raise
        time.sleep(min(2 ** attempt, 8))
    raise AssertionError("unreachable")


def _to_contents(messages: list[dict[str, Any]]) -> tuple[list[dict], list[dict]]:
    system, contents = [], []
    calls_by_id: dict[str, tuple[str, str | None]] = {}
    for message in messages:
        role = message["role"]
        if role == "system":
            system.append({"text": message["content"]})
        elif role == "assistant":
            parts = message.get(CONTENT_KEY)
            if parts is None:
                parts = [{"text": message["content"]}] if message.get("content") else []
            calls = message.get("tool_calls") or []
            native_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            for index, call in enumerate(calls):
                name = call["function"]["name"]
                native = native_calls[index] if index < len(native_calls) else None
                if native is None:
                    native = {"name": name, "args": json.loads(call["function"]["arguments"])}
                    parts = [*parts, {"functionCall": native}]
                calls_by_id[call["id"]] = (name, native.get("id"))
            if parts:
                contents.append({"role": "model", "parts": parts})
        elif role == "tool":
            name, call_id = calls_by_id[message["tool_call_id"]]
            try:
                value = json.loads(message["content"])
            except (ValueError, TypeError):
                value = message["content"]
            fn_response = {"name": name, "response": value if isinstance(value, dict) else {"output": value}}
            if call_id:
                fn_response["id"] = call_id
            part = {"functionResponse": fn_response}
            if contents and contents[-1]["role"] == "user" and "functionResponse" in contents[-1]["parts"][-1]:
                contents[-1]["parts"].append(part)
            else:
                contents.append({"role": "user", "parts": [part]})
        elif role == "user":
            contents.append({"role": "user", "parts": [{"text": message["content"]}]})
    return system, contents
