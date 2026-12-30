# Data mapping: from input to vector (proposal)

Status: **design, not built.** It defines what goes into MySQL and, from that, exactly which text is
embedded. Target: MySQL for data, PostgreSQL + pgvector for vectors.

## 1. The rule

**MySQL is the source of truth. pgvector is an index that can be rebuilt from it at any time.**

```
input ──► document ──► categorise (domain, topics)      (MySQL)
                  └──► chunks ──► content ──► vector      (MySQL → pgvector)
```

The same input with the same rule versions always gives the same document, chunks, IDs and embedding
inputs. Two things are *not* repeatable and are kept out of that path:

- **LLM output** (summary, topics, entities) differs between runs, so it is never part of an embedding input.
- **The vector itself** may differ very slightly between API calls, so we never re-request one whose input is unchanged.

## 2. Identity

A document is identified by `(user_id, source_type, external_id)`.

| Source | `external_id` | Same item again |
|---|---|---|
| Upload | SHA-256 of the file bytes | Same file is not stored twice |
| Note or pasted text | ID created with the note | Editing updates it |
| Gmail message | Gmail message ID | Label changes update metadata only |
| Gmail attachment | message ID + part ID | Child of its email |
| Drive file | Drive file ID | A new revision updates it |

| ID | Built from |
|---|---|
| `document.id` | UUIDv5(user_id, source_type, external_id) |
| `chunk.id` | UUIDv5(document.id, profile, profile_version, position) |
| `input_hash` | SHA-256(model, dimensions, chunk text) |

## 3. MySQL tables

`utf8mb4`, UUIDs as `BINARY(16)`, times as UTC `DATETIME(6)`.

**documents**

| Column | Type | Notes |
|---|---|---|
| `id` | BINARY(16) | PK |
| `user_id` | BINARY(16) | FK users |
| `parent_id` | BINARY(16) null | attachment → email |
| `connection_id` | BINARY(16) null | which account it was synced from |
| `source_type` | VARCHAR(32) | `upload`, `note`, `gmail`, `drive` |
| `external_id` | VARCHAR(255) | unique with `user_id`, `source_type` |
| `content_type` | VARCHAR(32) | picks the chunking profile |
| `title` | VARCHAR(512) | |
| `author` | VARCHAR(320) null | email sender, file owner |
| `source_date` | DATETIME(6) null | when the content was written or sent |
| `content` | LONGTEXT | extracted, normalised text |
| `content_hash` | BINARY(32) | of `content` |
| `extractor_version` | VARCHAR(32) | |
| `metadata` | JSON | source-specific extras |
| `summary` | TEXT null | from the LLM |
| `status` | VARCHAR(16) | `pending`, `ready`, `failed` |
| `error` | TEXT null | |
| `created_at`, `updated_at` | DATETIME(6) | |

**chunks**

| Column | Type | Notes |
|---|---|---|
| `id` | BINARY(16) | PK |
| `document_id` | BINARY(16) | FK, cascade |
| `user_id` | BINARY(16) | |
| `position` | INT | order in the document |
| `text` | MEDIUMTEXT | what is shown and cited; `FULLTEXT` index |
| `section` | VARCHAR(512) null | heading path, function name, sheet name |
| `page` | INT null | |
| `char_start`, `char_end` | INT | position in `content` |
| `token_count` | INT | |
| `profile`, `profile_version` | VARCHAR(32), INT | how it was cut |
| `input_hash` | BINARY(32) | what should be embedded |
| `embedded_hash` | BINARY(32) null | what currently is; differs means work to do |

Also: `users`, `connections`, `sync_state`, `domains`, `topics` (each in one domain), `document_topics`,
`ingestion_jobs`.

Only the current version of a document is kept: an edit replaces its content and chunks.

## 4. pgvector table

**chunk_vectors**

| Column | Type | Notes |
|---|---|---|
| `chunk_id` | uuid | PK, same as MySQL `chunks.id` |
| `document_id`, `user_id` | uuid | for delete and ownership |
| `source_type` | text | filter |
| `source_date` | timestamptz null | filter |
| `author` | text null | filter |
| `model` | text | |
| `input_hash` | bytea | copy, used to reconcile |
| `embedding` | vector(1536) | HNSW, cosine |

The filter columns are copied here because a search cannot join across two databases.

## 5. How text is cut

`content_type` chooses one profile. Sizes are in tokens and are starting values to test.

| Profile | For | Cut at | Size / overlap |
|---|---|---|---|
| `prose` | PDF, DOCX, ODT, RTF, TXT, HTML | headings, then paragraphs, then sentences | 500 / 60 |
| `markdown` | MD, notes | headings, then paragraphs | 500 / 60 |
| `code` | source files | functions and classes, then lines | 600 / 0 |
| `table` | CSV, TSV, spreadsheets | groups of rows, header repeated | 500 / 0 |
| `structured` | JSON, YAML, XML | top-level keys or elements | 500 / 0 |
| `email` | Gmail | one message without quoted replies and signature; long ones as prose | 500 / 60 |

Changing a profile's rules raises its `profile_version`.

## 6. What is embedded

**Only the chunk's content.** No title, section, sender or date is added. Those stay in MySQL (and the
filter columns) for filtering and citations. A query is embedded as typed.

**Categories do not replace embeddings.** Domains and topics group documents and narrow a search;
the content vectors are what find the passage that answers a question. Categorising is an LLM step that
runs on its own, so a failure never blocks embedding.

## 7. When is something re-embedded?

| Change | Extract | Re-chunk | Embed |
|---|---|---|---|
| Same content again | no | no | none |
| Metadata only (labels, folder) | no | no | none; filter columns updated |
| Title, sender or date | no | no | none; filter columns updated |
| Content edited | if a file | that document | only chunks whose `input_hash` changed |
| New extractor | yes | if the text differs | changed chunks |
| New chunking profile | no | documents using it | changed chunks |
| New embedding model | no | no | everything (a new dimension also needs a migration) |
| Deleted | | | vectors removed, then rows |

Re-running extraction needs the original file. Uploads are deleted after extraction unless "keep
originals" is chosen.

## 8. Keeping the two databases in step

1. Write the document and chunks to MySQL in one transaction, with `embedded_hash` empty.
2. A worker embeds chunks where `embedded_hash` differs from `input_hash`, upserts them into pgvector,
   then sets `embedded_hash`. Running it twice is harmless.
3. On delete, mark the document, remove its vectors, then delete the rows.
4. A reconcile command removes vectors with no chunk and resets `embedded_hash` where a vector is missing.

## 9. Decisions

| # | Question | Decision (2026-12-28) |
|---|---|---|
| M1 | Same file uploaded twice | Keep one |
| M2 | Older versions of edited content | Do not keep |
| M3 | Title or section header in the embedding input | No, content only |
| M4 | Chunking | By content type (section 5). Sizes start as listed and are tuned with the evaluation set |

## Compared with today

Today every type is cut into 512 words with 64 overlap, the bare chunk is embedded, there is no content
hash or external ID, and re-ingesting re-embeds everything.

## Scope additions (2026-12-29)

- **Folder upload:** each file is its own document; its relative path goes in `metadata`.
- **Source code:** added file by file, at most 10 per request. Codebases are not ingested.
- **Gmail attachments:** child documents of the email, so a citation can name both.
- **Calendar:** read when asked, not indexed (suggested, Q4 in [Scope.md](Scope.md)).
- **Chat messages:** stored in MySQL, not embedded.
