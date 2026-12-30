"""
Find watched files that match a question, by name and content.

Everything happens on this computer: files are read, counted and forgotten.
Nothing is stored or sent.
"""
from dataclasses import dataclass

from app.services.forge.extract import extract_text_from_file, file_type
from app.services.orion import keyword_terms
from app.vision.core import holds_secure_data, protected_spans
from app.watchdog import service
from app.watchdog.catalog import CatalogEntry
from app.watchdog.rules import is_code, private_content

SEARCH_MAX_BYTES = 2 * 1024 * 1024  # larger files are matched by name only
SEARCH_MAX_FILES = 2000  # contents of the most recent ones; the rest by name only

# Words that say what to do with an answer, not what to look for.
ASKING_WORDS = frozenset("tell give show explain find get info information please know some any".split())

# path -> (modified, lower-cased text); saves re-reading unchanged files.
_cache: dict[str, tuple[float, str]] = {}
_secure: set[str] = set()  # keys, ID numbers, or a private paper


@dataclass(frozen=True)
class Match:
    entry: CatalogEntry
    terms: list[str]  # which words were found
    score: int
    hidden: int  # sensitive values Vision would mask if this were loaded


def _text(entry: CatalogEntry) -> str:
    key, modified = str(entry.path), entry.modified.timestamp()
    if _cache.get(key, (None, ""))[0] != modified:
        kind = file_type(entry.path)
        text = ""
        if kind and entry.size <= SEARCH_MAX_BYTES:
            try:
                text = extract_text_from_file(key, kind)
                if holds_secure_data(text) or (not is_code(entry.name) and private_content(text)):
                    text = ""  # not kept, not offered
                    _secure.add(key)
                else:
                    _secure.discard(key)
            except Exception:  # an unreadable file is simply not a content match
                pass
        _cache[key] = (modified, text.lower())
    return _cache[key][1]


def search(question: str, skip: set[str] = frozenset(), limit: int = 5) -> list[Match]:
    terms = [t for t in keyword_terms(question) if t not in ASKING_WORDS]
    if not terms:
        return []
    matches = []
    recent = sorted(service.catalog(), key=lambda e: e.modified, reverse=True)
    for i, entry in enumerate(recent):
        if str(entry.path) in skip or not file_type(entry.path):
            continue
        name, text = entry.name.lower(), _text(entry) if i < SEARCH_MAX_FILES else ""
        if str(entry.path) in _secure:
            continue
        found = [t for t in terms if t in name or t in text]
        if found:
            # More of the words first, then a match in the name, then how often.
            score = len(found) * 1000 + sum(100 for t in found if t in name)
            score += min(sum(text.count(t) for t in found), 99)
            matches.append(Match(entry, found, score, 0))
    matches.sort(key=lambda m: m.score, reverse=True)
    return [
        Match(m.entry, m.terms, m.score, len(protected_spans(_cache.get(str(m.entry.path), (0, ""))[1])))
        for m in matches[:limit]
    ]
