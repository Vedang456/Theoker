# Theoker — Engineering Guide (V1)

Theoker is a **Context Discovery Operating System**: capture information, structure it
into Knowledge Objects, search it, and converse with it via RAG.

This file documents how the system is wired and the conventions to follow. Keep it
current when you change architecture or process.

---

## Stack

- **Backend:** FastAPI (Python 3.12), async SQLAlchemy 2.0, Alembic
- **Frontend:** Next.js 16 (App Router) + React 19, TypeScript
- **DB:** PostgreSQL 16 + pgvector (768-dim embeddings)
- **Embeddings:** Ollama `nomic-embed-text` — **local** (768-dim); vectors never leave the machine
- **Chat / reasoning:** hosted OpenAI-compatible gateway (**OpenRouter** by default; free models, key-based) — `services/llm.py`
- **Orchestration:** Docker Compose (`postgres`, `ollama`, `backend`, `frontend`)

> **Split design:** embeddings stay local (Ollama, tiny model, low RAM); chat goes to a hosted
> gateway because large chat models don't fit in local RAM. Only the question + retrieved
> snippets are sent out — raw files and vectors stay local. Configure via `LLM_*` in `.env`.

> ⚠️ The frontend uses **Next.js 16 / React 19**, which differ from older releases.
> Before writing frontend code, read the relevant guide under
> `frontend/node_modules/next/dist/docs/` (see `frontend/AGENTS.md`).

---

## Ecosystem naming convention

Every domain has a name; files are prefixed accordingly. Preserve this when adding code.

| Domain       | Purpose                     | Key files |
|--------------|-----------------------------|-----------|
| **Sentinel** | Auth & security             | `core/sentinel.py`, `api/sentinel_auth.py` |
| **Nexus**    | Personal context            | `api/nexus_knowledge.py`, `api/nexus_conversations.py` |
| **Forge**    | Ingestion (extract→chunk→embed) | `services/forge.py`, `api/forge_upload.py` |
| **Orion**    | Retrieval (keyword/semantic/hybrid) | `services/orion.py`, `api/orion_search.py` |
| **Helios**   | Reasoning (context assembly + RAG) | `services/helios.py`, `api/helios_chat.py` |
| **Ollama**   | Embeddings only (local)     | `services/ollama.py` |
| **LLM**      | Hosted chat (OpenRouter)    | `services/llm.py` |

---

## Data model (V1 — flat, single-user)

```
User
 ├── KnowledgeObject = SOURCE (user_id FK)   # an uploaded file / note (internal)
 │     ├── DocumentChunk (chunk_text + Vector(768))
 │     └── Topic  (many-to-many via knowledge_topics)
 └── Topic = KNOWLEDGE NODE (user_id FK; kind = topic|entity)
       └── summary  # synthesized/assimilated from member sources (kind='topic')

# Chat is NOT modeled — it is ephemeral (see below). No Conversation/Message tables.
```

**Category-centric model (V2.5):** the user-facing "Knowledge Object" is a **category
node** (`Topic`, kind=`topic`), *not* a file. Files are **Sources** (`KnowledgeObject`),
ingested then assimilated into nodes and shown nested underneath. Pipeline: extract →
chunk → embed → LLM enrich (`enrich_knowledge_object` → per-source `summary` + topics +
entities) → link source↔node → `reaggregate_node` synthesizes each node's `summary` from
its member sources (no extra LLM). Enrichment is best-effort (an LLM failure never blocks
ingestion). The raw uploaded file is deleted after extraction **unless** `keep_file=true`
on upload (backup for important docs); extracted text + chunks always remain.

APIs: `GET /nodes` (inbox list), `GET /nodes/{id}` (node + sources), `GET /nodes/graph`
(nodes + co-occurrence edges for the graph view). `GET /topics` lists topics/entities
with counts.

**Deletion model:** nodes are *not* deleted directly — they evolve. The deletable unit is
a **source**: `DELETE /knowledge/{id}` removes a source, re-summarizes each affected node
from its remaining sources, and prunes any node left with zero sources. (`DELETE /nodes/{id}`
still exists for a full-category wipe but is not surfaced in the UI.)

**Graph view:** the inbox has a Graph/List toggle. The Graph is an Obsidian-style
force-directed canvas (`inbox/KnowledgeGraph.tsx`, self-contained — no graph lib) where
blobs are category nodes (size ∝ source count), edges are shared-source co-occurrence;
click a node for its name + summary. Node↔source links are the substrate for V6.

**Chat is ephemeral (not persisted):** the durable value lives in Knowledge Objects /
the Inbox, so chat turns are *not* written to the DB — there are no `Conversation`/`Message`
tables (dropped in migration `e4d5f6a7b8c9`). `POST /chat` returns `{answer, sources}`;
`POST /chat/stream` is the same RAG turn over **Server-Sent Events** for a ChatGPT-style
typewriter UX, emitting `sources` (citations) → many `token` deltas → `done` (or `error`).
Retrieval runs in the request handler (read-only); the streaming generator only forwards
LLM tokens and never touches the DB. The frontend chat is a single in-session thread
(`chat.stream()` in `api.ts`, rendered with a small markdown component + blinking cursor);
"Clear" or a refresh wipes it. Multi-thread history returns only if a real need appears.

