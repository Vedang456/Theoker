from app.core.config import settings
from app.watchdog import service


def test_only_listed_files_can_be_found(tmp_path, monkeypatch):
    watched = tmp_path / "watched"
    watched.mkdir()
    (watched / "a.txt").write_text("a")
    (watched / ".env").write_text("x")
    (tmp_path / "outside.txt").write_text("x")
    monkeypatch.setattr(settings, "WATCH_FOLDERS", str(watched))

    assert service.find(str(watched / "a.txt"))
    for path in (watched / ".env", tmp_path / "outside.txt", watched / ".." / "outside.txt"):
        assert service.find(str(path)) is None


def test_content_from_never_send_folder_is_held_back(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "NEVER_SEND_FOLDERS", str(tmp_path / "private"))

    assert service.may_send({"watch_path": str(tmp_path / "a.txt")})
    assert service.may_send(None)
    assert not service.may_send({"watch_path": str(tmp_path / "private" / "a.txt")})


def test_search_finds_files_by_content_and_name(tmp_path, monkeypatch):
    from app.watchdog.search import search

    (tmp_path / "Dockerfile").write_text("FROM python:3.12")
    (tmp_path / "notes.md").write_text("We run Postgres in Docker. Mail someone@example.com")
    (tmp_path / "other.txt").write_text("lunch plans")
    monkeypatch.setattr(settings, "WATCH_FOLDERS", str(tmp_path))

    matches = search("tell me about Docker")

    assert [m.entry.name for m in matches] == ["Dockerfile", "notes.md"]
    assert matches[1].hidden == 1
