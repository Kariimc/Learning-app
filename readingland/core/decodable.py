"""Decide whether a printed word can be read from taught spellings.

A word is readable when it is a sight word, or when every spelling in it has
been taught. Multi-letter patterns such as ``oo`` and ``igh`` must be taught
as units. A silent-e word such as ``kite`` stays unreadable until that pattern
is taught, even though each letter also appears in earlier words.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional, Set

# Longest first. A word that contains one of these must use the taught unit,
# rather than being split into single letters.
PATTERNS = (
    "igh", "tch", "dge",
    "air", "ear", "eer", "oor",
    "sh", "ch", "th", "ck", "ng", "wh", "ph", "qu",
    "ee", "oa", "ai", "ay", "oo", "ow", "oi", "oy", "ea",
    "ar", "or", "er", "ir", "ur",
    "ff", "ll", "ss", "zz",
)

_SILENT_E = re.compile(r"^[bcdfghjklmnpqrstvwxyz]*[aeiou][bcdfghjklmnpqrstvwxyz]e$")


def sight_words(content) -> Set[str]:
    words = {item.label.lower() for item in content.items(4) if item.data.get("kind") == "sight"}
    words.update({"a", "i"})
    return words


def graphemes_from_items(items: Iterable) -> Set[str]:
    taught: Set[str] = set()
    for item in items:
        data = item.data if hasattr(item, "data") else item
        label = (data.get("label") or data.get("id") or "").lower()
        marked = [g.lower() for g in (data.get("graphemes") or [])]
        if marked:
            taught.update(marked)
        else:
            taught.update(_split_label(label))
        if data.get("pattern") == "silent_e" or "silent_e" in marked:
            taught.add("silent_e")
    return taught


def taught_graphemes(content, mastered_ids: Optional[Set[str]] = None) -> Set[str]:
    items = content.items(3)
    if mastered_ids is not None:
        items = [item for item in items if item.id in mastered_ids]
    return graphemes_from_items(items)


def is_silent_e(word: str) -> bool:
    return bool(_SILENT_E.match(word or ""))


def word_is_decodable(word: str, taught: Set[str], sight: Optional[Set[str]] = None) -> bool:
    key = re.sub(r"[^a-z]", "", (word or "").lower())
    if not key:
        return True
    if sight and key in sight:
        return True
    if is_silent_e(key) and "silent_e" not in taught:
        return False
    i = 0
    while i < len(key):
        pattern = next((p for p in PATTERNS if key.startswith(p, i)), None)
        if pattern:
            if pattern not in taught:
                return False
            i += len(pattern)
            continue
        if key[i] not in taught:
            return False
        i += 1
    return True


def text_is_decodable(text: str, content, mastered_ids: Optional[Set[str]] = None) -> bool:
    taught = taught_graphemes(content, mastered_ids)
    sight = sight_words(content)
    for word in re.findall(r"[A-Za-z']+", text or ""):
        if not word_is_decodable(word, taught, sight):
            return False
    return True


def _split_label(label: str) -> Set[str]:
    parts: Set[str] = set()
    i = 0
    while i < len(label):
        pattern = next((p for p in PATTERNS if label.startswith(p, i)), None)
        if pattern:
            parts.add(pattern)
            i += len(pattern)
        else:
            parts.add(label[i])
            i += 1
    return parts
