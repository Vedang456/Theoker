"""
Ollama integration client — embeddings only.

Embeddings are kept local (Ollama) so document vectors never leave the machine and
the pgvector column dimension stays fixed at 768 (nomic-embed-text). Chat/reasoning
runs through a hosted gateway instead — see app.services.llm.
"""
import httpx

from app.core.config import settings


async def embed_text(text: str) -> list[float]:
    """Generate an embedding vector for the given text using Ollama."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{settings.OLLAMA_HOST}/api/embeddings",
            json={
                "model": settings.OLLAMA_EMBED_MODEL,
                "prompt": text,
            },
        )
        response.raise_for_status()
        return response.json()["embedding"]
