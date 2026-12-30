import numpy as np

from app.services import topics


def test_similar_files_are_grouped_together():
    rng = np.random.default_rng(0)
    centres = rng.normal(size=(3, 64))
    vectors = np.concatenate([c + rng.normal(scale=0.05, size=(20, 64)) for c in centres])

    labels, groups = topics.group(vectors)

    assert sorted(i for g in groups for i in g) == list(range(60))
    assert all(len({i // 20 for i in g}) == 1 for g in groups)  # no group mixes two subjects


def test_names_come_from_the_reply_or_the_file_names():
    assert topics.parse_name('```json\n{"name":"Docker  Notes","summary":"About images."}\n```') == ("Docker Notes", "About images.")
    assert topics.parse_name("sorry, no") is None and topics.parse_name('{"summary":"x"}') is None
    assert topics.fallback_name(["kafka-setup.md", "kafka_notes.txt"]).startswith("Kafka")


def test_new_files_join_the_closest_topic():
    a, b = np.array([[1.0, 0.0], [0.9, 0.1]]), np.array([[0.0, 1.0], [0.1, 0.9]])

    assert topics.nearest(np.array([[0.2, 0.8], [5.0, 1.0]]), [a, b]) == [1, 0]
