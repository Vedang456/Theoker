import pytest

from app.core.config import settings
from app.watchdog import listing, relocate
from app.watchdog.errors import WatchdogError


def test_options_offer_the_file_and_folders_inside_the_watched_one(tmp_path, monkeypatch):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "run.py").write_text("x")
    monkeypatch.setattr(settings, "WATCH_FOLDERS", str(tmp_path))

    targets = relocate.options(str(tmp_path.resolve() / "a" / "b" / "run.py"))["targets"]

    assert [(t["kind"], t["name"]) for t in targets] == [("file", "run.py"), ("folder", "b"), ("folder", "a")]
    assert (targets[0]["stem"], targets[0]["extension"]) == ("run", ".py")
    assert "imports" in targets[0]["warning"]
    with pytest.raises(WatchdogError):
        relocate.options("/etc/hostname")


def test_what_a_row_can_do():
    assert listing.actions_for("cataloged", False) == ["preview"]
    assert listing.actions_for("loaded", True) == ["move", "release"]
    assert listing.actions_for("missing", True) == ["release"]
