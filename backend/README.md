# Theoker backend

FastAPI. Run steps are in the [root README](../README.md); design in
[docs/Architecture.md](../docs/Architecture.md).

| Folder | Holds |
|---|---|
| `app/api/` | Routes |
| `app/services/` | Forge, Orion, Helios, embeddings, chat |
| `app/models/`, `app/schemas/`, `app/db/` | Database models, request and response shapes, sessions |
| `app/core/` | Config, auth, dependencies |
| `app/vector_store/`, `app/worker/` | Skeletons for planned parts, no code yet |
| `app/watchdog/`, `app/webwatchdog/` | Local files; notes, mail and calendar (skeletons) |
| `app/vision/`, `app/webvision/` | Masking before OpenAI |
| `alembic/` | Migrations |
| `scripts/` | Maintenance commands |
| `tests/` | pytest |

```bash
uv pip install -p .venv -r requirements-dev.txt
.venv/bin/pytest
```
