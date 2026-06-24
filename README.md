# Theoker

> A **Context Discovery platform** — capture information from any document, let an LLM
> structure it into an evolving knowledge graph, then search it and converse with it via
> retrieval-augmented generation (RAG).

Theoker turns a pile of files and notes into **category-based Knowledge Objects** that
assimilate information across sources, and a **Helios** chat agent that answers questions
grounded *only* in your own knowledge base — ChatGPT-style, but over your documents instead
of the open web.

**Stack:** FastAPI · Next.js 16 / React 19 · PostgreSQL + pgvector · Ollama (local embeddings)
· OpenRouter (hosted chat) · Docker Compose

**Status:** **V2 — Knowledge Modeling — complete.** V3–V8 are scoped below as future work.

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
- [Roadmap](#roadmap)
- [Scope & limitations](#scope--limitations)

---

## What it does

| Capability | Description |
|---|---|
| **Multi-format ingestion** | Upload PDF, DOCX, ODT, RTF, TXT, MD, CSV/TSV, JSON, YAML, XML, HTML, and common source-code files. Text is extracted, chunked, and embedded. Binary media (images/audio/video) is deferred to V5. |
| **Local vector embeddings** | Chunks are embedded with Ollama `nomic-embed-text` (768-dim) **on your machine** — vectors never leave the host. |
| **Semantic / keyword / hybrid search** | pgvector cosine similarity (HNSW-indexed), ILIKE keyword search, or a weighted hybrid of both. |
| **LLM knowledge modeling (V2)** | Each source is enriched by an LLM into a **summary**, plus **topics** and **entities** — auto-tagging with no manual effort. |
| **Evolving category nodes** | Topics become **Knowledge Nodes** whose summaries are re-synthesized from all member sources. Add a file and related nodes grow; delete a source and they re-summarize or disappear. |
| **Knowledge graph** | An Obsidian-style, force-directed canvas (hand-rolled, no graph library) where nodes are categories sized by source count and edges are shared-source co-occurrence. |
| **Streaming RAG chat** | The **Helios** agent retrieves the most relevant chunks and answers with inline citations, streamed token-by-token over Server-Sent Events (typewriter UX, markdown rendering). Chat is **ephemeral** — the durable value is the knowledge base, not the transcript. |
| **OS-style UI** | A desktop-metaphor shell (top menu bar, window chrome, dock sidebar) with a no-flash light/dark theme toggle. |

---

## Architecture

Theoker uses an internal **ecosystem naming convention** — each domain owns a clear slice of
the system, and files are prefixed accordingly.

| Domain | Responsibility | Key files |
|---|---|---|
| **Sentinel** | Auth & security (JWT, password hashing) | `core/sentinel.py`, `api/sentinel_auth.py` |
| **Nexus** | Personal context (knowledge, topics, nodes) | `api/nexus_knowledge.py`, `api/nexus_topics.py`, `api/nexus_nodes.py` |
| **Forge** | Ingestion: extract → chunk → embed → enrich | `services/forge.py`, `api/forge_upload.py` |
| **Orion** | Retrieval (keyword / semantic / hybrid) | `services/orion.py`, `api/orion_search.py` |
| **Helios** | Reasoning (context assembly + RAG) | `services/helios.py`, `api/helios_chat.py` |
| **Ollama** | Local embeddings | `services/ollama.py` |
| **LLM** | Hosted chat (OpenRouter) | `services/llm.py` |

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

    Forge -->|embed| Ollama[(Ollama<br/>nomic-embed-text<br/>local)]
    Forge -->|enrich: topics/entities/summary| LLM[(OpenRouter<br/>hosted chat)]
    Helios -->|retrieve| PG[(PostgreSQL<br/>+ pgvector)]
    Helios -->|generate| LLM
    Orion --> PG
    Forge --> PG
```

> **Split design:** embeddings stay **local** (tiny model, low RAM, vectors never leave the
> machine); chat goes to a **hosted** gateway because large chat models don't fit in local
> RAM. Only the question + retrieved snippets are sent out — raw files and vectors stay local.

---

## The RAG pipeline

**Ingestion (Forge):**

```mermaid
flowchart LR
    A[Upload / Note] --> B[Extract text]
    B --> C[Chunk<br/>512 words / 64 overlap]
    C --> D[Embed each chunk<br/>Ollama 768-dim]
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
 │     ├── DocumentChunk (chunk_text + Vector(768))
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
- **Embeddings:** Ollama `nomic-embed-text` (local, 768-dim)
- **Chat / reasoning:** any OpenAI-compatible gateway — **OpenRouter** by default (free models)
- **Orchestration:** Docker Compose — `postgres`, `ollama`, `backend`, `frontend`

---

## Getting started

### Prerequisites
- Docker + Docker Compose
- An [OpenRouter API key](https://openrouter.ai/keys) (free) for chat

### Run it

```bash
# 1. Copy env template and add your OpenRouter key
cp .env.example .env
#    edit .env → LLM_API_KEY=sk-or-...   (pick a free model at https://openrouter.ai/models?max_price=0)

# 2. Start everything (backend auto-runs `alembic upgrade head` on boot)
docker compose up --build

# 3. Pull the embedding model ONCE (~274 MB; not auto-pulled).
#    Until this is done, search and chat-retrieval return "model not found".
docker compose exec ollama ollama pull nomic-embed-text

# 4. If you added the key after step 2, recreate the backend so it picks it up:
docker compose up -d --force-recreate backend
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| API + Swagger docs | http://localhost:8000/docs |
| Postgres | host port **5433** (container 5432) |

> **Tip — pick a small chat model.** Retrieval is local and fast (semantic search ≈ 60 ms);
> the only slow part of a chat turn is the hosted LLM. A giant free model (100B+) can take
> *minutes* per reply, so `LLM_CHAT_MODEL` defaults to a small, fast one
> (`nvidia/nemotron-nano-9b-v2:free`, ~seconds).

### Database reset

The schema is delivered as Alembic migrations applied on boot. To wipe all data locally:

```bash
docker compose down -v && docker compose up --build
```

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
| `GET` | `/search` `?query=&mode=keyword\|semantic\|hybrid` | Retrieval |
| `POST` | `/chat` | RAG answer + citations (ephemeral) |
| `POST` | `/chat/stream` | RAG answer streamed over SSE |

---

## Project structure

```
.
├── backend/
│   ├── main.py                  # FastAPI entrypoint + router wiring
│   ├── alembic/                 # migrations (auto-applied on boot)
│   └── app/
│       ├── core/                # config, deps, sentinel (auth)
│       ├── db/                  # async engine + session
│       ├── models/              # SQLAlchemy models
│       ├── schemas/             # Pydantic v2 schemas
│       ├── services/            # forge, orion, helios, ollama, llm, curator
│       └── api/                 # route handlers (ecosystem-prefixed)
├── frontend/
│   └── src/
│       ├── lib/                 # api client, auth + theme context
│       └── app/                 # App Router pages (dashboard, inbox, chat, auth)
├── docs/                        # architecture, roadmap, decisions, build log
├── docker-compose.yml
└── .env.example
```

---

## Engineering highlights

A few decisions worth calling out:

- **Local-vs-hosted split** — embeddings run locally (privacy + RAM), chat runs hosted
  (model size). Only the question and retrieved snippets ever leave the machine.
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

## Roadmap

| Version | Theme | Status |
|---|---|---|
| **V1** | **Knowledge Foundation** — auth, notes, file uploads, semantic search, AI chat, Docker | ✅ Complete |
| **V2** | **Knowledge Modeling** — topic extraction, entity extraction, auto-tagging, summaries, Knowledge Object enrichment | ✅ **Complete (this release)** |
| **V3** | **Desktop Platform** — Tauri app, local storage, offline support | 🔜 Future |
| **V4** | **OS Integration** — folder monitoring, automatic indexing, file watchers | 🔜 Future |
| **V5** | **Multimodal Intelligence** — OCR, audio transcription, video understanding, screenshot processing | 🔜 Future |
| **V6** | **Context Discovery Engine** — knowledge relationships, concept linking, context assembly, knowledge-centric retrieval | 🔜 Future |
| **V7** | **Memory Engine** — memory snapshots, context evolution, historical reasoning | 🔜 Future |
| **V8** | **Team Intelligence** — shared workspaces, team knowledge, permissions, organizational context | 🔜 Future |

V2 deliberately lays the substrate for later milestones — the source↔node links are the
foundation for V6's context-discovery engine, and the ingestion pipeline is built to extend
to multimodal inputs in V5.

---

## Scope & limitations

Theoker is currently a **single-user, locally-orchestrated** platform — honest about where it
is in its lifecycle:

- **Single-user / flat model.** Multi-tenant workspaces, sharing, and permissions are scoped
  for **V8**, not present today.
- **Local/dev deployment.** Ships with a development `JWT_SECRET` and Docker-Compose
  orchestration; production hardening (secret rotation, managed Postgres, CI/CD) is future work.
- **Free-tier hosted chat.** Default models are free OpenRouter tiers, which can rate-limit;
  swap `LLM_CHAT_MODEL` for any OpenAI-compatible model.
- **Binary media deferred.** Images/audio/video ingestion is the V5 milestone; uploading them
  today returns a clear 400.

---

*Built as a full-stack RAG / knowledge-management project. See `docs/` for the detailed
architecture notes, design decisions, and build log.*
