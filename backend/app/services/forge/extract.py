"""Forge: text extraction. Local only."""
import os

import fitz  # PyMuPDF
from docx import Document as DocxDocument

# Maps a file extension → normalized Knowledge Object `type` label.
# Anything text-extractable lives here. Binary media (images/audio/video) is
# deliberately deferred to the Multimodal milestone (Roadmap V5).

EXTENSION_TYPE_MAP = {
    # Rich documents
    ".pdf": "pdf",
    ".docx": "docx",
    ".odt": "odt",
    ".rtf": "rtf",
    # Plain text / markup
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
    ".rst": "txt",
    ".log": "txt",
    ".csv": "csv",
    ".tsv": "txt",
    ".json": "json",
    ".yaml": "txt",
    ".yml": "txt",
    ".xml": "txt",
    ".ini": "txt",
    ".toml": "txt",
    ".html": "html",
    ".htm": "html",
    # Source code (ingested as text)
    ".py": "code",
    ".js": "code",
    ".jsx": "code",
    ".ts": "code",
    ".tsx": "code",
    ".java": "code",
    ".c": "code",
    ".h": "code",
    ".cpp": "code",
    ".cc": "code",
    ".go": "code",
    ".rs": "code",
    ".rb": "code",
    ".php": "code",
    ".sh": "code",
    ".sql": "code",
    ".sol": "code",
    ".c++": "code",
    ".cxx": "code",
    ".hpp": "code",
    ".hh": "code",
    ".cs": "code",
    ".kt": "code",
    ".swift": "code",
    ".css": "code",
    ".scss": "code",
}

# Types extracted by reading the file as UTF-8 text.
PLAINTEXT_TYPES = {"txt", "md", "csv", "json", "html", "code"}


# ─────────────────────────────────────
# Text Extraction (Forge input processing)
# ─────────────────────────────────────

def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from a PDF using PyMuPDF."""
    doc = fitz.open(file_path)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    return text


def extract_text_from_docx(file_path: str) -> str:
    """Extract text from a DOCX file."""
    doc = DocxDocument(file_path)
    return "\n".join([para.text for para in doc.paragraphs])


def extract_text_from_odt(file_path: str) -> str:
    """Extract text from an ODT (OpenDocument / LibreOffice) file."""
    from odf.opendocument import load
    from odf import text as odf_text
    from odf.teletype import extractText

    doc = load(file_path)
    paragraphs = doc.getElementsByType(odf_text.P)
    return "\n".join(extractText(p) for p in paragraphs)


def extract_text_from_rtf(file_path: str) -> str:
    """Extract plain text from an RTF file."""
    from striprtf.striprtf import rtf_to_text

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return rtf_to_text(f.read())


def extract_text_from_plaintext(file_path: str) -> str:
    """Read a text-like file as UTF-8 (lenient on decode errors)."""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


# Files known by name, having no extension.
SPECIAL_NAMES = {"dockerfile": "code", "makefile": "code"}


def file_type(path) -> str | None:
    """The normalized type of a path, or None if it cannot be read."""
    name = os.path.basename(str(path)).lower()
    if name.startswith("dockerfile.") or name.endswith(".dockerfile"):
        return "code"
    return SPECIAL_NAMES.get(name) or EXTENSION_TYPE_MAP.get(os.path.splitext(name)[1])


def extract_text_from_file(file_path: str, file_type: str) -> str:
    """Extract text based on the normalized knowledge object type."""
    if file_type == "pdf":
        return extract_text_from_pdf(file_path)
    if file_type == "docx":
        return extract_text_from_docx(file_path)
    if file_type == "odt":
        return extract_text_from_odt(file_path)
    if file_type == "rtf":
        return extract_text_from_rtf(file_path)
    if file_type in PLAINTEXT_TYPES:
        return extract_text_from_plaintext(file_path)
    raise ValueError(f"Text extraction not supported for type: {file_type}")
