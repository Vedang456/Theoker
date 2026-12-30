"""
OpenAI embeddings client.

Everything indexed or searched is sent to the embeddings API, masked by Vision first.
"""
import asyncio

import httpx

from app.core import flow
from app.core.config import settings
from app.vision.core import mask, protected_spans

# Inputs per request. With Forge's 6,000-character chunk cap this stays well inside
# the API's per-request token limit.
BATCH_SIZE = 32
MAX_ATTEMPTS = 4


class EmbeddingError(Exception):
    """An embedding-provider error with an HTTP status and a readable message."""

    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message
        super().__init__(message)


async def embed_texts(texts: list[str], source: str = "forge") -> list[list[float]]:
    """Embed many texts, preserving order. Retries rate limits and server errors."""
    if not texts:
        return []
    if not settings.OPENAI_API_KEY:
        raise EmbeddingError(503, "OPENAI_API_KEY is not set in .env")

    # Every text leaves in masked form. Unnumbered, so equal text embeds equally.
    hidden = sum(len(protected_spans(t)) for t in texts)
    texts = [mask(t, numbered=False).text for t in texts]
    flow.record("vision", "Masked text before sending", f"{hidden} value(s) hidden", source=source)
    flow.record("openai", "Sent for embedding", f"{len(texts)} text(s)", sent=texts[0], source="vision")

    url = f"{settings.OPENAI_BASE_URL.rstrip('/')}/embeddings"
    headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
    vectors: list[list[float]] = []

    async with httpx.AsyncClient(timeout=60.0) as client:
        for start in range(0, len(texts), BATCH_SIZE):
            payload = {
                "model": settings.OPENAI_EMBED_MODEL,
                "input": texts[start : start + BATCH_SIZE],
            }
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    response = await client.post(url, headers=headers, json=payload)
                except httpx.RequestError as e:
                    status, message = 502, f"Could not reach the embeddings API: {e}"
                else:
                    if response.status_code == 200:
                        data = sorted(response.json()["data"], key=lambda d: d["index"])
                        vectors.extend(d["embedding"] for d in data)
                        break
                    status, message = response.status_code, _error_message(response)

                retryable = status == 429 or status >= 500
                if not retryable or attempt == MAX_ATTEMPTS:
                    raise EmbeddingError(status, message)
                await asyncio.sleep(2 ** (attempt - 1))

    flow.record(source, "Received vectors", f"{len(vectors)}", source="openai")
    return vectors


async def embed_text(text: str) -> list[float]:
    """Embed a single text (used for queries)."""
    return (await embed_texts([text], source="orion"))[0]


def _error_message(response: httpx.Response) -> str:
    try:
        return response.json()["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return response.text[:300] or f"HTTP {response.status_code}"
