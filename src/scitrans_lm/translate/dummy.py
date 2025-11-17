"""Dummy translation provider for testing.

This translator simply appends a language tag to each string.  It is
intended for use in unit tests and demonstrations where you want to see
that the translation pipeline is functioning end‑to‑end without calling
external services.  Do not use this in production.
"""

from __future__ import annotations

from typing import List

from .base import Translator


class DummyTranslator(Translator):
    """A translator that annotates input text without actually translating."""
    name = "dummy"

    def translate(self, texts: List[str], source_lang: str, target_lang: str) -> List[str]:
        suffix = f"[{target_lang}]"
        return [t + suffix for t in texts]