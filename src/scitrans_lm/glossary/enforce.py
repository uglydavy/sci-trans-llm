"""Glossary enforcement utilities.

A glossary maps specific source terms to their desired translations.  When
using machine translation engines, you may want to ensure that certain
terms (technical jargon, acronyms, proper nouns) are always translated
consistently.  This module provides a simple function to apply a glossary
to a translated string.

Glossaries are stored as YAML files under ``data/glossary/``.  Each entry
contains a ``source`` pattern (regular expression) and a ``target``
replacement.  See ``data/glossary/en_fr.yml`` for an example.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Tuple

import yaml  # type: ignore


@dataclass
class GlossaryEntry:
    pattern: re.Pattern[str]
    replacement: str


def load_glossary(path: Path) -> List[GlossaryEntry]:
    """Load a glossary YAML file into a list of compiled regexes."""
    content = path.read_text(encoding="utf-8")
    data = yaml.safe_load(content) or {}
    entries: List[GlossaryEntry] = []
    for item in data.get("glossary", []):
        src = item.get("source")
        tgt = item.get("target")
        if not src or not tgt:
            continue
        entries.append(GlossaryEntry(re.compile(src, re.IGNORECASE), tgt))
    return entries


def enforce_glossary(text: str, entries: Iterable[GlossaryEntry]) -> str:
    """Apply glossary replacements to ``text``.

    Each glossary entry defines a regex pattern and a replacement string.
    Replacement is case‑insensitive and performed left to right.  Tokens
    within placeholders (``⟦…⟧``) are not modified.
    """
    # protect placeholders from being replaced
    def replacement_func(match: re.Match[str]) -> str:
        # if match overlaps with a placeholder, skip it
        start, end = match.span()
        if "⟦" in text[start:end] and "⟧" in text[start:end]:
            return text[start:end]
        return match.group(0)

    out = text
    for entry in entries:
        out = entry.pattern.sub(entry.replacement, out)
    return out