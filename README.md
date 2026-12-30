# Theoker

> One assistant window over your own things: ask, and get the information itself with a link to
> where it came from, without hunting through folders and apps.

The goal is search and chat over your files, Gmail and calendar, with OpenAI answering everything
else. See [Scope.md](docs/Scope.md).

**Today** you can add files and notes, have them organised into topics, and chat with cited answers
drawn only from them. Gmail, calendar, usage limits, saved threads and folder upload are not built yet.

**Stack:** FastAPI · Next.js 16 / React 19 · PostgreSQL + pgvector · OpenAI (embeddings and chat)

| Document | Contents |
|---|---|
| [Scope.md](docs/Scope.md) | What Theoker is meant to become |
| [Architecture.md](docs/Architecture.md) | Target design (proposal) |
| [Watchdog.md](docs/Watchdog.md) | Watching files on your computer (design) |
| [WebWatchdog.md](docs/WebWatchdog.md) | Watching Gmail and Calendar (design) |
| [Vision.md](docs/Vision.md) | Security module for what reaches OpenAI (design) |
| [UsageLimits.md](docs/UsageLimits.md) | Capping OpenAI use (design) |
| [Tasks.md](docs/Tasks.md) | Plan, phase by phase |
| [Working.md](docs/Working.md) | What works today, API, functions, known issues |
| [Database.md](docs/Database.md) | Current schema |

**Planned change:** application data moves to MySQL, with PostgreSQL + pgvector kept for vectors.

---

