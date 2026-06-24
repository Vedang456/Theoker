"""
Theoker Backend — Context Discovery Operating System
FastAPI Application Entry Point

Ecosystem Domains:
  Sentinel → Authentication & Security
  Nexus    → Personal Context (Knowledge, Conversations)
  Forge    → Knowledge Construction (Upload & Ingestion)
  Orion    → Retrieval & Discovery (Search)
  Helios   → Reasoning (Chat / RAG)
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api import sentinel_auth, nexus_knowledge, forge_upload, orion_search, helios_chat, nexus_topics, nexus_nodes

app = FastAPI(
    title="Theoker",
    description="Context Discovery Operating System — API",
    version="1.0.0",
)

# CORS — allow frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers — ecosystem naming
app.include_router(sentinel_auth.router, prefix="/auth", tags=["Sentinel — Auth"])
app.include_router(nexus_knowledge.router, prefix="/knowledge", tags=["Nexus — Knowledge"])
app.include_router(nexus_topics.router, prefix="/topics", tags=["Nexus — Topics"])
app.include_router(nexus_nodes.router, prefix="/nodes", tags=["Nexus — Knowledge Nodes"])
app.include_router(forge_upload.router, prefix="/upload", tags=["Forge — Upload"])
app.include_router(orion_search.router, prefix="/search", tags=["Orion — Search"])
app.include_router(helios_chat.router, prefix="/chat", tags=["Helios — Chat"])


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "theoker-backend"}
