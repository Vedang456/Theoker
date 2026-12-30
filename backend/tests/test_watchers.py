import asyncio
from datetime import datetime, timezone

import pytest

from app.vision import Vision
from app.watchdog import loader
from app.watchdog.catalog import scan
from app.webvision import WebVision
from app.webwatchdog import watcher
from app.webwatchdog.base import Changes, Connector, WebEntry


def test_scan_skips_secrets_and_hidden(tmp_path):
    (tmp_path / "plan.txt").write_text("plan")
    (tmp_path / ".env").write_text("x")
    (tmp_path / "server.pem").write_text("x")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "a.js").write_text("x")

    assert [e.name for e in scan([tmp_path])] == ["plan.txt"]


def test_file_is_loaded_only_after_approval(tmp_path):
    (tmp_path / "plan.txt").write_text("mail someone@example.com")
    entry = scan([tmp_path])[0]

    with pytest.raises(loader.ApprovalRequired):
        loader.load(entry, Vision())
    original, masked = loader.load(entry, Vision(), approved=True)

    assert "someone@example.com" in original
    assert masked.text == "mail [EMAIL]"


class FakeNotes(Connector):
    source = "notion"

    async def changes(self, cursor):
        return Changes([], [], "0")

    async def fetch(self, external_id):
        return "call 98765 43210"


def test_web_item_is_loaded_only_after_approval():
    dog = watcher.WebWatchdog([FakeNotes()], WebVision())
    entry = WebEntry("notion", "1", "Daily", datetime.now(timezone.utc))

    with pytest.raises(watcher.ApprovalRequired):
        asyncio.run(dog.load(entry))
    _, masked = asyncio.run(dog.load(entry, approved=True))

    assert masked.text == "call [PHONE]"
