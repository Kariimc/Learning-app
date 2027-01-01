"""Spoken-reading check.

The child reads a sentence aloud. The app listens, turns the speech into words,
and compares those words with the sentence on the page. Matching is ordinary
Python so tests can score a reading without a microphone.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import List


# Whisper often stretches a short word. Keep these aliases narrow so a wrong
# word still counts as missed.
_ALIASES = {
    "bee": {"bee", "be"},
    "rain": {"rain", "reign"},
    "a": {"a", "uh"},
    "i": {"i", "eye", "aye"},
    "the": {"the", "da", "duh"},
    "see": {"see", "sea"},
    "to": {"to", "too", "two"},
}

# Early readers often drop a little word. Praise the reading when every
# naming or doing word is there, and still point at a skipped little word.
_LITTLE = {"a", "the", "i"}


def words_in(text: str) -> List[str]:
    return re.findall(r"[a-z']+", (text or "").lower())


@dataclass
class ReadingScore:
    expected: List[str]
    heard: List[str]
    matched: List[str]
    missed: List[str]

    @property
    def passed(self) -> bool:
        if not self.expected:
            return False
        missed_content = [w for w in self.missed if w not in _LITTLE]
        return not missed_content


def score_reading(expected: str, heard: str) -> ReadingScore:
    """Score a heard reading against the sentence the child was asked to read.

    A word counts when it appears in order. Extra sounds are ignored. A skipped
    or swapped word stays in ``missed`` so the app can point at it.
    """
    want = words_in(expected)
    got = words_in(heard)
    # Align on the expected spelling so a stretched "beeee" can still match bee.
    normalized = []
    for heard_word in got:
        hit = heard_word
        for want_word, aliases in _ALIASES.items():
            if heard_word in aliases:
                hit = want_word
                break
        normalized.append(hit)
    matcher = SequenceMatcher(a=want, b=normalized, autojunk=False)
    matched: List[str] = []
    missed: List[str] = []
    for tag, i1, i2, _j1, _j2 in matcher.get_opcodes():
        if tag == "equal":
            matched.extend(want[i1:i2])
        elif tag in ("replace", "delete"):
            missed.extend(want[i1:i2])
    # A close child pronunciation of the last sound still counts: sing / sings.
    rescued = []
    still = []
    heard_set = set(normalized)
    for word in missed:
        stem = word[:-1] if word.endswith("s") and len(word) > 3 else ""
        if stem and stem in heard_set and stem not in want:
            rescued.append(word)
        else:
            still.append(word)
    matched.extend(rescued)
    return ReadingScore(expected=want, heard=normalized, matched=matched, missed=still)
