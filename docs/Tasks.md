# Theoker tasks

Goal: [Scope.md](Scope.md). Order: **design, then backend, then frontend**
([DesignWorksheet.md](DesignWorksheet.md)). Docker Compose and CI/CD come in phase 7.

## Decided

- OpenAI for embeddings (`text-embedding-3-small`) and default chat (`gpt-6-luna`). No other model provider.
- Theoker limits its own use of the OpenAI key.
- MySQL for application data, PostgreSQL + pgvector for vectors only.
- Chat threads are saved. Folder ingestion for documents; code file by file, 10 at a time.
- Calendar may write after confirmation; Gmail is read-only.

- Watchdog watches chosen folders; files load on demand within space and context limits.

- Sign-in is with Google; no mobile OTP for now.

Open questions Q3–Q5 are in [Scope.md](Scope.md). The plan assumes the suggested answers.

## Priorities (2026-12-29)

| Priority | Work |
|---|---|
| **P0** | Take in and work with local data: Watchdog, secured by Vision |
| **P1** | Notes from a phone: Notion through WebWatchdog, secured by WebVision |
| Later | Gmail, then calendar |

Skeletons for all four modules exist with tests. Priorities override the phase order below.

### P0
- [x] Route every OpenAI call through Vision
- [x] Watchdog in the app: list, preview, approve, load, release; never-send folders
- [x] Flow screen: dry run and live activity
- [ ] Sent log; never-send for uploads and web items
- [ ] Store the catalog; watch for changes; local keyword index
- [ ] Ask-to-load in the app; space and context limits

### P1
- [ ] Notion connector: read the shared Daily page or database
- [ ] Catalog, ask-to-load and WebVision on the way to OpenAI
- [ ] Writing back to Notion, with confirmation

## Phase 0: healthy current app (done)

- [x] Run services individually; document behaviour and database
- [x] Move embeddings and chat to OpenAI; remove Ollama
- [x] Fix lint errors, enrichment error logging, `.env` loading, HNSW declaration
- [x] Login switched off until real sign-in exists (`AUTH_ENABLED=false`)
- [x] Package skeletons and a first backend test

## Phase 1: design (current)

- [ ] Write ten real questions (worksheet 1a)
- [ ] Answer Q3–Q5 and W1–W4 ([Watchdog.md](Watchdog.md))
- [ ] Flows: add, sync, search, chat, act, delete
- [ ] Final schema, including threads, messages, personal context and connections
- [ ] API contract

## Phase 2: foundation

- [ ] One thin path: add a note, store, embed, ask
- [x] Vision: masking on every OpenAI call, with tests (never-send rules still to wire in)
      ([Vision.md](Vision.md))
- [ ] Usage limits and usage log ([UsageLimits.md](UsageLimits.md))
- [ ] Test database; tests for ownership, ingestion, search, delete
- [ ] MySQL: async driver, models, Alembic history, port Postgres-only parts
- [ ] Vector store module with its own migrations; idempotent index and delete jobs; reconcile command
- [ ] Type-aware chunking with section and page positions
- [ ] Ingestion in a Redis-backed worker with retries
- [ ] Upload size limit; folder upload; 10-file limit for source code

## Phase 3: search and assistant window

- [ ] Evaluation set from the ten questions; record a baseline
- [ ] MySQL `FULLTEXT` plus vector search, fused and reranked; filters for source, date, sender
- [ ] Saved threads with per-thread context loading
- [x] General answers marked separately from cited ones
- [ ] Personal context you can view and edit
- [ ] LangChain loaders and retrievers; Langfuse tracing; Ragas evaluation

## Phase 3b: Watchdog

- [ ] Watch chosen folders with an ignore list; catalog and local keyword index
- [ ] Register the agent with the backend so only it can send files
- [ ] Load on demand; show what was loaded; pin
- [ ] Space limit with least-recently-used release; context limit per question
- [ ] Handle changed, moved and deleted files, and catch up after being off

## Phase 4: sign-in

- [ ] Google sign-in; require a real `JWT_SECRET`; configurable CORS
- [ ] Refresh tokens, revocation, HttpOnly cookie, rate limit
- [ ] Move the local user's data to the first real account

## Phase 5: Gmail (WebWatchdog)

- [ ] Google Cloud project for one account (yours), not left in "Testing" status
- [ ] OAuth with encrypted tokens and disconnect (deletes synced data)
- [ ] WebWatchdog: mail catalog from change history; load bodies and attachments on demand ([WebWatchdog.md](WebWatchdog.md))
- [ ] Citations with a link to the message; sync status in the UI
- [ ] Treat mail as untrusted input (prompt injection)

## Phase 6: calendar and tools

- [ ] LangGraph agent that chooses between search, live tools and general knowledge
- [ ] Calendar over MCP: read, then create, change, delete with confirmation
- [ ] Expose Theoker search as an MCP server with authentication

## Phase 7: CI/CD and Docker

- [ ] CI: lint, types, tests, migration check, evaluation smoke test
- [ ] Dockerfiles and Compose (add MySQL, Redis, worker); production config and backups

## Later

Mobile OTP, Drive, Slack, Notion, images and audio, desktop app, teams.

## Whole-computer index (measured 2026-12-29)

27,614 files, about 71,500 chunks and 54 million tokens. With OpenAI embeddings it is limited by the
account's 1 million tokens per minute, so about an hour; a GPU would not speed it up. GPU work, such as a
local embedding model, belongs to **Roadrunner** (`backend/app/roadrunner/`).

- [x] Bulk indexer: documents and notes first, resumable, within the rate limit, no per-file summaries
- [x] Raise the space limit (about 650 MB needed)
- [x] Never re-index on its own: show "vector map is out of date" with counts of new, changed and deleted
      files, and update only when asked
- [x] An update embeds only new and changed files, and removes deleted ones
