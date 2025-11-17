"""Abstract base classes for translation providers.

Translators implement a simple interface with a single method
:meth:`Translator.translate` that accepts a list of strings (chunks) and
returns a list of translated strings of the same length.  Providers may
batch requests, apply glossaries or adapt to the specific API semantics.

You can add new providers by subclassing :class:`Translator` and
registering your class in :func:`scitrans_lm.translate.manager.get_translator`.
"""

from __future__ import annotations

from typing import List


class Translator:
    """Abstract base class for translation providers."""

    name: str = "base"

    def translate(self, texts: List[str], source_lang: str, target_lang: str) -> List[str]:  # pragma: no cover
        """Translate a list of strings.

        Implementations should override this method.  The default
        implementation simply returns the input unchanged.
        """
        raise NotImplementedError


class IdentityTranslator(Translator):
    """A trivial translator that returns the input without changes.

    Useful for testing the pipeline without incurring translation costs.
    """
    name = "identity"

    def translate(self, texts: List[str], source_lang: str, target_lang: str) -> List[str]:
        return texts