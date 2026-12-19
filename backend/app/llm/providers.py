from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.config import Settings


class ProviderError(RuntimeError):
    pass


@dataclass
class Completion:
    text: str
    prompt_tokens: int
    completion_tokens: int
    model: str


class LocalProvider:
    name = "local"
    model = ""

    def complete(self, system: str, user: str) -> Completion:
        raise ProviderError("Local mode answers from retrieved passages and does not call a model.")


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model or "gpt-6.1-terra"

    def complete(self, system: str, user: str) -> Completion:
        # Current OpenAI models are reasoning models, so no temperature is sent.
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        body = _post_json(
            "https://api.openai.com/v1/chat/completions",
            payload,
            {"Authorization": f"Bearer {self.api_key}"},
        )
        text = body["choices"][0]["message"]["content"]
        usage = body.get("usage") or {}
        return Completion(
            text=text or "",
            prompt_tokens=int(usage.get("prompt_tokens") or _estimate(system, user)),
            completion_tokens=int(usage.get("completion_tokens") or _estimate(text or "")),
            model=self.model,
        )


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model or "claude-opus-5-5"

    def complete(self, system: str, user: str) -> Completion:
        # Current Claude models think before answering and reject sampling parameters
        # such as temperature. Thinking tokens count toward max_tokens, so the cap leaves
        # room for them, and low effort keeps these short, grounded answers fast.
        payload = {
            "model": self.model,
            "max_tokens": 4096,
            "output_config": {"effort": "low"},
            # If a safety classifier declines, the API retries on a suitable model.
            "fallbacks": "default",
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        body = _post_json(
            "https://api.anthropic.com/v1/messages",
            payload,
            {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "anthropic-beta": "server-side-fallback-2026-07-01",
            },
        )
        if body.get("stop_reason") == "refusal":
            raise ProviderError("the model declined this request")
        parts = body.get("content") or []
        text = "".join(part.get("text", "") for part in parts if part.get("type") == "text")
        usage = body.get("usage") or {}
        return Completion(
            text=text,
            prompt_tokens=int(usage.get("input_tokens") or _estimate(system, user)),
            completion_tokens=int(usage.get("output_tokens") or _estimate(text)),
            model=str(body.get("model") or self.model),
        )


class OpenRouterProvider:
    name = "openrouter"

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model or "openai/gpt-6.1-terra"

    def complete(self, system: str, user: str) -> Completion:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        body = _post_json(
            "https://openrouter.ai/api/v1/chat/completions",
            payload,
            {
                "Authorization": f"Bearer {self.api_key}",
                "HTTP-Referer": "http://localhost:8000",
                "X-Title": "Meridian",
            },
        )
        text = body["choices"][0]["message"]["content"]
        usage = body.get("usage") or {}
        return Completion(
            text=text or "",
            prompt_tokens=int(usage.get("prompt_tokens") or _estimate(system, user)),
            completion_tokens=int(usage.get("completion_tokens") or _estimate(text or "")),
            model=self.model,
        )


def build_provider(settings: Settings) -> LocalProvider | OpenAIProvider | AnthropicProvider | OpenRouterProvider:
    choice = (settings.llm_provider or "auto").strip().lower()
    if choice == "local":
        return LocalProvider()
    if choice == "openai" or (choice == "auto" and settings.openai_api_key):
        if settings.openai_api_key:
            return OpenAIProvider(settings.openai_api_key, settings.llm_model)
    if choice == "anthropic" or (choice == "auto" and settings.anthropic_api_key):
        if settings.anthropic_api_key:
            return AnthropicProvider(settings.anthropic_api_key, settings.llm_model)
    if choice == "openrouter" or (choice == "auto" and settings.openrouter_api_key):
        if settings.openrouter_api_key:
            return OpenRouterProvider(settings.openrouter_api_key, settings.llm_model)
    return LocalProvider()


def _post_json(url: str, payload: dict[str, object], headers: dict[str, str]) -> dict[str, object]:
    request_headers = {"Content-Type": "application/json", **headers}
    try:
        response = httpx.post(url, json=payload, headers=request_headers, timeout=45)
    except httpx.HTTPError as exc:
        raise ProviderError(f"request failed: {exc.__class__.__name__}") from exc
    if response.status_code >= 400:
        raise ProviderError(f"provider returned HTTP {response.status_code}")
    data = response.json()
    if not isinstance(data, dict):
        raise ProviderError("provider returned an unexpected payload")
    return data


def _estimate(*parts: str) -> int:
    return max(1, sum(len(part) for part in parts) // 4)
