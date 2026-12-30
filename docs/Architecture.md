# Theoker architecture

Target design for [Scope.md](Scope.md). **Proposal, not built**, and still open to change in the
design stage ([DesignWorksheet.md](DesignWorksheet.md)). What runs today is in [Working.md](Working.md).

```mermaid
flowchart TB
    UI[Next.js assistant window] -->|REST + SSE| API[FastAPI]
    API --> Agent[Helios: picks what to use]
    Agent --> Search[Orion: search your data]
    Agent --> Live[Live tools via MCP: Gmail, Calendar]
    Agent --> Vision[Vision: mask and minimise]
    Vision --> Models[OpenAI, within usage limits]
    Search --> MySQL[(MySQL: data)]
    Search --> PG[(pgvector: vectors)]
    Upload[Uploads and notes] --> Worker[Forge worker]
    Watch[Watchdog on your computer] -->|catalog, files on demand| API
    Sync[WebWatchdog: Gmail changes] --> Worker
    Worker --> MySQL
    Worker --> PG
    Worker --> Vision
```

## Two ways to reach outside data

| Way | Used for | Why |
|---|---|---|
| **Sync and index** (provider API) | Gmail history, files | Search by meaning needs the content indexed beforehand |
| **Live tool** (MCP) | Latest mail, calendar events, actions | Always current, nothing to store |

## Parts

| Part | Does | Code |
|---|---|---|
| Sentinel | Sign-in, connected accounts, tokens | `app/core/`, `app/api/sentinel_auth.py` |
| Nexus | Documents, topics, threads, personal context | `app/api/nexus_*.py` |
| Forge | Extract, chunk, embed, categorise | `app/services/forge/`, `app/worker/` |
| Orion | Keyword and vector search | `app/services/orion.py`, `app/vector_store/` |
| Helios | Choose sources and tools, build context, answer | `app/services/helios.py` |
| Vision | Mask sensitive values and control what is sent out ([Vision.md](Vision.md)) | `app/vision/`, `app/webvision/` |
| Usage limits | Check and record every OpenAI call ([UsageLimits.md](UsageLimits.md)) | `app/services/llm.py`, `embeddings.py` |
| Watchdog | Watch chosen folders, keep a local keyword index, send files when asked ([Watchdog.md](Watchdog.md)) | `app/watchdog/` |
| WebWatchdog | Notice changes in web accounts, load on demand ([WebWatchdog.md](WebWatchdog.md)) | `app/webwatchdog/` |

## One question, end to end

1. Load the thread's recent messages and the personal context.
2. Decide: your data, a live tool, general knowledge, or a mix.
3. Search, or call the tool. Tool results and synced content are treated as untrusted text.
4. Answer with citations; mark anything that came from general knowledge.
5. If an action changes something outside, show it and wait for confirmation.
6. Save the messages to the thread.

Data design: [DataMapping.md](DataMapping.md). Current schema: [Database.md](Database.md).
