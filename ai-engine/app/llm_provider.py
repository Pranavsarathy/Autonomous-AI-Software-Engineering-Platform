from __future__ import annotations

import re
import httpx
from dataclasses import dataclass
from app.config import settings


INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*:\s*you\s+are\s+now", re.IGNORECASE),
    re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
]


def wrap_untrusted_code(file_path: str, content: str) -> str:
    """Delimit untrusted repository content and neutralize instruction injection markers."""
    sanitized = content
    for pat in INJECTION_PATTERNS:
        sanitized = pat.sub("[REDACTED_INJECTION_PATTERN]", sanitized)
    return (
        f"<untrusted_repository_data path=\"{file_path}\">\n"
        f"{sanitized}\n"
        f"</untrusted_repository_data>"
    )


@dataclass
class LLMStatus:
    configured: bool
    provider: str
    model: str
    message: str


def get_llm_status(override_provider: str | None = None, override_key: str | None = None) -> LLMStatus:
    provider = (override_provider or settings.llm_provider or "groq").lower()
    if override_key and override_key.strip():
        model = settings.groq_model if provider == "groq" else settings.openai_model
        return LLMStatus(True, provider, model, f"{provider} configured via request key")
    if provider == "groq" and settings.groq_api_key.strip():
        return LLMStatus(True, "groq", settings.groq_model, "Groq API key configured")
    if provider == "gemini" and settings.gemini_api_key.strip():
        return LLMStatus(True, "gemini", "gemini-2.5-flash", "Gemini API key configured")
    if provider == "openai" and settings.openai_api_key.strip():
        return LLMStatus(True, "openai", settings.openai_model, "OpenAI API key configured")
    if provider == "anthropic" and settings.anthropic_api_key.strip():
        return LLMStatus(True, "anthropic", "claude-3-5-sonnet-latest", "Anthropic API key configured")
    # Fallback check if default provider isn't set but another configured key exists
    if settings.groq_api_key.strip():
        return LLMStatus(True, "groq", settings.groq_model, "Groq API key configured")
    if settings.gemini_api_key.strip():
        return LLMStatus(True, "gemini", "gemini-2.5-flash", "Gemini API key configured")
    return LLMStatus(
        False,
        provider,
        settings.groq_model,
        f"LLM provider '{provider}' is not configured. Add an API key in System -> API Configuration or .env.",
    )


async def call_llm(
    system_prompt: str,
    user_prompt: str,
    override_provider: str | None = None,
    override_key: str | None = None,
) -> tuple[str | None, dict[str, int]]:
    """Call configured LLM provider (Groq, Gemini, OpenAI, Anthropic). Never fabricates AI output."""
    status = get_llm_status(override_provider, override_key)
    if not status.configured:
        return None, {"prompt_tokens": 0, "completion_tokens": 0}

    api_key = override_key.strip() if override_key and override_key.strip() else None

    if status.provider == "groq":
        key = api_key or settings.groq_api_key
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": settings.groq_model,
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            usage = data.get("usage", {})
            return data["choices"][0]["message"]["content"], {
                "prompt_tokens": int(usage.get("prompt_tokens", 0)),
                "completion_tokens": int(usage.get("completion_tokens", 0)),
            }

    if status.provider == "openai":
        key = api_key or settings.openai_api_key
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": settings.openai_model,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            usage = data.get("usage", {})
            return data["choices"][0]["message"]["content"], {
                "prompt_tokens": int(usage.get("prompt_tokens", 0)),
                "completion_tokens": int(usage.get("completion_tokens", 0)),
            }

    if status.provider == "gemini":
        key = api_key or settings.gemini_api_key
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.2},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            meta = data.get("usageMetadata", {})
            return text, {
                "prompt_tokens": int(meta.get("promptTokenCount", 0)),
                "completion_tokens": int(meta.get("candidatesTokenCount", 0)),
            }

    if status.provider == "anthropic":
        key = api_key or settings.anthropic_api_key
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": "claude-3-5-sonnet-latest",
                    "max_tokens": 2048,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            usage = data.get("usage", {})
            return data["content"][0]["text"], {
                "prompt_tokens": int(usage.get("input_tokens", 0)),
                "completion_tokens": int(usage.get("output_tokens", 0)),
            }

    return None, {"prompt_tokens": 0, "completion_tokens": 0}
