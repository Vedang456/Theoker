# Theoker: current working condition

This is what exists. Where it is heading: [Scope.md](Scope.md).

Checked on 2026-12-28 after the move to OpenAI (uncommitted, on top of `662e4a2`), with each service run
on its own (no Docker Compose).

## 1. Status

| Part | State | How it was checked |
|---|---|---|
| Postgres 16 + pgvector | Works | Migrations applied; `alembic check` clean |
| OpenAI embeddings (`text-embedding-3-small`) | Works | Ingestion, search, re-embed script |
| Chat and enrichment (`gpt-6-luna`) | Works | Real calls with synthetic data; answer quality not evaluated |
| Backend API | Works | Every route below called once or more |
| Frontend | Works | `eslint`, `tsc`, `next build`; main flows clicked through before the OpenAI switch (no frontend change since) |
| Vision masking | Works on every OpenAI call | tests; end-to-end with a stand-in for OpenAI |
| Watchdog | Files screen: list, preview, load, release | browser run with a stand-in for OpenAI |
| Flow screen | Dry run and live activity | same browser run |
| WebWatchdog, WebVision | Skeletons, not used by the app | tests only |
| Automated tests | Health check and module tests | `backend/tests/`, `pytest` |

## 2. API

All routes except `/health`, register and login need `Authorization: Bearer <token>`.
"UI" means the current frontend calls it.

| Method and path | Handler | What it does | UI |
|---|---|---|---|
| `GET /health` | `health_check` | Liveness | no |
| `POST /auth/register` | `register` | Create account (409 if email exists) | yes |
| `POST /auth/login` | `login` | Return JWT | yes |
| `GET /auth/me` | `me` | Current user | yes |
| `POST /knowledge` | `create_note` | Create note, ingest in background | yes |
| `GET /knowledge?type=&topic_id=` | `list_knowledge` | List sources | no |
| `GET /knowledge/uncategorized` | `list_uncategorized` | Sources in no node | yes |
| `GET /knowledge/{id}` | `get_knowledge` | One source | no |
| `PATCH /knowledge/{id}` | `update_knowledge` | Edit; re-ingest if content changes | no |
| `POST /knowledge/{id}/reprocess` | `reprocess_knowledge` | Re-run ingestion | yes |
| `DELETE /knowledge/{id}` | `delete_knowledge` | Delete source, update nodes | yes |
| `POST /upload` | `upload_file` | Upload file (`keep_file`, `title`), ingest in background | yes |
| `GET /upload/{id}` | `get_upload_status` | Ingestion status | no |
| `DELETE /upload/{id}` | `delete_upload` | Delete uploaded source | no |
| `GET /nodes` | `list_nodes` | Category nodes | yes |
| `GET /nodes/graph` | `knowledge_graph` | Nodes and shared-source edges | no |
| `GET /nodes/{id}` | `get_node` | Node and its sources | yes |
| `GET /nodes/{id}/graph` | `node_subgraph` | Sources linked by shared entities | no |
| `DELETE /nodes/{id}` | `delete_node` | Delete node and sources that belong only to it | no |
| `GET /topics?kind=` | `list_topics` | Topics and entities with counts | no |
| `POST /topics/normalize?dry_run=&threshold=` | `normalize` | Merge similar topics | yes |
| `GET /search?query=&mode=` | `search` | `keyword`, `semantic` or `hybrid` (default) | **no** |
| `GET /vectors/map?neighbours=` | `vector_map` | Stored chunks projected to 2-D, with nearest-neighbour links (newest 1,000) | yes |
| `POST /chat` | `chat` | Answer with sources | no |
| `POST /chat/stream` | `chat_stream` | SSE: `sources`, `token`, then `done` or `error` | yes |

**Auth is currently off** (`AUTH_ENABLED=false`): no token is needed, every request acts as one local
user, `/auth/register` and `/auth/login` return 403, and requests from other origins are refused.
`GET /auth/config` reports the setting. There is no OAuth.

## 3. External calls

| From | To | When | What is sent |
|---|---|---|---|
| `embeddings.embed_texts` / `embed_text` | OpenAI `/v1/embeddings` | Ingestion, search, chat, topic merge | Every chunk, query and topic name |
| `llm.chat_completion` | OpenAI `/v1/chat/completions` | Enrichment, `/chat` | Enrichment: **first 4,000 characters of the source** and up to 50 topic names. Chat: question and 5 chunks |
| `llm.chat_completion_stream` | OpenAI `/v1/chat/completions` | `/chat/stream` | Question and 5 chunks |

## 4. Call flows

**Note:** `create_note` → `_run_forge_pipeline` → `forge_knowledge_object` → `chunk_text` → `embed_texts`
(batched) → `enrich_knowledge_object` → `chat_completion` → `_attach_topic` → `reaggregate_node`

**Upload:** `upload_file` → `save_uploaded_file` → `_run_forge_upload_pipeline` →
`extract_text_from_file` → `forge_knowledge_object` (as above) → raw file removed unless `keep_file`

**Search:** `search` → `orion_keyword_search` / `orion_semantic_search` / `orion_hybrid_search`

**Chat:** `chat_stream` → `helios_stream_answer` → `helios_assemble_context` → `orion_semantic_search`
→ `helios_build_prompt` → `chat_completion_stream`

**Delete:** `delete_knowledge` / `delete_upload` → `prune_or_reaggregate_nodes`

## 5. Backend functions

