"""Translator registry and factory functions.

This module maintains a mapping from provider names to translator classes.
Call :func:`get_translator` with the desired provider name and any keyword
arguments to obtain an instance.  Unrecognised names default to the
identity translator.
"""

from __future__ import annotations

from typing import Dict, Optional, Type

from .base import Translator, IdentityTranslator
from .dummy import DummyTranslator
from .openai import OpenAITranslator


_TRANSLATOR_REGISTRY: Dict[str, Type[Translator]] = {
    IdentityTranslator.name: IdentityTranslator,
    DummyTranslator.name: DummyTranslator,
    OpenAITranslator.name: OpenAITranslator,
}


def get_translator(name: str, **kwargs) -> Translator:
    """Return a translator instance by name.

    Parameters
    ----------
    name:
        Translator name (case‑insensitive).  Recognised names include
        ``identity``, ``dummy`` and ``openai``.  Unknown names yield the
        identity translator.
    kwargs:
        Additional keyword arguments passed to the translator constructor.

    Returns
    -------
    Translator
        An instance of the requested translator.
    """
    name_lower = (name or "identity").lower()
    cls = _TRANSLATOR_REGISTRY.get(name_lower)
    if cls is None:
        return IdentityTranslator()
    return cls(**kwargs)