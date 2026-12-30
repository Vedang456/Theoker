# Theoker — Engineering Guide (V1)

Theoker is a personal assistant over your own files, mail and calendar: ask, and get the
information with a citation. Direction and rules: `docs/Scope.md`. Target design:
`docs/Architecture.md`. Work order: design, then backend, then frontend.

The sections below describe the code **as built today**. Where `docs/Scope.md` differs (saved chat
threads, general answers, usage limits, calendar writes), Scope is the direction and the code has not
caught up.

This file documents how the system is wired and the conventions to follow. Keep it
current when you change architecture or process.

---

## Stack

- **Backend:** FastAPI (Python 3.12), async SQLAlchemy 2.0, Alembic
- **Frontend:** Next.js 16 (App Router) + React 19, TypeScript
- **DB:** PostgreSQL 16 + pgvector (1536-dim embeddings)
- **Embeddings:** OpenAI `text-embedding-3-small` (1536-dim) — `services/embeddings.py`
- **Chat / reasoning:** OpenAI `gpt-6-luna` by default (any OpenAI-compatible gateway) — `services/llm.py`
- **Orchestration:** Docker Compose (`postgres`, `backend`, `frontend`) — not in use until CI/CD

> **Decided 2026-12-28:** application data moves to MySQL; PostgreSQL + pgvector holds vectors only
> (`docs/Tasks.md`, phase 2). Not built yet.

> **What leaves the machine:** indexed text and queries (embeddings), the first 4,000 characters of
> each source (enrichment), question plus snippets (chat). Configure via `OPENAI_*` / `LLM_*` in `.env`.

---

## Ecosystem naming convention

Every domain has a name, used for its folder under `app/api/`. Preserve this when adding code.

| Domain       | Purpose                     | Key files |
|--------------|-----------------------------|-----------|
| **Sentinel** | Auth & security             | `core/sentinel.py`, `api/sentinel/` |
| **Nexus**    | Personal context            | `api/nexus/` |
| **Forge**    | Ingestion (extract→chunk→embed) | `services/forge/`, `api/forge/` |
| **Orion**    | Retrieval (keyword/semantic/hybrid) | `services/orion.py`, `api/orion/` |
| **Helios**   | Reasoning (context assembly + RAG) | `services/helios.py`, `api/helios/` |
| **Watchdog** | Catalog of local files, loaded on request (skeleton) | `watchdog/` |
| **WebWatchdog** | Notes, mail, calendar (skeleton) | `webwatchdog/` |
| **Vision**   | Masking for local files; shared core masks everything sent to OpenAI | `vision/` |
| **WebVision** | Masking for web content (not used by the app yet) | `webvision/` |
| **Roadrunner** | GPU acceleration; all GPU work goes here (empty) | `roadrunner/` |
| **Embeddings** | OpenAI embeddings       | `services/embeddings.py` |
| **LLM**      | Chat and enrichment         | `services/llm.py` |

---

## Data model (V1 — flat, single-user)

