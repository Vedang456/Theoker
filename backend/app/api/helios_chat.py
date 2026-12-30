"""
Helios — Chat Routes.
RAG endpoint over the user's Knowledge Inbox.

Domain: Helios (Reasoning Layer)

Chat is **ephemeral by design**: the durable knowledge lives in Knowledge Objects /
the Inbox, so chat turns are not persisted. A conversation is a short, in-session
exchange held client-side only — nothing is written to the database here.
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_current_user
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.helios import helios_generate_answer, helios_stream_answer
from app.services.llm import LLMError
from app.vision.core import Blocked

router = APIRouter()


def _sse(event: str, data) -> str:
    """Format a Server-Sent Events frame."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Helios RAG chat — ask a question, get an answer with source citations (ephemeral)."""
    try:
        return await helios_generate_answer(db, req.message, current_user.id)
    except LLMError as e:
        raise HTTPException(status_code=e.status, detail=e.message)


@router.post("/stream")
async def chat_stream(
    req: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Streaming variant of /chat (Server-Sent Events) for a ChatGPT-style typewriter UX.

    Emits, in order: a `sources` frame (RAG citations), many `token` frames (answer
    deltas), then a final `done` frame — or an `error` frame. Nothing is persisted.
    """
    # Do retrieval here, while the request DB session is alive. helios_stream_answer
    # runs the (read-only) semantic search and returns a lazy token iterator that only
    # talks to the LLM — so the streaming generator below never touches the DB.
    sources, tokens = await helios_stream_answer(db, req.message, current_user.id)

    async def event_stream():
        yield _sse("sources", [s.model_dump(mode="json") for s in sources])
        try:
            async for delta in tokens:
                yield _sse("token", delta)
        except LLMError as e:
            yield _sse("error", {"detail": e.message})
            return
        except Blocked as e:
            yield _sse("error", {"detail": f"Vision blocked this request: {e}"})
            return
        yield _sse("done", {})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
