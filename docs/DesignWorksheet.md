# Design worksheet

Order of work: **1. architecture and data, 2. backend, 3. frontend.** Finish a stage's "done when"
line before starting the next.

Scope is now written in [Scope.md](Scope.md); its open questions, and W1–W4 in [Watchdog.md](Watchdog.md), are the ones to settle here.

## How to think about each decision

1. Start from what you want to ask the system, not from the technology.
2. Ask how hard it is to change later. Spend your time on the hard ones.
3. Write one line: what you chose, what you rejected, why.
4. If you can't decide, pick the simplest option that doesn't block changing your mind.

Hard to change: identity of documents, what gets embedded, the embedding model, how users own data.
Easy to change: chunk sizes, chat model, screens, the list of domains.

## Stage 1: architecture and data

### 1a. Use cases (do this first)

Write ten real questions you would ask it, and where each answer lives.

| # | Question | Lives in (file, note, email, Drive) | Needs filters? (date, sender, topic) |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |

These ten later become the test set for search quality.

### 1b. Questions to answer

| Area | Question | Your answer |
|---|---|---|
| Goal | Portfolio, daily use, or a product? | |
| Scale | How many documents and emails in a year? | |
| Freshness | How soon after an email arrives must it be searchable? | |
| Privacy | Is anything never to be sent to OpenAI? | |
| Hosting | Your machine only, or a server? | |
| Domains | Fixed list you edit, or created by the model? | |
| Lifecycle | If an item is deleted at the source, delete it here too? | |

### 1c. Design, in this order

1. **Flows:** draw add, sync, search, chat and delete, one line each.
2. **Components:** which parts run (API, worker, queue, MySQL, pgvector) and who talks to whom.
3. **Data:** entities and relationships (starting point: [DataMapping.md](DataMapping.md)).
4. **Failures:** for each flow, what happens if OpenAI is down or the process dies halfway.

**Done when:** each of the ten questions can be traced from input to answer on your diagram.

## Stage 2: backend

1. API contract: routes, inputs, outputs, errors.
2. Tests for the flows from 1c.
3. Database and migrations.
4. Ingestion: extract, chunk, embed, in a worker.
5. Categorisation.
6. Search, then chat.
7. Connectors, then auth.

Build one thin path through all of it first (a text note: add, store, embed, ask), then widen. It shows
design mistakes while they are still cheap.

**Done when:** tests pass and the ten questions can be answered through the API.

## Stage 3: frontend

One screen per thing you actually do: add, find, ask, check what's stored, manage connections.

**Done when:** you can do all ten without opening the API docs.

## Already decided

- MySQL for data, pgvector for vectors; OpenAI for embeddings and chat.
- Same file kept once; no old versions; only chunk content is embedded; chunking depends on content type.
- Services run individually; Docker and CI/CD come later.
- Login is switched off until auth is built.
- Chat threads are saved; calendar writes need confirmation; code is added at most 10 files at a time.