```
User
 ├── KnowledgeObject = SOURCE (user_id FK)   # an uploaded file / note (internal)
 │     ├── DocumentChunk (chunk_text + Vector(1536))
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

**Vector Map:** `/dashboard/vectors` draws one dot per file (mean of its chunk vectors), placed by PCA then
t-SNE (`services/vector_map.py`), with filters, colouring by topic, folder or type, and a file list below.

**Topics:** built by grouping file vectors (`services/topics.py`). A map update builds them the first time and
afterwards places new files in the closest one (no AI call); **Rebuild topics** on Knowledge regroups all.

**Adding knowledge:** files come from the watched folders: the **Build vector map** button or
`scripts/index.py` (`watchdog/indexer.py`). It never runs on its own. The upload API remains but has no
screen. Move and rename go through `POST /watchdog/move` and `/watchdog/rename` (`watchdog/relocate.py`).

**Chat is ephemeral today (saved threads are planned):** today the durable value lives in Knowledge Objects /
the Inbox, so chat turns are *not* written to the DB — there are no `Conversation`/`Message`
tables (dropped in migration `e4d5f6a7b8c9`). `POST /chat` returns `{answer, sources}`;
`POST /chat/stream` is the same RAG turn over **Server-Sent Events** for a ChatGPT-style
typewriter UX, emitting `sources` (citations) → many `token` deltas → `done` (or `error`).
Retrieval runs in the request handler (read-only); the streaming generator only forwards
LLM tokens and never touches the DB. The frontend chat is a single in-session thread
(`chat.stream()` in `api.ts`, rendered with a small markdown component + blinking cursor);
"Clear" or a refresh wipes it. Saved threads are now in scope (`docs/Scope.md`).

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

- **Auth is switched off for now** (`AUTH_ENABLED=false`): `get_current_user` returns one local user.
  Keep routes scoped by `current_user.id` so turning auth back on needs no route changes.

- **Auth scoping:** API routes filter by `current_user.id`. Never trust an owner id from
  the request body/query. Use the `_get_owned_*` helper pattern (see `api/nexus/knowledge.py`) to fetch-or-404 with ownership baked into the `WHERE`.
- **DB sessions:** request handlers use the `get_db` dependency (commits on success,
  rolls back on error). Background tasks (Forge pipeline) open their **own**
  `async_session()` and commit explicitly — they outlive the request.
- **Pydantic v2** with `model_config = {"from_attributes": True}` for response models.
- **Schemas** mirror the model fields; expose `user_id`, not internal joins.

---

## Skeleton packages

`app/vector_store/` and `app/worker/` hold only a docstring. WebWatchdog is a skeleton. Watchdog is served by `api/watchdog/`; never set `source_path` on its
sources, because Forge deletes that file after ingestion.

**Flow screen:** modules report what they did through `app/core/flow.py` (in memory). Record only counts,
names and masked text. A new module needs an entry in `frontend/src/app/dashboard/flow/modules.ts`, with an
honest working / partial / planned state.

**Outgoing rule:** only `services/llm.py` and `services/embeddings.py` call OpenAI, and both mask through
`app/vision/core.py`. Never add another caller (`tests/test_outgoing.py` fails if you do). Helios sends
numbered passages without titles, and marks general-knowledge answers, which show no sources.
Put new code of that kind there. Tests live in `backend/tests/` (`.venv/bin/pytest`).

## Code layout

- Backend: routes are thin and grouped by domain (`app/api/<domain>/`), request models in `app/schemas/`,
  logic in `app/watchdog/` and `app/services/`. Watchdog refusals raise `WatchdogError`; `main.py` turns
  them into responses.
- Frontend: pages in `src/app/`, shared pieces in `src/components/<area>/`, one API file per domain in
  `src/lib/api/`. The frontend displays and sends requests; rules (what can be done, warnings, groupings)
  come from the backend.

## Frontend

- API client: `src/lib/api/` — all backend calls go through `request()`; JWT pulled from
  `localStorage` (`theoker_token`).
- Auth state: `src/lib/auth-context.tsx`.
- **Theme:** `src/lib/theme-context.tsx` provides light/dark via a `data-theme` attribute on
  `<html>`. An inline `themeInitScript` in `app/layout.tsx` applies the stored/system theme
  **before paint** (no flash). Toggle lives in the OS top bar. All colors are CSS variables
  in `globals.css` under `:root`/`[data-theme="dark"]` and `[data-theme="light"]` — use the
  tokens (`var(--bg-card)`, `var(--text-primary)`, …), never hard-coded colors, so both
  themes stay correct.
- **Shell:** `app/dashboard/layout.tsx` is a plain top bar and sidebar; each sidebar item says what its
  screen does. The landing page is `/dashboard/flow`.

---

## Run it

**Do not use `docker compose` for now.** Run each service on its own; commands are in `README.md`.
Compose returns with CI/CD (`docs/Tasks.md`, phase 7). Current state is in `docs/Working.md`, schema in
`docs/Database.md`, plan in `docs/Tasks.md`.

**Supported uploads:** text-extractable files — PDF, DOCX, ODT, RTF, TXT, MD, CSV/TSV, JSON,
YAML, XML, HTML, and common source-code files (mapped to a normalized `type` by Forge in
`services/forge/extract.py` → `EXTENSION_TYPE_MAP`). Images / audio / video are deferred to the
Multimodal milestone (Roadmap V5); uploading them returns a clear 400.

- Frontend: http://localhost:3000   ·   API + Swagger: http://localhost:8000/docs
- Postgres is exposed on host port **5433** (container 5432) to avoid local conflicts.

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
