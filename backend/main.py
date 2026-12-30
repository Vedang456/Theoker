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
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import settings
from app.services.embeddings import EmbeddingError
from app.vision.core import Blocked
from app.api import watchdog
from app.api.flow import view as flow_view
from app.api.forge import upload
from app.api.helios import chat
from app.api.nexus import knowledge, nodes, topics
from app.api.orion import search, vectors
from app.api.sentinel import auth
from app.watchdog.errors import WatchdogError

app = FastAPI(
    title="Theoker",
    description="Context Discovery Operating System — API",
    version="1.0.0",
)

FRONTEND_ORIGIN = "http://localhost:3000"
# The API's own origin is included so the Swagger page at /docs keeps working.
TRUSTED_ORIGINS = {FRONTEND_ORIGIN, "http://localhost:8000", "http://127.0.0.1:8000"}

if not settings.AUTH_ENABLED:
    # Without a token nothing proves who is calling, so refuse requests made by other
    # websites (cross-site posts) and unexpected Host names (DNS rebinding).
    @app.middleware("http")
    async def block_foreign_origins(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin not in TRUSTED_ORIGINS:
            return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})
        return await call_next(request)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

# CORS — allow frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(WatchdogError)
async def watchdog_error_handler(_: Request, exc: WatchdogError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})


@app.exception_handler(EmbeddingError)
async def embedding_error_handler(_: Request, exc: EmbeddingError):
    """Search and chat embed the query first; report provider failures readably."""
    return JSONResponse(status_code=502, content={"detail": f"Embedding failed: {exc.message}"})


@app.exception_handler(Blocked)
async def blocked_handler(_: Request, exc: Blocked):
    return JSONResponse(status_code=422, content={"detail": f"Vision blocked this request: {exc}"})


@app.exception_handler(OSError)
async def database_down_handler(_: Request, exc: OSError):
    """asyncpg raises these when Postgres is not running."""
    if not (isinstance(exc, ConnectionRefusedError) or "Connect call failed" in str(exc)):
        raise exc
    return JSONResponse(
        status_code=503,
        content={"detail": "The database is not reachable. Start it: docker start theoker-postgres"},
    )


# Register routers — ecosystem naming
app.include_router(auth.router, prefix="/auth", tags=["Sentinel — Auth"])
app.include_router(knowledge.router, prefix="/knowledge", tags=["Nexus — Knowledge"])
app.include_router(topics.router, prefix="/topics", tags=["Nexus — Topics"])
app.include_router(nodes.router, prefix="/nodes", tags=["Nexus — Knowledge Nodes"])
app.include_router(upload.router, prefix="/upload", tags=["Forge — Upload"])
app.include_router(search.router, prefix="/search", tags=["Orion — Search"])
app.include_router(vectors.router, prefix="/vectors", tags=["Orion — Vector map"])
app.include_router(chat.router, prefix="/chat", tags=["Helios — Chat"])


app.include_router(watchdog.router, prefix="/watchdog", tags=["Watchdog — local files"])
app.include_router(flow_view.router, prefix="/flow", tags=["Flow — activity and dry run"])


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "theoker-backend"}
