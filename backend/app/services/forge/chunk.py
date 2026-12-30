"""
Forge: chunking.

A cut never falls inside a sensitive value (or the words that identify it), so
Vision still recognises it in the chunk that is sent to be embedded.
"""
from app.vision.core import protected_spans

# Keeps a chunk under the embedding model's 8,191-token input limit even when "words"
# are huge (minified code, JSON, text written without spaces).
MAX_CHUNK_CHARS = 6000


def _words(text: str) -> list[str]:
    """Split on spaces, keeping each protected span in one piece."""
    spans = protected_spans(text)
    words, last = [], 0
    for i, char in enumerate(text):
        if char == " " and not any(start < i < end for start, end in spans):
            words.append(text[last:i])
            last = i + 1
    if text:
        words.append(text[last:])
    return words


def _limit(chunk: str) -> list[str]:
    """Cut an oversized chunk without cutting through a protected span."""
    pieces = []
    while len(chunk) > MAX_CHUNK_CHARS:
        at = MAX_CHUNK_CHARS
        for start, end in protected_spans(chunk):
            if start < at < end:
                at = start or end  # a span longer than the limit stays whole
        pieces.append(chunk[:at])
        chunk = chunk[at:]
    if chunk:
        pieces.append(chunk)
    return pieces


def chunk_text(text: str, chunk_size: int = 512, overlap: int = 64) -> list[str]:
    """
    Split text into overlapping chunks by word count.
    Default: 512 words per chunk, 64-word overlap.
    """
    words = _words(" ".join(text.split()))
    chunks = []
    start = 0

    while start < len(words):
        end = start + chunk_size
        chunks.extend(_limit(" ".join(words[start:end])))
        start = end - overlap

    return chunks
