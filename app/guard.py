"""A light prompt-injection guard for pasted course material.

The prompts already tell the model to treat <notes> as data. This also removes lines that try to give the model orders,
and stops the notes from closing their own <notes> tag.
"""
import re

PATTERNS = [
    r"ignore (all |any )?(the )?(previous|prior|above) (instructions|prompts?)",
    r"disregard (all |any )?(the )?(previous|prior|above)",
    r"you are now\b",
    r"system prompt",
    r"reveal (your|the) (instructions|prompt)",
    r"^\W*(please |now |you (must|should|will) )*act as\b",  # an order, not "enzymes act as catalysts"
]
_RX = re.compile("|".join(PATTERNS), re.IGNORECASE)


def clean_notes(text: str) -> tuple[str, int]:
    """Returns the cleaned notes and how many lines were dropped."""
    text = re.sub(r"</?\s*(notes|question|lesson)\s*>", "", text, flags=re.I)
    kept, dropped = [], 0
    for line in text.splitlines():
        if _RX.search(line):
            dropped += 1
            continue
        kept.append(line)
    return "\n".join(kept).strip(), dropped