> **Pick a small chat model.** Retrieval is local and fast (semantic search ≈ 60 ms); the
> only slow part of a chat turn is the hosted LLM. A giant free model (100B+) can take
> *minutes* per reply, so `LLM_CHAT_MODEL` defaults to a small fast one
> (`nvidia/nemotron-nano-9b-v2:free`, ~seconds). Swap freely, but avoid the huge ones for
> interactive chat.

**Search performance:** `document_chunks.embedding` has an **HNSW** index
(`vector_cosine_ops`, migration `d3c4e5f6a7b8`) matching Orion's `cosine_distance` ranking,
so semantic search is approximate-NN (stays fast as the corpus grows) rather than a
sequential scan + full sort. Orion search functions require `user_id` (no default) so a
query can never accidentally span all users.

**V1 has no `Workspace` table.** Knowledge Objects and Conversations belong directly
to the `User`. Scoping is always derived from `current_user.id` (extracted from the JWT) —
never from a client-supplied owner id. See "Process log" below for why workspaces were removed.

Workspaces are deferred: they only matter once sharing & permissions exist, so the
shared/team version is scoped for **V8 (Team Intelligence)** per `docs/Roadmap.md`.
Do not reintroduce them in V1.

---

## Conventions

- **Auth scoping:** API routes filter by `current_user.id`. Never trust an owner id from
  the request body/query. Use the `_get_owned_*` helper pattern (see `nexus_knowledge.py`,
  `nexus_conversations.py`) to fetch-or-404 with ownership baked into the `WHERE`.
- **DB sessions:** request handlers use the `get_db` dependency (commits on success,
  rolls back on error). Background tasks (Forge pipeline) open their **own**
  `async_session()` and commit explicitly — they outlive the request.
- **Pydantic v2** with `model_config = {"from_attributes": True}` for response models.
- **Schemas** mirror the model fields; expose `user_id`, not internal joins.

---

## Frontend

- API client: `src/lib/api.ts` — all backend calls go through `request()`; JWT pulled from
  `localStorage` (`theoker_token`).
- Auth state: `src/lib/auth-context.tsx`.
- **Theme:** `src/lib/theme-context.tsx` provides light/dark via a `data-theme` attribute on
  `<html>`. An inline `themeInitScript` in `app/layout.tsx` applies the stored/system theme
  **before paint** (no flash). Toggle lives in the OS top bar. All colors are CSS variables
  in `globals.css` under `:root`/`[data-theme="dark"]` and `[data-theme="light"]` — use the
  tokens (`var(--bg-card)`, `var(--text-primary)`, …), never hard-coded colors, so both
  themes stay correct.
- **OS-style shell:** `app/dashboard/layout.tsx` renders a desktop metaphor — a translucent
  top menu bar (logo, active app, clock, theme toggle, user), and a "window" with
  traffic-light controls containing a dock-style sidebar + scrollable content. OS chrome
  tokens (`--desktop-bg`, `--window-shadow`, `--dock-bg`, …) live in `globals.css`.

---

## Run it

```bash
# 1. Start everything (backend auto-runs `alembic upgrade head` on boot)
docker compose up --build

# 2. Pull the embedding model ONCE (~274 MB; not auto-pulled). Until this is done,
#    search and chat-retrieval 404 with "model not found".
docker compose exec ollama ollama pull nomic-embed-text

# 3. Add your OpenRouter key for chat, then restart the backend:
#    edit .env → LLM_API_KEY=sk-or-...   (free models: https://openrouter.ai/models?max_price=0)
docker compose restart backend
```

**Supported uploads:** text-extractable files — PDF, DOCX, ODT, RTF, TXT, MD, CSV/TSV, JSON,
YAML, XML, HTML, and common source-code files (mapped to a normalized `type` by Forge in
`services/forge.py` → `EXTENSION_TYPE_MAP`). Images / audio / video are deferred to the
Multimodal milestone (Roadmap V5); uploading them returns a clear 400.

- Frontend: http://localhost:3000   ·   API + Swagger: http://localhost:8000/docs
- Postgres is exposed on host port **5433** (container 5432) to avoid local conflicts.

### Database reset

The schema is delivered as a single initial Alembic migration
(`backend/alembic/versions/6dedda0226c7_initial_schema.py`). If the migration revision
changes, reset the volume (destroys all data — fine for local V1):

```bash
docker compose down -v && docker compose up --build
```

---

## Process log

### Flattening V1 — removed Workspaces (2026-06-17)
For a single-user V1, workspaces added friction without value. We removed the concept end to
end: dropped `models/workspace.py`, `schemas/workspace.py`, `api/nexus_workspaces.py` and the
`/workspaces` router; moved the `workspace_id` FK on `KnowledgeObject` and `Conversation` to a
direct indexed `user_id` FK; switched all routes/services (Forge, Orion, Helios, Nexus) to scope
by `current_user.id`; and rewrote the initial migration to the flat schema (requires a volume
reset). Frontend: deleted `workspace-context.tsx`, stripped `workspace_id` from `api.ts` and all
dashboard pages.

Same pass: made the backend auto-run migrations on startup, documented the required Ollama model
pull, and rebuilt the dashboard as an OS-style shell with a light/dark theme toggle.
