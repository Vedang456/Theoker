import os

import pytest

from app.core.config import settings
from app.watchdog import mover


@pytest.fixture
def root(tmp_path, monkeypatch):
    root = (tmp_path / "home").resolve()
    for folder in ("notes", "work", "private", "node_modules"):
        (root / folder).mkdir(parents=True)
    (root / "notes" / "a.md").write_text("alpha")
    (root / "work" / "a.md").write_text("beta")
    (root / "private" / "p.md").write_text("secret plan")
    monkeypatch.setattr(settings, "WATCH_FOLDERS", str(root))
    monkeypatch.setattr(settings, "NEVER_SEND_FOLDERS", str(root / "private"))
    return root


def test_rename_and_move_keep_content_and_date(root):
    source = root / "notes" / "a.md"
    os.utime(source, (1000, 1000))

    target = mover.plan_move(source, str(root / "new" / "deeper"), "b.md")
    mover.move(source, target)

    assert not source.exists() and target.read_text() == "alpha" and target.stat().st_mtime == 1000


def test_folder_is_renamed_with_everything_in_it(root):
    target = mover.plan_move(root / "notes", str(root), "journal")
    mover.move(root / "notes", target)

    assert (root / "journal" / "a.md").read_text() == "alpha" and not (root / "notes").exists()


@pytest.mark.parametrize("source,folder,name", [
    ("notes/a.md", "work", "a.md"),            # would overwrite
    ("notes/a.md", "notes", "a.pdf"),          # type change
    ("notes/a.md", "notes", "salary.md"),      # never-read name
    ("notes/a.md", "node_modules", "a.md"),    # never-read place
    ("notes/a.md", "..", "a.md"),              # outside the watched folder
    ("notes/a.md", "notes", "../a.md"),        # not a name
    ("notes/a.md", "notes", "a.md"),           # unchanged
    ("private/p.md", "notes", "p.md"),         # out of never-send
    ("private", ".", "public"),                # a never-send folder itself
    ("notes", "notes", "inner"),               # into itself
    ("notes", ".", "work"),                    # name taken
    ("notes", ".", "node_modules2/x"),         # not a name
    ("notes", ".", "secrets"),                 # never-read folder name
    (".", ".", "other"),                       # the watched folder
])
def test_refused(root, source, folder, name):
    before = sorted(root.rglob("*"))

    with pytest.raises(mover.MoveRefused):
        mover.plan_move((root / source).resolve(), str(root / folder), name)

    assert sorted(root.rglob("*")) == before


def test_links_are_not_moved(root):
    (root / "link.md").symlink_to(root / "notes" / "a.md")

    with pytest.raises(mover.MoveRefused):
        mover.plan_move(root / "link.md", str(root), "other.md")


def test_move_never_overwrites_even_if_the_name_appears_late(root):
    with pytest.raises(mover.MoveRefused):
        mover.move(root / "notes" / "a.md", root / "work" / "a.md")

    assert (root / "work" / "a.md").read_text() == "beta" and (root / "notes" / "a.md").exists()


def test_another_drive_copies_without_overwriting(root, monkeypatch):
    def no_links(*_):
        raise OSError(18, "cross-device link")

    monkeypatch.setattr(os, "link", no_links)
    with pytest.raises(mover.MoveRefused):
        mover.move(root / "notes" / "a.md", root / "work" / "a.md")
    mover.move(root / "notes" / "a.md", root / "work" / "c.md")

    assert (root / "work" / "a.md").read_text() == "beta" and (root / "work" / "c.md").read_text() == "alpha"
