import pytest

from app.vision import Vision
from app.watchdog import loader
from app.watchdog.catalog import scan
from app.watchdog.search import search
from app.core.config import settings

NEVER = [
    ".env", "prod.env", ".env.local", "server.pem", "id_rsa", "client_secret.json", "passwords.txt",
    "aadhaar.pdf", "My_PAN_card.pdf", "passport-scan.pdf", "signature.png", "signed_offer.pdf",
    "package-lock.json", "app.min.js", "debug.log", "Thumbs.db",
    "node_modules/a.js", "venv/lib/b.py", "build/c.txt", "secrets/d.txt", "IDs/e.txt",
    ".ssh/config", "Windows/f.txt",
    "google-cloud-sdk/lib/a.py", "go/pkg/mod/b.go", "curseforge/mod.json", "config.yaml", "settings.toml", "app.ini", "table.csv", "package.json", "feed.xml", "photo.jpg", "Makefile",
    "salary.pdf", "bank-statement.pdf", "Invoice2024.pdf", "medical-report.pdf", "Dr_visit.txt", "bills/a.pdf", "health/b.md",
    "schema.sql", "app.db", "store.sqlite3", "data/g.txt", "project/datasets/h.csv", "db/notes.md",
]
ALWAYS = ["notes.md", "Dockerfile", "docker-compose.yml", "plan for panel.txt", "design/signal.py", "src/user_id.py", "database-notes.md", "pkg/readme.md", "problem-statement.md", "privacy-policy.md",
          "Token.sol", "main.c", "engine.c++", "report.pdf", "index.html", "Dockerfile.dev", "compose.yaml"]


def test_excluded_files_are_not_even_listed(tmp_path):
    for name in NEVER + ALWAYS:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")

    listed = {str(e.path.relative_to(tmp_path)) for e in scan([tmp_path])}

    assert listed == set(ALWAYS)


def test_system_folders_cannot_be_watched():
    from pathlib import Path

    assert scan([Path("/etc")]) == []


@pytest.mark.parametrize("content", ["my PAN is ABCDE1234F docker", "docker sk-test1234567890abcdefgh"])
def test_badly_named_secure_file_is_refused(tmp_path, monkeypatch, content):
    (tmp_path / "scan001.txt").write_text(content)
    monkeypatch.setattr(settings, "WATCH_FOLDERS", str(tmp_path))

    assert search("docker") == []
    with pytest.raises(ValueError):
        loader.load(scan([tmp_path])[0], Vision(), approved=True)


@pytest.mark.parametrize("content", [
    "TAX INVOICE docker hosting", "Patient name: X. docker", "Salary and deductions for docker team",
])
def test_private_paper_with_a_plain_name_is_refused(tmp_path, monkeypatch, content):
    (tmp_path / "scan002.txt").write_text(content)
    monkeypatch.setattr(settings, "WATCH_FOLDERS", str(tmp_path))

    assert search("docker") == []
    with pytest.raises(ValueError):
        loader.load(scan([tmp_path])[0], Vision(), approved=True)
