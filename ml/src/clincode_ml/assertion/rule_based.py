"""Deterministic assertion baseline (present/absent/possible/…).

The production stage is a trained classifier over ``context.build_input``
(prakashkmb12 M2). This rule baseline exists so the full pipeline runs —
and is testable end-to-end — with no model artifacts, and so its behaviour
is inspectable cue by cue. It emits the exact label space of ``labels.py``.

Priority order matters and is deliberate: family > absent > possible >
conditional > historical > present. A mention in "Family history of …"
must never become a patient diagnosis just because the sentence also
contains negatable words, and a negated mention must never be coded.
"""

from __future__ import annotations

import re

from .context import sentence_spans

_FAMILY_WORDS = (
    "mother", "father", "sister", "brother", "parent", "family history",
    "grandmother", "grandfather", "aunt", "uncle",
)
_NEGATION = re.compile(
    r"\b(no|not|never|denies|denied|deny|without|negative for|"
    r"no evidence of|absent|free of|none)\b"
)
_POSSIBLE = re.compile(
    r"(cannot rule out|can'?t rule out|cannot be ruled out|not ruled out|"
    r"be ruled out|rule out|possible|possibly|"
    r"suspected|suspect|may have|might have|consider|likely)"
)
_CONDITIONAL = re.compile(r"\b(risk of|risk for|if)\b")
_HISTORICAL = re.compile(
    r"\b(history of|previously|known history|past history|prior)\b"
)


def _sentence_window(text: str, start: int, end: int) -> tuple[int, int]:
    for s, e in sentence_spans(text):
        if s <= start and end <= e:
            return s, e
    return max(0, start - 120), min(len(text), end + 120)


def classify_assertion(
    text: str, start: int, end: int, section: str | None = None
) -> str:
    s, e = _sentence_window(text, start, end)
    before = text[s:start].lower()
    after = text[end:e].lower()
    window = f"{before} {after}"

    if section == "family_history" or any(w in before for w in _FAMILY_WORDS):
        return "family"
    if _NEGATION.search(before):
        return "absent"
    if _POSSIBLE.search(window):
        return "possible"
    if _CONDITIONAL.search(before):
        return "conditional"
    if section == "past_medical" or _HISTORICAL.search(before):
        return "historical"
    return "present"