| File | Function | Purpose |
|---|---|---|
| `core/sentinel.py` | `hash_password`, `verify_password` | bcrypt |
| | `create_access_token`, `decode_access_token` | JWT |
| `core/deps.py` | `get_db`, `get_current_user` | Request dependencies |
| `db/session.py` | `get_session` | Commit or roll back per request |
| `services/forge/` | `extract_text_from_{pdf,docx,odt,rtf,plaintext,file}` | Text extraction |
| | `chunk_text` | 512 words, 64 overlap, 6,000-character cap |
| | `_parse_enrichment_json`, `_clean_labels` | Clean LLM output |
| | `_attach_topic` | Upsert topic and link it |
| | `reaggregate_node` | Rebuild node summary (no LLM) |
| | `prune_or_reaggregate_nodes` | Node upkeep after delete |
| | `enrich_knowledge_object` | Summary, topics, entities |
| | `forge_knowledge_object` | Ingestion pipeline |
| | `save_uploaded_file` | Write upload to disk |
| `services/orion.py` | `orion_{keyword,semantic,hybrid}_search` | Retrieval, scoped by user |
| `api/orion_vectors.py` | `vector_map`, `project_2d`, `nearest_pairs` | Vector map data (PCA, cosine neighbours) |
| `services/helios.py` | `helios_assemble_context`, `helios_build_prompt` | Context and prompt |
| | `helios_generate_answer`, `helios_stream_answer` | RAG answer |
| | `_results_to_sources` | Citations |
| `services/llm.py` | `chat_completion`, `chat_completion_stream`, `LLMError` | Hosted chat |
| | `_extract_error_message`, `_extract_error_message_bytes` | Provider errors |
| `services/embeddings.py` | `embed_texts`, `embed_text`, `EmbeddingError` | Batched embeddings with retries |
| `scripts/reembed.py` | `main` | Fill chunks that have no vector |
| `services/curator.py` | `normalize_topics`, `merge_topics`, `_cosine` | Topic merging |
| `api/*.py` helpers | `_to_response`, `_get_owned_knowledge`, `_node_list`, `_get_owned_node`, `_sse` | Response and ownership helpers |

## 6. Frontend

Pages: `/`, `/login`, `/register`, `/dashboard/inbox`, `/dashboard/vectors`, `/dashboard/chat`. There is no Home screen: `/` and
`/dashboard` redirect to the inbox, and the sidebar is the navigation.
Adding happens in one capture dialog (`dashboard/capture/Capture.tsx`): sidebar **+ Add**, the N key, or
drop or paste anywhere. There is no search page. All backend calls live in `frontend/src/lib/api.ts`; the JWT is kept in
`localStorage` as `theoker_token`.

## 7. Phase 0 changes (2026-12-28)

| Change | Where |
|---|---|
| Enrichment failures are logged and saved as `metadata.enrichment_error`; a successful retry clears it | `services/forge/` |
| Upload pipeline failures are logged | `api/forge_upload.py` |
| HNSW index declared on the model | `models/document_chunk.py` |
| Root `.env` is loaded from any directory; defaults point to localhost | `core/config.py`, `.env`, `.env.example` |
| Compose sets its own container hostnames (file validated, not run) | `docker-compose.yml` |
| Lint fixes: theme, session restore, inbox loading, graph drill-down | `frontend/src` |

### Move to OpenAI

| Change | Where |
|---|---|
| Ollama removed; batched OpenAI embeddings client with retries | `services/embeddings.py` |
| `vector(768)` to `vector(1536)` (clears old vectors) | migration `f5e6a7b8c9d0` |
| Chat defaults to OpenAI and uses `OPENAI_API_KEY` when `LLM_API_KEY` is unset | `core/config.py`, `services/llm.py` |
| Chunks are embedded before old ones are deleted | `services/forge/` |
| Provider failures on search and chat return 502 with the reason; empty chat messages return 422 | `main.py`, `schemas/chat.py` |

## Changes on 2026-12-29

- Forge is split into `extract.py`, `chunk.py`, `categorise.py` and `pipeline.py`.
- Every OpenAI call is masked. Passages are sent as `[1]`, `[2]` without titles.
- Keyword search matches any meaningful word and ranks by how many match.
- Chat answers general questions, marked, with no sources; context is capped at 8,000 tokens.
- Content embedded before this change was sent unmasked and keeps its old vectors.

## Watchdog and Flow routes (local, auth off only)

| Method and path | What it does |
|---|---|
| `GET /watchdog` | Catalog with each file's state |
| `POST /watchdog/suggest` | Watched files matching a question; sends nothing |
| `POST /watchdog/preview` | What loading would send; sends nothing |
| `POST /watchdog/load` | Load after `approved: true` |
| `POST /watchdog/release` | Delete Theoker's copy only |
| `GET /flow/status`, `GET /flow/events` | Counts and recent activity |
| `POST /flow/simulate` | Dry run; no OpenAI call, nothing stored |

The landing page is now `/dashboard/flow`.

## 8. Known issues

Each has a task in [Tasks.md](Tasks.md).

**Observed**
- Topic merging at the 0.78 threshold misses some duplicates (`Database` / `Databases` scores 0.70).

**From reading the code**
- Ingestion jobs run in-process and are lost if the backend restarts.
- Uploads have no size limit and are read fully into memory.
- `JWT_SECRET` has a built-in default; the CORS origin is hard-coded.
- Re-ingesting an edited source does not clean up topics it no longer has.
