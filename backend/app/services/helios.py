"""
Helios — Reasoning Layer.
Assembles context and coordinates reasoning operations.

Domain: Helios
Responsibilities: Context Assembly, Prompt Construction, LLM Integration, Response Generation
Goal: Transform context into useful intelligence.
"""
from typing import AsyncIterator
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.orion import orion_semantic_search
from app.services.llm import chat_completion, chat_completion_stream
from app.schemas.chat import ChatResponse, SourceReference
from app.schemas.search import SearchResult

SYSTEM_PROMPT = """You are Theoker, a Context Discovery assistant.

Your role is to answer questions using ONLY the knowledge context provided below.

Rules:
1. Answer ONLY based on the provided context.
2. Always reference which source your answer comes from.
3. If the answer is not in the context, respond exactly: "I don't have knowledge on this yet."
4. Be concise, specific, and helpful.
5. Do not make up information or hallucinate."""


# ─────────────────────────────────────
# Context Assembly (Helios sub-layer)
# ─────────────────────────────────────

async def helios_assemble_context(
    db: AsyncSession,
    question: str,
    user_id: UUID,
    top_k: int = 5,
) -> tuple[str, list[SearchResult]]:
    """
    Helios context assembly:
    1. Retrieve top-K relevant chunks via Orion semantic search (scoped to the user)
    2. Group by source
    3. Format into a context block for the LLM
    """
    results = await orion_semantic_search(db, question, user_id, limit=top_k)

    if not results:
        return "", []

    context_parts = []
    for i, result in enumerate(results, 1):
        context_parts.append(
            f"[Source {i}: {result.title}]\n{result.chunk_text}"
        )

    formatted_context = "\n\n---\n\n".join(context_parts)
    return formatted_context, results


# ─────────────────────────────────────
# Prompt Construction
# ─────────────────────────────────────

def helios_build_prompt(question: str, context: str) -> str:
    """Build the full RAG prompt with context injection."""
    if not context:
        return f"""CONTEXT:
No relevant knowledge found.

USER QUESTION:
{question}"""

    return f"""CONTEXT:
{context}

USER QUESTION:
{question}"""


# ─────────────────────────────────────
# Response Generation (full RAG pipeline)
# ─────────────────────────────────────

def _results_to_sources(results: list[SearchResult]) -> list[SourceReference]:
    """Convert Orion search results to source references."""
    return [
        SourceReference(
            knowledge_object_id=r.knowledge_object_id,
            title=r.title,
            chunk_text=r.chunk_text,
            relevance_score=r.score,
        )
        for r in results
    ]


async def helios_generate_answer(
    db: AsyncSession,
    question: str,
    user_id: UUID,
) -> ChatResponse:
    """
    Full Helios reasoning pipeline:
    1. Assemble context (via Orion)
    2. Build prompt
    3. Call LLM (via Ollama)
    4. Return answer with source citations
    """
    context, results = await helios_assemble_context(db, question, user_id)
    prompt = helios_build_prompt(question, context)
    answer = await chat_completion(prompt, system_prompt=SYSTEM_PROMPT)

    return ChatResponse(
        answer=answer,
        sources=_results_to_sources(results),
    )


async def helios_stream_answer(
    db: AsyncSession,
    question: str,
    user_id: UUID,
) -> tuple[list[SourceReference], AsyncIterator[str]]:
    """
    Streaming RAG: assemble context once, then return (sources, token_iterator).

    The caller can emit the sources immediately (so the UI shows citations up front),
    then forward each token as it streams from the LLM. Retrieval is the same Orion
    semantic search used by the non-streaming path — only the generation step streams.
    """
    context, results = await helios_assemble_context(db, question, user_id)
    prompt = helios_build_prompt(question, context)
    sources = _results_to_sources(results)

    async def token_iter() -> AsyncIterator[str]:
        async for delta in chat_completion_stream(prompt, system_prompt=SYSTEM_PROMPT):
            yield delta

    return sources, token_iter()
