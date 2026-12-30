"""Flow screen: live activity, system status, and a dry run that sends nothing."""
import asyncio
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import flow
from app.core.config import settings
from app.core.deps import get_current_user, get_db, require_local
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_object import KnowledgeObject
from app.models.user import User
from app.services.forge.chunk import chunk_text
from app.services.helios import helios_build_prompt
from app.services.orion import keyword_terms, orion_keyword_search
from app.vision.core import mask, restore
from app.watchdog.search import search

router = APIRouter(dependencies=[Depends(require_local)])


class SimulateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)
    kind: Literal["document", "question"] = "document"


def _step(source: str, target: str, title: str, detail: str, data: str | None = None) -> dict:
    return {"from": source, "to": target, "title": title, "detail": detail, "data": data}


@router.get("/status")
async def status(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    sources = await db.scalar(
        select(func.count()).select_from(KnowledgeObject).where(KnowledgeObject.user_id == current_user.id)
    )
    chunks = await db.scalar(
        select(func.count())
        .select_from(DocumentChunk)
        .join(KnowledgeObject)
        .where(KnowledgeObject.user_id == current_user.id)
    )
    return {
        "openai_key": bool(settings.OPENAI_API_KEY),
        "sources": sources,
        "chunks": chunks,
        "watch_folders": len(settings.watch_folders),
    }


@router.get("/events")
async def recent_events(after: int = 0):
    return flow.events(after)


@router.post("/simulate")
async def simulate(
    req: SimulateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Run the real chunking, masking and prompt code without calling OpenAI or storing anything."""
    if req.kind == "document":
        chunks = chunk_text(req.text)
        first = mask(chunks[0], numbered=False).text if chunks else ""
        excerpt = mask(req.text).text[:4000]
        return [
            _step("you", "uploads", "You add text", f"{len(req.text)} characters, still on your computer", req.text[:2000]),
            _step("uploads", "forge", "Forge splits it", f"{len(chunks)} chunk(s) of up to 512 words", chunks[0][:2000] if chunks else ""),
            _step("forge", "vision", "Vision masks the chunks", "Sensitive values are replaced before anything leaves", first[:2000]),
            _step("vision", "openai", "OpenAI would receive this", "To turn it into a vector. Not sent in this dry run.", first[:2000]),
            _step("openai", "forge", "The vector comes back", "A list of 1,536 numbers for each chunk"),
            _step("forge", "store", "Saved on your computer", "Your original text and its vector"),
            _step("forge", "vision", "Vision masks it for categorising", "The first 4,000 masked characters", excerpt[:2000]),
            _step("vision", "openai", "OpenAI would be asked for a summary and topics", "Not sent in this dry run."),
            _step("openai", "vision", "The reply comes back", "Real values are put back"),
            _step("vision", "forge", "Forge gets the summary and topics", "Used to group your knowledge"),
            _step("forge", "store", "Topics are saved", "The document is now ready to be asked about"),
        ]

    results = await orion_keyword_search(db, req.text, current_user.id, limit=5)
    on_disk = await asyncio.to_thread(search, req.text)
    context = "\n\n---\n\n".join(f"[{i}]\n{r.chunk_text}" for i, r in enumerate(results, 1))
    masked = mask(helios_build_prompt(req.text, context))
    question = mask(req.text, numbered=False).text
    found = "\n".join(f"[{i}] {r.title}" for i, r in enumerate(results, 1)) or "Nothing loaded matches"
    files = "\n".join(str(m.entry.path) for m in on_disk) or "No watched file matches"
    return [
        _step("you", "helios", "You ask", "The question reaches Helios", req.text),
        _step("helios", "watchdog", "Watchdog looks on your computer", "By file name and words. Nothing is sent.", files),
        _step("watchdog", "you", "You choose what to load", "A matching file is read into Theoker only if you tick it", files),
        _step("you", "helios", "Helios continues", "With or without the files you chose"),
        _step("helios", "orion", "Orion is asked to search", f"Words used: {', '.join(keyword_terms(req.text))}"),
        _step("orion", "vision", "Vision masks the question", "A real search compares meaning, so the question is embedded", question),
        _step("vision", "openai", "OpenAI would receive the question", "Not sent in this dry run.", question),
        _step("openai", "orion", "The question's vector comes back", "Used to find similar chunks"),
        _step("orion", "store", "Orion looks through your stored chunks", "On your computer"),
        _step("store", "orion", "Passages found", "Dry run matches words instead of meaning", found),
        _step("orion", "helios", "Helios builds the prompt", "Passages are numbered; titles and paths are left out", context[:2000] or None),
        _step("helios", "vision", "Vision masks the prompt", f"{len(masked.values)} value(s) hidden", masked.text[:2000]),
        _step("vision", "openai", "OpenAI would receive this", "Not sent in this dry run.", masked.text[:2000]),
        _step("openai", "vision", "The answer comes back", "Vision puts the real values back on your computer",
              restore("Example: a reply that mentions " + next(iter(masked.values)), masked.values) if masked.values else None),
        _step("vision", "helios", "Vision hands the answer to Helios", "With the real values back in place"),
        _step("helios", "you", "You see the answer", "Cited passages are listed with their file paths"),
    ]
