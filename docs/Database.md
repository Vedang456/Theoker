# Theoker database (current)

PostgreSQL 16 with `vector` (0.8.7 in the current image). Alembic head: `f5e6a7b8c9d0`.
The schema below was read from a freshly migrated database on 2026-12-28.

**Data:** the local `theoker` database is new and empty. No earlier Theoker database volume was found
on this machine.

> **Planned, not built:** application data moves to MySQL; PostgreSQL + pgvector will hold vectors only.
> This page describes what runs today. See [Tasks.md](Tasks.md), phase 2.

## Relationships

```mermaid
erDiagram
    users ||--o{ knowledge_objects : owns
    users ||--o{ topics : owns
    knowledge_objects ||--o{ document_chunks : "split into"
    knowledge_objects ||--o{ knowledge_topics : tagged
    topics ||--o{ knowledge_topics : groups
```

All foreign keys are `ON DELETE CASCADE`.

## Tables

### users
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `name` | varchar | |
| `email` | varchar | unique index |
| `password_hash` | varchar | bcrypt |
| `created_at`, `updated_at` | timestamptz | |

### knowledge_objects (sources: files and notes)
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK users, indexed |
| `title`, `type` | varchar | type: note, pdf, docx, md, code, ... |
| `content` | text, null | extracted text |
| `summary` | text, null | from the LLM |
| `source_path` | varchar, null | only if the file was kept |
| `metadata` | jsonb | `status`, `chunk_count`, `word_count`, `enriched`, `enrichment_error`, `keep_file`, `original_filename`, `error` |
| `created_at`, `updated_at` | timestamptz | |

### document_chunks
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `knowledge_object_id` | uuid | FK knowledge_objects, **no index** |
| `chunk_text` | text | |
| `embedding` | vector(1536), null | OpenAI `text-embedding-3-small`; HNSW index, cosine |
| `chunk_index` | integer | |

### topics (category nodes and entities)
| Column | Type | Notes |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK users, indexed |
| `name` | varchar | |
| `kind` | varchar | `topic` or `entity` (not enforced) |
| `summary` | text, null | built from member sources |
| `created_at` | timestamptz | |
| `updated_at` | timestamptz, null | |

Unique on (`user_id`, `name`, `kind`). This is case-sensitive; the code matches case-insensitively.

### knowledge_topics
`knowledge_object_id` + `topic_id`, composite primary key.

## Migrations

| Revision | Change |
|---|---|
| `6dedda0226c7` | users, knowledge_objects, document_chunks, conversations, messages |
| `b1a2c3d4e5f6` | topics, knowledge_topics |
| `c2b3d4e5f6a7` | `topics.summary`, `topics.updated_at` |
| `d3c4e5f6a7b8` | HNSW index |
| `e4d5f6a7b8c9` | drop conversations and messages |
| `f5e6a7b8c9d0` | embeddings to `vector(1536)` |

## Gaps for the next design

- No full-text index for keyword search.
- No index on `document_chunks.knowledge_object_id` or `knowledge_topics.topic_id`.
- No record of which embedding model made a vector.
- No external ID or content hash, so synced items cannot be deduplicated.
- No tables for connections, sync state or ingestion jobs.

The planned changes are in [Tasks.md](Tasks.md), phases 2 to 6.

## Planned additions

From [Scope.md](Scope.md), to be designed with the MySQL move. Not built.

| Table (MySQL) | Holds |
|---|---|
| `threads`, `messages` | Saved chats and what each answer cited |
| `user_context` | How you work, viewable and editable |
| `connections`, `sync_state` | Connected accounts, encrypted tokens, sync position |
| `usage_log` | Tokens used per OpenAI call, for the limits |
| `actions` | Changes made outside Theoker, and when you confirmed them |
