import numpy as np

from app.services.vector_map import _layout, folder_of, project_2d
from app.core.config import settings


def test_similar_vectors_land_together():
    rng = np.random.default_rng(0)
    centres = rng.normal(size=(2, 64))
    vectors = np.concatenate([c + rng.normal(scale=0.05, size=(20, 64)) for c in centres])

    coords, method = project_2d(vectors)
    a, b = coords[:20], coords[20:]

    assert method == "t-SNE" and np.abs(coords).max() <= 1.0001
    assert np.linalg.norm(a.mean(0) - b.mean(0)) > np.linalg.norm(a - a.mean(0), axis=1).max()


def test_tiny_maps_and_saved_layout():
    assert project_2d(np.ones((1, 4)))[1] == "none" and project_2d(np.eye(3))[1] == "PCA"
    first, _ = _layout("same", np.eye(3))
    again, _ = _layout("same", np.zeros((3, 3)))

    assert np.array_equal(first, again)


def test_folder_is_relative_to_the_watched_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "WATCH_FOLDERS", str(tmp_path))

    assert folder_of(f"{tmp_path.resolve()}/a/b/c/file.md") == "a/b"
    assert folder_of(None) == "added by hand"
