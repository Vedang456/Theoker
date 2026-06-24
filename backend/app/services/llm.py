"""
Chat / reasoning via a hosted OpenAI-compatible gateway (OpenRouter by default).

Why hosted: large chat models don't fit in local RAM on most dev machines.
OpenRouter exposes an OpenAI-compatible Chat Completions API, offers free models,
and is key-based. Embeddings are NOT handled here — they stay local (Ollama);
see app.services.ollama.embed_text.
"""
import asyncio
import json
from typing import AsyncIterator

import httpx

from app.core.config import settings


class LLMError(Exception):
    """A chat-provider error surfaced with an HTTP status + human-readable message."""

    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message
        super().__init__(message)


def _extract_error_message(response: httpx.Response) -> str:
    """Pull a useful message out of an OpenAI/OpenRouter-style error body."""
    try:
        body = response.json()
        err = body.get("error", body)
        if isinstance(err, dict):
            return err.get("message") or err.get("raw") or str(err)
        return str(err)
    except Exception:
        return response.text[:300] or f"HTTP {response.status_code}"


async def chat_completion(prompt: str, system_prompt: str = "") -> str:
    """Chat completion via the configured OpenAI-compatible endpoint (OpenRouter)."""
    if not settings.LLM_API_KEY:
        raise LLMError(
            503,
            "LLM_API_KEY is not set. Add your OpenRouter key to .env "
            "(LLM_API_KEY=...) and recreate the backend (docker compose up -d backend).",
        )

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    headers = {
        "Authorization": f"Bearer {settings.LLM_API_KEY}",
        "Content-Type": "application/json",
        # OpenRouter attribution (optional / ignored by other gateways).
        "HTTP-Referer": settings.LLM_APP_REFERER,
        "X-Title": settings.LLM_APP_TITLE,
    }
    payload = {"model": settings.LLM_CHAT_MODEL, "messages": messages}
    url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"

    # Free models get transiently rate-limited upstream — retry a couple times briefly.
    max_attempts = 3
    async with httpx.AsyncClient(timeout=120.0) as client:
        for attempt in range(1, max_attempts + 1):
            try:
                response = await client.post(url, headers=headers, json=payload)
            except httpx.RequestError as e:
                raise LLMError(502, f"Could not reach chat provider: {e}") from e

            try:
                data = response.json()
            except Exception:
                data = None

            # Success: a real completion with choices.
            if response.status_code == 200 and isinstance(data, dict) and data.get("choices"):
                return data["choices"][0]["message"]["content"]

            # Otherwise it's an error. Note: OpenRouter sometimes returns HTTP 200 with an
            # embedded {"error": {...}} and no choices, so derive the real status + message.
            status = response.status_code
            message = ""
            if isinstance(data, dict) and isinstance(data.get("error"), dict):
                err = data["error"]
                message = err.get("message") or err.get("raw") or ""
                if isinstance(err.get("code"), int):
                    status = err["code"]
            if not message:
                message = (response.text or f"HTTP {response.status_code}")[:300]

            if status == 429 and attempt < max_attempts:
                await asyncio.sleep(2)
                continue
            if status == 429:
                raise LLMError(
                    429,
                    f"Chat model '{settings.LLM_CHAT_MODEL}' is rate-limited right now "
                    f"({message}). Try again shortly or pick a different free model "
                    "(LLM_CHAT_MODEL) — see https://openrouter.ai/models?max_price=0",
                )
            raise LLMError(status if status >= 400 else 502, message)

    # Unreachable, but keeps type-checkers happy.
    raise LLMError(502, "Chat provider did not return a response.")


async def chat_completion_stream(
    prompt: str, system_prompt: str = ""
) -> AsyncIterator[str]:
    """Stream a chat completion token-by-token (OpenAI-compatible SSE).

    Yields content deltas as they arrive so the UI can render them live (ChatGPT-style),
    turning a multi-second wait into a typewriter stream. Raises LLMError before the first
    token if the provider rejects the request (auth, rate-limit, bad model).
    """
    if not settings.LLM_API_KEY:
        raise LLMError(
            503,
            "LLM_API_KEY is not set. Add your OpenRouter key to .env "
            "(LLM_API_KEY=...) and recreate the backend (docker compose up -d backend).",
        )

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    headers = {
        "Authorization": f"Bearer {settings.LLM_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": settings.LLM_APP_REFERER,
        "X-Title": settings.LLM_APP_TITLE,
    }
    payload = {"model": settings.LLM_CHAT_MODEL, "messages": messages, "stream": True}
    url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"

    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                if response.status_code != 200:
                    body = await response.aread()
                    message = _extract_error_message_bytes(body) or f"HTTP {response.status_code}"
                    status = response.status_code
                    if status == 429:
                        message = (
                            f"Chat model '{settings.LLM_CHAT_MODEL}' is rate-limited right now "
                            f"({message}). Try again shortly or pick a different free model."
                        )
                    raise LLMError(status if status >= 400 else 502, message)

                async for line in response.aiter_lines():
                    if not line or line.startswith(":"):  # keep-alive comment
                        continue
                    if not line.startswith("data:"):
                        continue
                    data = line[len("data:"):].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    # An error can also arrive mid-stream as a data frame.
                    if isinstance(chunk.get("error"), dict):
                        raise LLMError(502, chunk["error"].get("message") or "stream error")
                    choices = chunk.get("choices") or []
                    if choices:
                        delta = (choices[0].get("delta") or {}).get("content")
                        if delta:
                            yield delta
        except httpx.RequestError as e:
            raise LLMError(502, f"Could not reach chat provider: {e}") from e


def _extract_error_message_bytes(body: bytes) -> str:
    """Pull a useful message out of an error body read from a streaming response."""
    try:
        parsed = json.loads(body.decode())
        err = parsed.get("error", parsed)
        if isinstance(err, dict):
            return err.get("message") or err.get("raw") or str(err)
        return str(err)
    except Exception:
        return body.decode(errors="ignore")[:300]
