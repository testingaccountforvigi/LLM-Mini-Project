"""Multi-provider LLM clients: Groq, OpenAI, Gemini, Claude, and any OpenAI-compatible custom endpoint."""
from __future__ import annotations

import logging
import time
from typing import Protocol
from urllib.parse import urlparse

import httpx

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


class LLMNotConfigured(LLMError):
    pass


class LLM(Protocol):
    def chat(self, messages: list[dict], *, json_mode: bool = False, max_tokens: int = 600) -> str: ...


# Edit these lists whenever providers release new models (users can also type any model name in the UI).
PROVIDERS: dict[str, dict] = {
    "groq": {"label": "Groq", "kind": "openai", "base_url": "https://api.groq.com/openai/v1",
             "models": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]},
    "openai": {"label": "OpenAI", "kind": "openai", "base_url": "https://api.openai.com/v1",
               "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"]},
    "gemini": {"label": "Google Gemini", "kind": "openai",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
               "models": ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]},
    "claude": {"label": "Anthropic Claude", "kind": "anthropic", "base_url": "https://api.anthropic.com/v1",
               "models": ["claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"]},
    "custom": {"label": "Custom (OpenAI-compatible)", "kind": "openai", "base_url": "", "models": []},
}


def _error_text(r: httpx.Response) -> str:
    try:
        j = r.json()
        j = j[0] if isinstance(j, list) and j else j
        e = j.get("error", j)
        return str(e.get("message", e)) if isinstance(e, dict) else str(e)
    except Exception:
        return r.text[:200]


def _post(url: str, headers: dict, body: dict, timeout: float, retries: int) -> dict:
    for attempt in range(retries + 1):
        try:
            r = httpx.post(url, json=body, headers=headers, timeout=timeout)
        except httpx.HTTPError as exc:
            raise LLMError(f"Could not reach the provider: {exc}") from exc
        if r.status_code == 429 and attempt < retries:
            wait = min(float(r.headers.get("retry-after", 6) or 6), 30)
            log.warning("Rate limited, retrying in %.0fs", wait)
            time.sleep(wait)
            continue
        if r.status_code != 200:
            raise LLMError(f"Provider error {r.status_code}: {_error_text(r)}")
        return r.json()
    raise LLMError("Rate limit persisted after retries.")


class OpenAICompatClient:
    """OpenAI, Groq, Gemini (OpenAI-compatible endpoint) and custom servers (Ollama, LM Studio, vLLM...)."""

    def __init__(self, base_url: str, api_key: str, model: str, provider: str = "custom",
                 timeout: float = 60.0, retries: int = 3):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.api_key, self.model, self.provider, self.timeout, self.retries = api_key, model, provider, timeout, retries

    def chat(self, messages, *, json_mode=False, max_tokens=600) -> str:
        reasoning = self.provider == "openai" and self.model.lower().startswith(("o1", "o3", "o4", "gpt-5"))
        body: dict = {"model": self.model, "messages": messages}
        if self.provider == "openai":
            body["max_completion_tokens"] = max_tokens * (4 if reasoning else 1)   # reasoning models spend hidden tokens
        else:
            body["max_tokens"] = max_tokens
        if not reasoning:
            body["temperature"] = 0
        if json_mode and self.provider != "custom":
            body["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        data = _post(self.url, headers, body, self.timeout, self.retries)
        try:
            return (data["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Unexpected response format from provider") from exc


class AnthropicClient:
    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str, model: str, timeout: float = 60.0, retries: int = 3):
        self.api_key, self.model, self.timeout, self.retries = api_key, model, timeout, retries

    def chat(self, messages, *, json_mode=False, max_tokens=600) -> str:
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        msgs = [dict(m) for m in messages if m["role"] != "system"]
        if json_mode:   # Claude has no JSON switch: ask in the prompt
            msgs[-1]["content"] += "\n\nRespond with ONLY valid JSON. No prose, no code fences."
        body: dict = {"model": self.model, "max_tokens": max_tokens, "messages": msgs}
        if system:
            body["system"] = system
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}
        data = _post(self.URL, headers, body, self.timeout, self.retries)
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()


def build_llm(provider: str, model: str = "", api_key: str = "", base_url: str = "", *,
              default_key: str = "", default_model: str = "") -> LLM:
    """Create a client for this request. Groq falls back to the server's .env key/model."""
    p = (provider or "groq").lower()
    if p not in PROVIDERS:
        raise ValueError(f"Unknown provider '{provider}'")
    cfg = PROVIDERS[p]
    if p == "groq":
        api_key, model = api_key or default_key, model or default_model
    model = model or (cfg["models"][0] if cfg["models"] else "")
    if not model:
        raise ValueError("Model name is required")
    if p == "custom":
        if urlparse(base_url).scheme not in ("http", "https"):
            raise ValueError("Custom provider needs a Base URL starting with http:// or https://")
        return OpenAICompatClient(base_url, api_key, model, "custom")
    if not api_key:
        hint = " (default: set GROQ_API_KEY in .env)" if p == "groq" else ""
        raise LLMNotConfigured(f"No API key for {cfg['label']}. Add one in Settings{hint}.")
    if cfg["kind"] == "anthropic":
        return AnthropicClient(api_key, model)
    return OpenAICompatClient(cfg["base_url"], api_key, model, p)