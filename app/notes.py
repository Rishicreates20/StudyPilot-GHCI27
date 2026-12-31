"""The student's own course material: reading an uploaded file, and checking what the AI says it found there.

Every page starts with a [p.N] line, so answers and lessons can point back to a page.
"""
import io
import re

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from . import ai, prompts

MAX_BYTES = 10 * 1024 * 1024
MAX_CHARS = 30000
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_PAGE = re.compile(r"^\[p\.(\d+)\]\s*$", re.M)


class BadFile(ValueError):
    pass


def read_file(data: bytes, content_type: str) -> tuple[str, str]:
    """Returns (text with page marks, how it was read: "text" or "ai")."""
    if len(data) > MAX_BYTES:
        raise BadFile("That file is over 10 MB. Try a shorter chapter.")
    if content_type == "application/pdf" or data[:5] == b"%PDF-":
        text = _pdf_text(data)
        if text:
            return text, "text"
        content_type = "application/pdf"  # a scan: no text layer, so the model reads it
    elif content_type not in IMAGE_TYPES:
        raise BadFile("Upload a PDF or a photo (JPG, PNG or WebP).")
    text = ai.read_scan(data, content_type, prompts.READ_SCAN).strip()
    if not _PAGE.search(text):
        text = f"[p.1]\n{text}"
    return text, "ai"


def _pdf_text(data: bytes) -> str:
    try:
        pages = [(p.extract_text() or "").strip() for p in PdfReader(io.BytesIO(data)).pages]
    except (PyPdfError, ValueError, KeyError) as e:
        raise BadFile("That PDF couldn't be opened. It may be damaged or locked with a password.") from e
    # A scan has pages but almost no text on them.
    if not pages or sum(map(len, pages)) < 40 * len(pages):
        return ""
    return "\n".join(f"[p.{i}]\n{t}" for i, t in enumerate(pages, 1) if t)


def _squash(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


def pages(notes: str) -> dict[int, str]:
    parts = _PAGE.split(notes)
    if len(parts) == 1:
        return {1: notes}
    out: dict[int, str] = {}
    for n, text in zip(parts[1::2], parts[2::2]):
        out[int(n)] = out.get(int(n), "") + text
    return out


def find_quote(notes: str, quote: str) -> int | None:
    """The page a quote really appears on, or None if it isn't in the notes. Ignores case, spacing and punctuation."""
    q = _squash(quote)
    if len(q) < 8:
        return None
    return next((n for n, text in pages(notes).items() if f" {q} " in f" {_squash(text)} "), None)
