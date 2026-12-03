"""Keys, endpoints and limits shared by the model client and its providers."""

from __future__ import annotations

import os

OPENAI_KEY_VAR = "OPENAI_API_KEY"
ANTHROPIC_KEY_VAR = "ANTHROPIC_API_KEY"
TOGETHER_KEY_VAR = "TOGETHER_API_KEY"
BASETEN_KEY_VAR = "BASETEN_API_KEY"
GEMINI_KEY_VAR = "GEMINI_API_KEY"
ANTHROPIC_MAX_TOKENS = 16000
OPEN_COMPAT_MAX_TOKENS = 32768
RESPONSES_OUTPUT_KEY = "_responses_output"
ANTHROPIC_CONTENT_KEY = "_anthropic_content"
OPENAI_BASE_URL = "https://api.openai.com/v1"
TOGETHER_BASE_URL = "https://api.together.xyz/v1"
BASETEN_BASE_URL = "https://inference.baseten.co/v1"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class ModelError(RuntimeError):
    """A model call failed."""


class LLMError(ModelError):
    pass


def base_url(provider: str) -> str | None:
    """The endpoint a provider's requests go to; None is the Anthropic SDK's default."""
    if provider == "together":
        return os.environ.get("TOGETHER_BASE_URL") or TOGETHER_BASE_URL
    if provider == "baseten":
        return os.environ.get("BASETEN_BASE_URL") or BASETEN_BASE_URL
    if provider == "anthropic":
        return os.environ.get("ANTHROPIC_BASE_URL")
    if provider == "gemini":
        return GEMINI_BASE_URL
    return os.environ.get("OPENAI_BASE_URL") or OPENAI_BASE_URL


def _api_key(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise LLMError(f"No API key found; set {name}.")
    return value


def _openai_config() -> tuple[str, str | None]:
    return _api_key(OPENAI_KEY_VAR), base_url("openai")


def _open_compatible_config(provider: str) -> tuple[str, str]:
    if provider == "together":
        name = TOGETHER_KEY_VAR
    elif provider == "baseten":
        name = BASETEN_KEY_VAR
    else:
        raise ValueError(f"Unsupported OpenAI-compatible provider: {provider}")
    return _api_key(name), base_url(provider)
