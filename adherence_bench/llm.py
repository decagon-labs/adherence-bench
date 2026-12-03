"""Chat client over the OpenAI, Anthropic and Gemini APIs.

The agent and customer simulator use OpenAI chat-format messages with `tool_calls`
and `role: "tool"` results. OpenAI requests use the Responses API, retaining
replayable output items in private assistant-message metadata; Anthropic requests
use the Messages API. The rest of the environment does not depend on the provider.
Provider modules load only on the first call that needs them.

Configuration (environment variables):
  OPENAI_API_KEY      OpenAI key
  OPENAI_BASE_URL     optional OpenAI-compatible endpoint (default api.openai.com)
  ANTHROPIC_API_KEY   Anthropic key
  TOGETHER_API_KEY    Together key, for `together/...` models
  BASETEN_API_KEY     Baseten key, for `baseten/...` models
  GEMINI_API_KEY      Gemini API key, for `gemini/...` models
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from adherence_bench.llm_config import LLMError, base_url


def is_anthropic_model(model: str) -> bool:
    return model.lower().startswith("claude")


@dataclass
class ChatClient:
    model: str
    temperature: float | None = None
    top_p: float | None = None
    reasoning_effort: str | None = None
    timeout: float = 180.0
    max_retries: int = 3
    usage: dict[str, int] = field(
        default_factory=lambda: {"prompt": 0, "completion": 0, "calls": 0}
    )
    response_model: str | None = None
    call_log: list[dict[str, Any]] = field(default_factory=list)
    trial_cache_scope: str | None = None
    _call_tokens: dict[str, Any] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.reasoning_effort is None and self.model == "gpt-6-luna":
            self.reasoning_effort = "none"

    @property
    def provider(self) -> str:
        if self.model.startswith("together/"):
            return "together"
        if self.model.startswith("baseten/"):
            return "baseten"
        if self.model.startswith("gemini/"):
            return "gemini"
        return "anthropic" if is_anthropic_model(self.model) else "openai"

    @property
    def endpoint(self) -> str | None:
        return base_url(self.provider)

    def settings(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "response_model": self.response_model,
            "endpoint": self.endpoint,
            "reasoning_effort": self.reasoning_effort,
            "temperature": self.temperature,
            "top_p": self.top_p,
        }

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = None,
    ) -> dict[str, Any]:
        """Return the assistant message (OpenAI format) for one completion."""
        started_at = datetime.now(timezone.utc).isoformat()
        started = time.monotonic()
        provider = self.provider
        model = self.model
        self.response_model = None
        self._call_tokens = {
            "input_tokens": None,
            "total_input_tokens": None,
            "output_tokens": None,
            "cached_input_tokens": None,
            "cache_creation_input_tokens": None,
            "reasoning_tokens": None,
        }
        error = None
        try:
            if provider == "anthropic":
                from adherence_bench import llm_anthropic as backend
            elif provider == "gemini":
                from adherence_bench import llm_gemini as backend
            else:
                from adherence_bench import llm_openai as backend
            try:
                return backend.complete(self, messages, tools, tool_choice)
            except backend.SDK_ERROR as exc:
                raise LLMError(f"{self.model}: {exc}") from exc
        except Exception as exc:
            error = exc
            raise
        finally:
            record = {
                "index": len(self.call_log) + 1,
                "provider": provider,
                "model": model,
                "response_model": self.response_model,
                "started_at": started_at,
                "latency_s": time.monotonic() - started,
                "status": "error" if error is not None else "ok",
                "prompt_cache": "trial" if self.trial_cache_scope else None,
                **self._call_tokens,
            }
            if error is not None:
                record["error"] = (
                    type(error).__name__ if self.trial_cache_scope else f"{type(error).__name__}: {error}"[:500]
                )
            self.call_log.append(record)

    def record_response(self, model: str | None, **tokens: int | None) -> None:
        """Record the model and token counts a provider reported for the current call."""
        self.response_model = model
        total_input = tokens.get("input_tokens")
        if total_input is not None and self.provider == "anthropic":
            # Anthropic reports cache reads and writes outside its input_tokens count.
            total_input += (tokens.get("cached_input_tokens") or 0) + (tokens.get("cache_creation_input_tokens") or 0)
        self._call_tokens.update(tokens, total_input_tokens=total_input)
        self.usage["prompt"] += tokens.get("input_tokens") or 0
        self.usage["completion"] += tokens.get("output_tokens") or 0
        self.usage["calls"] += 1
