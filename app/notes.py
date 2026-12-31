"""The student's own course material: reading an uploaded file, and checking what the AI says it found there.

Every page starts with a [p.N] line, so answers and lessons can point back to a page.
"""
import io
import re

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PyPdfError

from . import ai, prompts

# Big enough for a whole textbook chapter or a long scanned handout. Only there so one upload can't fill the server's memory.
MAX_BYTES = 200 * 1024 * 1024
# The text kept from one upload: about 100,000 words.
MAX_CHARS = 600_000
# Gemini takes at most about 20 MB in one request, and base64 adds a third, so scans go in pieces of this size or less.
SCAN_PIECE_BYTES = 14 * 1024 * 1024
# The most course material that goes into one Gemini request. Longer notes are narrowed to the pages that fit the request.
PROMPT_CHARS = 120_000
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_PAGE = re.compile(r"^\[p\.(\d+)\]\s*$", re.M)


class BadFile(ValueError):
    pass


def read_file(data: bytes, content_type: str) -> tuple[str, str]:
    """Returns (text with page marks, how it was read: "text" or "ai")."""
    if len(data) > MAX_BYTES:
        raise BadFile("That file is over 200 MB. Split it into smaller parts and upload each one.")
    if content_type == "application/pdf" or data[:5] == b"%PDF-":
        text = _pdf_text(data)
        if text:
            return text, "text"
        return _read_scanned_pdf(data), "ai"  # a scan: no text layer, so the model reads it
    if content_type not in IMAGE_TYPES:
        raise BadFile("Upload a PDF or a photo (JPG, PNG or WebP).")
    if len(data) > SCAN_PIECE_BYTES:
        raise BadFile("That photo is over 14 MB, which is more than Gemini can read at once. Take it at a lower resolution.")
    return _read_scan(data, content_type, first_page=1), "ai"


def _read_scan(data: bytes, mime_type: str, first_page: int) -> str:
    """One piece of a scan, read by the model, with its page marks moved to start at first_page."""
    text = ai.read_scan(data, mime_type, prompts.READ_SCAN).strip()
    if not _PAGE.search(text):
        text = f"[p.1]\n{text}"
    return _PAGE.sub(lambda m: f"[p.{int(m.group(1)) + first_page - 1}]", text)


def _read_scanned_pdf(data: bytes) -> str:
    if len(data) <= SCAN_PIECE_BYTES:
        return _read_scan(data, "application/pdf", first_page=1)
    try:
        reader = PdfReader(io.BytesIO(data))
        count = len(reader.pages)
    except (PyPdfError, ValueError, KeyError) as e:
        raise BadFile("That PDF couldn't be opened. It may be damaged or locked with a password.") from e
    out, start = [], 0
    step = max(1, int(count * SCAN_PIECE_BYTES / len(data)))  # a first guess at how many pages fit in one piece
    while start < count:
        end = min(count, start + step)
        piece = _pages_pdf(reader, start, end)
        if len(piece) > SCAN_PIECE_BYTES and end - start > 1:
            step = max(1, (end - start) // 2)  # too big: try half as many pages
            continue
        if len(piece) > SCAN_PIECE_BYTES:
            raise BadFile(f"Page {start + 1} of that scan is over 14 MB on its own. Scan it at a lower resolution.")
        out.append(_read_scan(piece, "application/pdf", first_page=start + 1))
        start = end
    return "\n".join(out)


def _pages_pdf(reader: PdfReader, start: int, end: int) -> bytes:
    w = PdfWriter()
    for i in range(start, end):
        w.add_page(reader.pages[i])
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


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


_WORD = re.compile(r"\w{3,}", re.UNICODE)


def focus(notes: str, about: str, budget: int = PROMPT_CHARS) -> str:
    """The notes, or for long notes the pages that best match `about`, kept in page order and with their page marks.

    Short notes pass through untouched. Long ones are scored page by page on the words they share with `about`, and
    the best pages are kept until the budget is spent, so a whole chapter fits in one Gemini request.
    """
    if len(notes) <= budget:
        return notes
    by_page = pages(notes)
    wanted = {w.lower() for w in _WORD.findall(about)}

    def score(item: tuple[int, str]) -> tuple[int, int]:
        n, text = item
        words = [w.lower() for w in _WORD.findall(text)]
        return (sum(w in wanted for w in words), -n)

    kept, used = set(), 0
    for n, text in sorted(by_page.items(), key=score, reverse=True):
        cost = len(text) + 12
        if used + cost > budget:
            continue
        kept.add(n)
        used += cost
    if not kept:  # one page longer than the budget: keep the start of the best one
        n, text = max(by_page.items(), key=score)
        return f"[p.{n}]\n{text.strip()[:budget]}"
    return "\n".join(f"[p.{n}]\n{by_page[n].strip()}" for n in sorted(kept))