## Table of contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [The RAG pipeline](#the-rag-pipeline)
- [Data model](#data-model)
- [Tech stack](#tech-stack)
- [Getting started](#getting-started)
- [API overview](#api-overview)
- [Project structure](#project-structure)
- [Engineering highlights](#engineering-highlights)
- [Where it is going](#where-it-is-going)
- [Scope & limitations](#scope--limitations)

---

## What it does

| Capability | Description |
|---|---|
| **Multi-format ingestion** | Upload PDF, DOCX, ODT, RTF, TXT, MD, CSV/TSV, JSON, YAML, XML, HTML, and common source-code files. Text is extracted, chunked, and embedded. Binary media (images/audio/video) is deferred to V5. |
| **Vector embeddings** | Chunks are embedded with OpenAI `text-embedding-3-small` (1536-dim). |
| **Semantic / keyword / hybrid search** (API only, no search page yet) | pgvector cosine similarity (HNSW-indexed), ILIKE keyword search, or a weighted hybrid of both. |
| **LLM knowledge modeling (V2)** | Each source is enriched by an LLM into a **summary**, plus **topics** and **entities** — auto-tagging with no manual effort. |
| **Evolving category nodes** | Topics become **Knowledge Nodes** whose summaries are re-synthesized from all member sources. Add a file and related nodes grow; delete a source and they re-summarize or disappear. |
| **Vector map** | See the vector store itself: each chunk as a dot, linked to its closest matches. |
| **One-step capture** | Type, paste or drop text and files anywhere in the app, then press Add. |
| **Streaming RAG chat** | The **Helios** agent retrieves the most relevant chunks and answers with inline citations, streamed token-by-token over Server-Sent Events (typewriter UX, markdown rendering). Chat is not saved yet. |
| **Flow view** | A map of the modules that plays how a document or question moves through them, and shows real activity. |
| **Watchdog** | Lists files in folders you choose; loads one after you have seen what would be sent. |
| **Vision** | Masks sensitive values in everything sent to OpenAI. |

---

## Architecture

Theoker uses an internal **ecosystem naming convention** — each domain owns a clear slice of
the system, and files are prefixed accordingly.

| Domain | Responsibility | Key files |
|---|---|---|
| **Sentinel** | Auth & security (JWT, password hashing) | `core/sentinel.py`, `api/sentinel_auth.py` |
| **Nexus** | Personal context (knowledge, topics, nodes) | `api/nexus_knowledge.py`, `api/nexus_topics.py`, `api/nexus_nodes.py` |
| **Forge** | Ingestion: extract → chunk → embed → enrich | `services/forge/`, `api/forge_upload.py` |
| **Orion** | Retrieval (keyword / semantic / hybrid) | `services/orion.py`, `api/orion_search.py` |
| **Helios** | Reasoning (context assembly + RAG) | `services/helios.py`, `api/helios_chat.py` |
| **Embeddings** | OpenAI embeddings | `services/embeddings.py` |
| **LLM** | Chat and enrichment | `services/llm.py` |

```mermaid
flowchart LR
    U[User] -->|Next.js 16 UI| FE[Frontend]
    FE -->|REST + SSE| API[FastAPI backend]

    subgraph Backend
        API --> Sentinel[Sentinel · auth]
        API --> Forge[Forge · ingestion]
        API --> Orion[Orion · retrieval]
        API --> Helios[Helios · RAG]
    end

    Forge -->|embed| Emb[(OpenAI<br/>embeddings)]
    Orion -->|embed query| Emb
    Forge -->|enrich: topics/entities/summary| LLM[(OpenAI<br/>chat)]
    Helios -->|retrieve| PG[(PostgreSQL<br/>+ pgvector)]
    Helios -->|generate| LLM
    Orion --> PG
    Forge --> PG
```

> **What leaves your machine:** all indexed text and every query (embeddings), the first 4,000
> characters of each source (enrichment), and the question with retrieved snippets (chat). Original
> files and the database stay local.

---

## The RAG pipeline

**Ingestion (Forge):**

```mermaid
flowchart LR
    A[Upload / Note] --> B[Extract text]
    B --> C[Chunk<br/>512 words / 64 overlap]
    C --> D[Embed chunks<br/>OpenAI 1536-dim]
    D --> E[Store DocumentChunks]
    E --> F[LLM enrich<br/>summary + topics + entities]
    F --> G[Link source ↔ category nodes]
    G --> H[Re-aggregate node summaries]
```

Enrichment is **best-effort** — an LLM failure (rate limit, no key) never blocks ingestion;
the source is still fully searchable from its embeddings and can be re-categorized later.

**Query (Orion + Helios):**

```mermaid
flowchart LR
    Q[Question] --> EMB[Embed query]
    EMB --> RET[pgvector ANN search<br/>HNSW index]
    RET --> CTX[Assemble top-K context]
    CTX --> GEN[LLM generates answer]
    GEN --> STREAM[Stream tokens + citations · SSE]
```

---

## Data model

A flat, single-user model. The user-facing "Knowledge Object" is a **category node**
(`Topic`, kind=`topic`) — *not* a file. Files are **Sources** (`KnowledgeObject`), ingested
then assimilated into nodes and shown nested underneath.

```
User
 ├── KnowledgeObject = SOURCE (user_id FK)        # an uploaded file / note
 │     ├── DocumentChunk (chunk_text + Vector(1536))
 │     └── Topic  (many-to-many via knowledge_topics)
 └── Topic = KNOWLEDGE NODE (user_id FK; kind = topic | entity)
       └── summary   # synthesized from member sources (kind='topic')

# Chat is ephemeral — there are no Conversation/Message tables.
```

- **Deletion model:** nodes are never deleted directly — they *evolve*. Deleting a **source**
  (`DELETE /knowledge/{id}`) re-summarizes each affected node from its remaining sources and
  prunes any node left with zero sources.
- **Search index:** `document_chunks.embedding` carries an **HNSW** index (`vector_cosine_ops`)
  so semantic search is approximate-nearest-neighbour (stays fast as the corpus grows) rather
  than a sequential scan.

---

## Tech stack

- **Backend:** FastAPI (Python 3.12), async SQLAlchemy 2.0, Alembic migrations, Pydantic v2
- **Frontend:** Next.js 16 (App Router) + React 19, TypeScript (no UI framework — hand-built components + CSS variables)
- **Database:** PostgreSQL 16 + `pgvector`
- **Embeddings:** OpenAI `text-embedding-3-small` (1536-dim)
- **Chat / reasoning:** OpenAI `gpt-6-luna` by default; any OpenAI-compatible gateway works
- **Running it:** each service on its own; Docker Compose returns with CI/CD

---

## Getting started

Each service runs separately so it is easy to debug. Do not use `docker compose` for now.

### Prerequisites
- [uv](https://docs.astral.sh/uv/) (provides Python 3.12) and Node 20+
- PostgreSQL 16 with pgvector. The commands below use one standalone Docker container.
- An [OpenAI API key](https://platform.openai.com/api-keys) (paid)

### First-time setup (from the repository root)

```bash
cp .env.example .env          # set OPENAI_API_KEY and JWT_SECRET

set -a; source .env; set +a
docker run -d --name theoker-postgres \
  -e POSTGRES_USER="$POSTGRES_USER" -e POSTGRES_PASSWORD="$POSTGRES_PASSWORD" -e POSTGRES_DB="$POSTGRES_DB" \
  -p 127.0.0.1:5433:5432 -v theoker_pgdata:/var/lib/postgresql/data pgvector/pgvector:pg16

(cd backend && uv venv --python 3.12 .venv && uv pip install -p .venv -r requirements.txt)
(cd frontend && npm install)
```

### Every day

Terminal 1, database and backend:

```bash
docker start theoker-postgres
cd backend
.venv/bin/alembic upgrade head
.venv/bin/uvicorn main:app --reload --port 8000
```

The backend reads the `.env` at the repository root.

Terminal 2, frontend:

```bash
cd frontend && npm run dev
```

Backend tests: `uv pip install -p .venv -r requirements-dev.txt`, then `.venv/bin/pytest`, in `backend/`.

After changing the embedding model, or if chunks have no vectors, run `.venv/bin/python -m scripts.reembed`
in `backend/`.

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| API + Swagger docs | http://localhost:8000/docs |
| Postgres | localhost:5433 |

Stop the database with `docker stop theoker-postgres`. To erase all data:

```bash
docker rm -f theoker-postgres && docker volume rm theoker_pgdata
```

---

**Login and register are switched off** with `AUTH_ENABLED=false` in `.env`; the app opens straight to
the dashboard. Keep the backend on `127.0.0.1` (uvicorn's default) while it is off.

---

## API overview

All routes (except auth) are scoped to the authenticated user via JWT. Full interactive docs
at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/auth/register`, `/auth/login` | Create account / get JWT |
| `GET` | `/auth/me` | Current user |
| `POST` | `/upload` | Upload a file → Forge pipeline |
| `POST` | `/knowledge` | Create a note → Forge pipeline |
| `GET` | `/knowledge` `?type=&topic_id=` | List sources (filterable) |
| `GET` | `/knowledge/uncategorized` | Sources not yet assimilated |
| `POST` | `/knowledge/{id}/reprocess` | Re-run ingestion / categorization |
| `DELETE` | `/knowledge/{id}` | Delete a source (nodes re-aggregate) |
| `GET` | `/topics` `?kind=` | Topics / entities with counts |
| `POST` | `/topics/normalize` | Merge near-duplicate topics |
| `GET` | `/nodes` | Knowledge nodes (inbox) |
| `GET` | `/nodes/{id}` | A node + its member sources |
| `GET` | `/nodes/graph` | Nodes + co-occurrence edges (graph view) |
| `GET` | `/vectors/map` | Chunks projected to 2-D with neighbour links |
| `GET` | `/search` `?query=&mode=keyword\|semantic\|hybrid` | Retrieval |
| `POST` | `/chat` | RAG answer + citations (ephemeral) |
| `POST` | `/chat/stream` | RAG answer streamed over SSE |

---

## Project structure

```
.
├── backend/
│   ├── main.py                  # FastAPI entrypoint + router wiring
│   ├── alembic/                 # migrations
│   ├── tests/                   # pytest
│   └── app/
│       ├── core/                # config, deps, sentinel (auth)
│       ├── db/                  # async engine + session
│       ├── models/              # SQLAlchemy models
│       ├── schemas/             # Pydantic v2 schemas
│       ├── services/            # forge, orion, helios, embeddings, llm, curator
│       ├── watchdog/            # local files (skeleton)
│       ├── webwatchdog/         # notes, mail, calendar (skeleton)
│       ├── vision/, webvision/  # masking before OpenAI
│       ├── vector_store/        # pgvector access (empty skeleton)
│       ├── worker/              # background jobs (empty skeleton)
│       └── api/                 # route handlers (ecosystem-prefixed)
├── frontend/
│   └── src/
│       ├── lib/                 # api client, auth + theme context
│       └── app/                 # App Router pages (dashboard, inbox, chat, auth)
├── docs/                        # architecture, roadmap, decisions, build log
├── docker-compose.yml           # not in use until CI/CD
└── .env.example
```

---

## Engineering highlights

A few decisions worth calling out:

- **Hosted models, local data** — embeddings and chat use OpenAI; the database and files stay local.
- **Vector-search complexity** — added an **HNSW** index matching Orion's cosine ranking,
  turning semantic search from an O(N) sequential scan + full sort into approximate-NN that
  stays fast as the knowledge base grows.
- **Streaming RAG** — `/chat/stream` does retrieval inside the request handler (read-only),
  then a generator forwards LLM token deltas over SSE so the generator never touches the DB.
- **Resilient ingestion** — enrichment is best-effort and isolated; an LLM outage degrades to
  "searchable but uncategorized" instead of failing the upload.
- **Auth scoping by construction** — every query filters by `current_user.id`; retrieval
  functions *require* a user id (no nullable default) so a search can never span users.
- **Evolving knowledge** — category node summaries are re-synthesized on every source add and
  delete, so the knowledge base is a living structure rather than a static file list.

---

## Where it is going

Design first, then backend, then frontend: saved chat threads, OpenAI usage limits, personal
context, Gmail and calendar through connectors and MCP. See [Scope.md](docs/Scope.md) and
[Tasks.md](docs/Tasks.md).

---

## Scope & limitations

Theoker is currently a **single-user, locally-orchestrated** platform — honest about where it
is in its lifecycle:

- **Single-user / flat model.** Multi-tenant workspaces, sharing, and permissions are scoped
  for **V8**, not present today.
- **Local development only.** There is only a health-check test, and no CI/CD or production hardening yet, and there is a
  default `JWT_SECRET`. See the known issues in [Working.md](docs/Working.md).
- **Hosted models.** Indexing, search and chat need an OpenAI key with billing and send text to OpenAI.
- **Binary media deferred.** Images/audio/video ingestion is the V5 milestone; uploading them
  today returns a clear 400.

---

*Built as a full-stack RAG / knowledge-management project. See `docs/` for the detailed
architecture notes, design decisions, and build log.*

## Vector map

Your home folder is read by default, minus everything on the never-read list (narrow it with
`WATCH_FOLDERS` in `.env` or on the Files screen). Press **Build vector map**
on the Files screen, or in `backend/`:

```bash
.venv/bin/python -m scripts.index               # what would be indexed; sends nothing
.venv/bin/python -m scripts.index --run         # documents, notes, web pages
.venv/bin/python -m scripts.index --run --code  # and code
.venv/bin/python -m scripts.search "docker"     # query the vector database
```
