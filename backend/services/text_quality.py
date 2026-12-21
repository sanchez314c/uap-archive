"""Display-layer guards against degenerate machine-generated text.

Whisper hallucinations ("you you you you ...") and OCR garbage leak into
asset summaries. These helpers suppress them at read time without
mutating stored data.
"""

from __future__ import annotations

import re

_WORD_RE = re.compile(r"[a-zA-Z']+")


def is_degenerate_summary(text: str | None) -> bool:
    """True when a summary is dominated by token repetition or near-empty.

    Catches Whisper loops (same token repeated), single-token spam, and
    summaries with almost no lexical diversity.
    """
    if not text:
        return True
    words = _WORD_RE.findall(text.lower())
    if len(words) < 5:
        return True
    # Any token repeated 6+ times consecutively = transcription loop
    run = 1
    for prev, cur in zip(words, words[1:]):
        run = run + 1 if cur == prev else 1
        if run >= 6:
            return True
    # Lexical diversity floor: real prose rarely drops under 25% unique
    if len(set(words)) / len(words) < 0.25:
        return True
    return False


def clean_summary(text: str | None) -> str | None:
    """Return the summary, or None when it fails quality checks."""
    return None if is_degenerate_summary(text) else text
