"""Level 2: read one file, only when needed and only after the user says yes."""
from app.services.forge.extract import extract_text_from_file, file_type
from app.vision import Masked, Vision
from app.vision.core import holds_secure_data
from app.watchdog.catalog import CatalogEntry
from app.watchdog.rules import is_code, private_content

MAX_FILE_BYTES = 10 * 1024 * 1024


class ApprovalRequired(Exception):
    def __init__(self, entry: CatalogEntry):
        self.entry = entry
        super().__init__(f"Load {entry.path}?")


def load(entry: CatalogEntry, vision: Vision, approved: bool = False) -> tuple[str, Masked]:
    """Return (original text, which stays local; masked text, which may be sent)."""
    if not approved:
        raise ApprovalRequired(entry)
    kind = file_type(entry.path)
    if not kind:
        raise ValueError(f"Unsupported file type: {entry.name}")
    if entry.path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"File is larger than the 10 MB limit: {entry.name}")
    text = extract_text_from_file(str(entry.path), kind)
    if holds_secure_data(text):
        raise ValueError(f"{entry.name} holds keys or ID numbers, so it is never loaded")
    if not is_code(entry.name) and private_content(text):
        raise ValueError(f"{entry.name} reads like a pay, billing or medical paper, so it is never loaded")
    return text, vision.outgoing(entry.path, text, numbered=False)
