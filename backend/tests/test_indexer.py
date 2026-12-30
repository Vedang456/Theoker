import asyncio
import contextlib

from app.core.config import settings
from app.watchdog import indexer


def plan_for(tmp_path, monkeypatch, known, include_code=False):
    async def fake_known(db, user_id, paths=None):
        return known

    @contextlib.asynccontextmanager
    async def no_db():
        yield None

    monkeypatch.setattr(indexer, "_known", fake_known)
    monkeypatch.setattr(indexer, "async_session", no_db)
    monkeypatch.setattr(settings, "WATCH_FOLDERS", str(tmp_path))
    monkeypatch.setattr(settings, "INDEX_STATE_FILE", str(tmp_path / "state"))
    return asyncio.run(indexer.make_plan(None, include_code))


def test_plan_lists_new_changed_and_deleted(tmp_path, monkeypatch):
    for name in ("new.md", "edited.md", "app.py"):
        (tmp_path / name).write_text("text")
    known = {
        str(tmp_path / "edited.md"): (1, "an older time", "ready"),
        str(tmp_path / "gone.md"): (2, "x", "ready"),
    }

    plan = plan_for(tmp_path, monkeypatch, known)

    assert [e.name for e in plan.new] == ["new.md"]
    assert [e.name for e in plan.changed] == ["edited.md"]
    assert plan.deleted == [str(tmp_path / "gone.md")]


def test_missing_watch_folder_deletes_nothing(tmp_path, monkeypatch):
    root = tmp_path / "unplugged"

    plan = plan_for(root, monkeypatch, {str(root / "a.md"): (1, "x", "ready")})

    assert plan.deleted == []
