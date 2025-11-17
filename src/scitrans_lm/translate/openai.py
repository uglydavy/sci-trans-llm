"""OpenAI translation provider.

This module defines a translator that uses OpenAI's API to translate text.
You must set the ``OPENAI_API_KEY`` environment variable or pass a key
explicitly.  The translator sends each chunk to the OpenAI ChatCompletion
API with a system prompt instructing it to translate from the source
language to the target language while preserving placeholders (tokens
delimited by Unicode brackets).  It returns the translated strings in
order.

**Important:**  The code in this file depends on the external ``openai``
package and will raise an exception if it is not installed.  We do not
call the API during unit tests; instead, you should mock the response or
use the dummy translator.  Check the OpenAI usage policies and pricing
before using this provider.
"""

from __future__ import annotations

import os
from typing import List

try:
    import openai  # type: ignore
except ImportError as exc:
    openai = None  # type: ignore

from .base import Translator


class OpenAITranslator(Translator):
    """Translate text using OpenAI's ChatCompletion API."""
    name = "openai"

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-3.5-turbo-1106") -> None:
        if openai is None:
            raise ImportError("openai package is not installed; run `pip install openai`")
        key = api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ValueError("OpenAI API key not provided.  Set OPENAI_API_KEY environment variable.")
        openai.api_key = key
        self.model = model

    def translate(self, texts: List[str], source_lang: str, target_lang: str) -> List[str]:
        results: List[str] = []
        # build a single system message to instruct translation while preserving placeholders
        system_prompt = (
            "You are a translation engine. Translate the provided text from "
            f"{source_lang} to {target_lang}. Do not translate tokens enclosed "
            "in double square brackets like ⟦FORM0001⟧ or ⟦MATH0002⟧; leave them unchanged."
        )
        for text in texts:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text},
            ]
            try:
                response = openai.ChatCompletion.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.0,
                )
                result_text = response.choices[0].message.content.strip()
                results.append(result_text)
            except Exception as exc:
                # on failure, fall back to returning the original
                results.append(text)
        return results