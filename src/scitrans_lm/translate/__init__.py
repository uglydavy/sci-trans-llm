"""Translation providers.

Use :func:`scitrans_lm.translate.get_translator` to obtain a translator by name.
Available translators include:

* ``identity`` – returns input unchanged (for testing).
* ``dummy`` – appends the target language code (for demonstrations).
* ``openai`` – calls OpenAI’s ChatCompletion API to perform translation.

You can register additional providers by adding new modules with a
``Translator`` subclass and updating the registry in
:func:`scitrans_lm.translate.manager.get_translator`.
"""

from .base import Translator, IdentityTranslator  # noqa: F401
from .dummy import DummyTranslator  # noqa: F401
from .openai import OpenAITranslator  # noqa: F401
from .manager import get_translator  # noqa: F401

__all__ = ["Translator", "IdentityTranslator", "DummyTranslator", "OpenAITranslator", "get_translator"]