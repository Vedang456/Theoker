"""Embed every chunk that has no vector. Safe to re-run: `python -m scripts.reembed`."""
import asyncio

from sqlalchemy import select

from app.db.session import async_session, engine
from app.models import DocumentChunk
from app.services.embeddings import BATCH_SIZE, embed_texts


async def main() -> None:
    total = 0
    async with async_session() as db:
        while True:
            chunks = (
                await db.execute(
                    select(DocumentChunk).where(DocumentChunk.embedding.is_(None)).limit(BATCH_SIZE)
                )
            ).scalars().all()
            if not chunks:
                break
            for chunk, vector in zip(chunks, await embed_texts([c.chunk_text for c in chunks])):
                chunk.embedding = vector
            await db.commit()
            total += len(chunks)
    await engine.dispose()
    print(f"Embedded {total} chunk(s).")


if __name__ == "__main__":
    asyncio.run(main())
