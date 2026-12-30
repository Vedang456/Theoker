"""Query the vector database from the command line: python -m scripts.search "what about docker" """
import asyncio
import sys

from sqlalchemy import select

from app.core.deps import get_local_user
from app.db.session import async_session, engine
from app.models.knowledge_object import KnowledgeObject
from app.services.orion import orion_semantic_search


async def main(query: str) -> None:
    async with async_session() as db:
        user = await get_local_user(db)
        for i, r in enumerate(await orion_semantic_search(db, query, user.id, limit=5), 1):
            metadata = await db.scalar(
                select(KnowledgeObject.metadata_).where(KnowledgeObject.id == r.knowledge_object_id)
            )
            print(f"[{i}] {r.score:.2f}  {(metadata or {}).get('watch_path') or r.title}")
            print("    " + " ".join(r.chunk_text.split())[:200])
        await db.commit()
    await engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    asyncio.run(main(" ".join(sys.argv[1:])))
