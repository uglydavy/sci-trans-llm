"""Masking utilities for translation.

When preparing text for translation, you often need to **preserve
non‑translatable content** such as formulas, table cells, page headers and
footers or inline mathematical notation.  Sending these segments to a
machine translation engine would yield meaningless results or corrupt
symbols.  This module provides a simple mechanism to replace such
segments with placeholders before translation and restore them afterwards.

The design follows the technique used in PDFMathTranslate, where
mathematical expressions and table data are temporarily replaced with
unique tokens.  After translation, the original content is reinserted
using the same tokens.【817073355767553†L92-L124】
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Tuple


# Block labels that should not be translated and will be masked out
NO_TRANSLATE_LABELS = {"Formula", "TableCell", "Header", "Footer", "Code"}


def _generate_token(index: int, kind: str) -> str:
    """Generate a unique placeholder token for a masked segment.

    Tokens use Unicode brackets and include the kind prefix so they
    are unlikely to collide with natural text.  Example: ``⟦FORM0001⟧``.
    """
    return f"⟦{kind[:4].upper()}{index:04d}⟧"


def mask_for_translation(
    blocks: Iterable[Dict[str, Any]], inline_math: bool = True
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Mask non‑translatable blocks and inline math spans.

    Parameters
    ----------
    blocks:
        Iterable of block dictionaries (each with at least ``label`` and
        ``text`` keys).  Typically the output of
        :func:`scitrans_lm.classify.structure.classify_segments`.
    inline_math:
        Whether to mask inline formulas within otherwise translatable
        paragraphs.  If ``True``, any span whose font name contains
        "Math"/"Symbol" or which comprises mostly math characters will be
        replaced with a placeholder within the paragraph text.

    Returns
    -------
    masked_blocks, token_table
        ``masked_blocks`` is a list of blocks where text and spans have
        been replaced with placeholder tokens when necessary.  ``token_table``
        maps tokens to the original content so that it can be restored
        after translation.
    """
    masked: List[Dict[str, Any]] = []
    table: Dict[str, Dict[str, Any]] = {}
    counter = 0
    for block in blocks:
        label = block.get("label", "Paragraph")
        if label in NO_TRANSLATE_LABELS:
            counter += 1
            tok = _generate_token(counter, label)
            table[tok] = {"type": label, "content": block}
            masked.append({**block, "text": tok, "masked": True})
            continue
        # process inline spans for math
        if inline_math and block.get("spans"):
            new_text_parts: List[str] = []
            for span in block["spans"]:
                t = span.get("text", "")
                font_name = span.get("font", "").lower()
                # determine if this span is mathematical: heuristically
                is_math = (
                    any(k in font_name for k in ("symbol", "math"))
                    or sum(ch in "=±×÷≤≥≈∑∏∫√∞" for ch in t) / max(1, len(t)) >= 0.15
                )
                if is_math and t.strip():
                    counter += 1
                    tok = _generate_token(counter, "math")
                    table[tok] = {"type": "InlineMath", "content": span, "block": block}
                    new_text_parts.append(tok)
                else:
                    new_text_parts.append(t)
            masked.append({**block, "text": "".join(new_text_parts), "masked": True})
        else:
            masked.append(block)
    return masked, table


def unmask_text(translated: str, table: Dict[str, Dict[str, Any]]) -> str:
    """Restore inline math placeholders in a translated string.

    Parameters
    ----------
    translated:
        String potentially containing placeholder tokens.
    table:
        Token table returned by :func:`mask_for_translation`.

    Returns
    -------
    str
        ``translated`` with all inline math placeholders replaced by the
        original span text.  Note that block‑level placeholders (Formula,
        TableCell, etc.) are not restored here; they should be handled
        during rendering by inserting the original block content in its
        bounding box.
    """
    out = translated
    for token, info in table.items():
        if info.get("type") == "InlineMath":
            out = out.replace(token, info["content"]["text"])
    return out