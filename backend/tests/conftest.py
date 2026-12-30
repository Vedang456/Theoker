import pytest

from app.core.config import settings
from app.watchdog import service


@pytest.fixture(autouse=True)
def own_folder_choice(tmp_path_factory, monkeypatch):
    """Never read the folders chosen in the real app, or a list cached by another test."""
    monkeypatch.setattr(settings, "FOLDERS_FILE", str(tmp_path_factory.mktemp("folders") / "choice.json"))
    monkeypatch.setattr(service, "_cache", None)
    monkeypatch.setattr(settings, "MAP_CACHE_FILE", str(tmp_path_factory.mktemp("map") / "layout.npz"))
    monkeypatch.setattr(settings, "WATCH_FOLDERS", "")  # tests never walk the real home folder
