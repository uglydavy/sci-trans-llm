"""Rule‑based classification of text blocks.

After ingestion, each block of text is labelled with a semantic category such
as ``Title``, ``Heading``, ``Paragraph``, ``ListItem``, ``TableCell``, ``FigureCaption``,
``TableCaption``, ``Formula``, ``Header`` or ``Footer``.  These labels guide
downstream processing: for example, formulas and table cells are masked out
before translation, and headings may be translated separately or styled
differently when rendering.

The heuristics implemented here were inspired by the approach used in
PDFMathTranslate, which combines font size, bold/italic style and textual
patterns to determine the role of each block【817073355767553†L92-L124】.  Additional
rules handle lists, figure/table captions, references and page headers/footers.

See :mod:`scitrans_lm.classify.layout_yolo` for an optional neural layout
detector that can mark blocks as tables or figures before classification.
"""

from __future__ import annotations

import re
from statistics import median
from typing import Any, Dict, Iterable, List


_MATH_CHARS = set(
    "=+-*/^_≈≃≤≥∑∏∫√∞∇→←↦·⋅⊂⊃⊆⊇∈∉∧∨∀∃∂°λμπσΩαβγδθϕφψωΓΔΘΛΞΠΣΥΦΨΩ"
)

_HWORDS = re.compile(r"^(abstract|résumé|keywords|mots[- ]clés|references|bibliography)\b", re.I)
_NUM_HEADING = re.compile(r"^\s*\d+(\.\d+)*\s+\S")
_PRICE_LINE = re.compile(r"^\s*[0-9][0-9\.\s,]*(\s*(XOF|CFA|USD|EUR|¥|₩|£|₽|₹))?\s*$", re.I)
_DATE_LINE = re.compile(r"(date|^|\s)(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})(\s|$)", re.I)


def _math_ratio(text: str) -> float:
    """Compute the proportion of characters in ``text`` that are math symbols."""
    if not text:
        return 0.0
    m = sum(ch in _MATH_CHARS for ch in text)
    return m / max(1, len(text))


def classify_segments(segments: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Assign a semantic label to each block.

    The input should be a list of blocks as returned by
    :func:`scitrans_lm.ingest.pdf.extract_blocks` or similar.  This function
    enriches each block with a ``label`` key indicating its category.

    The classification heuristics are purely rule‑based and transparent.
    They use the following cues:

    * **Region**: blocks marked ``region='table'`` are labelled ``TableCell``.
    * **Repetition**: text that appears on multiple pages in the same position
      is labelled as ``Header`` or ``Footer``.
    * **Math ratio**: if more than 12 % of characters are math symbols or the
      font name contains "Symbol" or "Math", the block is labelled ``Formula``.
    * **Keywords**: short blocks beginning with "Abstract", "Keywords" or
      "References" are labelled ``Heading``.
    * **Numbered headings**: strings like "1. Introduction" or "2.1 …" are
      labelled ``Heading``.
    * **Title**: the largest text on the first page located near the top.
    * **Heading**: short bold or large text segments that are not price lines
      are labelled ``Heading``.
    * **List item**: blocks starting with a bullet or enumeration pattern
      (e.g. ``•``, "-", "1.", "a.") are labelled ``ListItem``.
    * **Figure/Table captions**: text beginning with "Figure 1", "Fig. 2",
      "Table 3" or "Tab. 4" is labelled accordingly.
    * **Page numbers**: short numeric strings near the bottom of a page are
      labelled ``Footer``.
    * All other blocks default to ``Paragraph``.

    The output list preserves the order of input blocks but adds a ``label``
    field.  Downstream code should inspect this label to decide how to
    process each block.
    """
    segs = list(segments)
    if not segs:
        return []
    # map pages to their heights
    page_heights: Dict[int, float] = {}
    for s in segs:
        p = s.get("page", 0)
        _, ph = s.get("page_size", (1.0, 1.0))
        if ph > 0:
            page_heights[p] = ph
    # compute body font median to distinguish headings
    body_sizes = [float(s.get("avg_font_size", 0.0)) for s in segs if s.get("avg_font_size", 0.0) > 0]
    body = median(body_sizes) if body_sizes else 11.0
    # largest font on first page for title detection
    max_first = 0.0
    for s in segs:
        if s.get("page", 0) == 0:
            max_first = max(max_first, float(s.get("avg_font_size", 0.0)))
    # count occurrences of each text (case‑insensitive) to detect repeated headers/footers
    counts: Dict[str, int] = {}
    for s in segs:
        t = (s.get("text") or "").strip().lower()
        if t:
            counts[t] = counts.get(t, 0) + 1
    output: List[Dict[str, Any]] = []
    for s in segs:
        text = (s.get("text") or "").strip()
        page = int(s.get("page", 0))
        x0, y0, x1, y1 = s.get("bbox", (0.0, 0.0, 0.0, 0.0))
        ph = page_heights.get(page, 1.0)
        avg = float(s.get("avg_font_size", 0.0))
        bold = bool(s.get("bold", False))
        region = s.get("region", "body")
        words = len(text.split())
        label = "Paragraph"
        # region‑based override
        if region == "table":
            label = "TableCell"
        else:
            # repeated header/footer detection
            if counts.get(text.lower(), 0) >= 2:
                if y0 <= 0.12 * ph:
                    label = "Header"
                elif y1 >= 0.88 * ph:
                    label = "Footer"
            # mathematical formulae
            if label == "Paragraph":
                if (_math_ratio(text) >= 0.12 or any("symbol" in f.lower() or "math" in f.lower() for f in s.get("fonts", []))) and not (_DATE_LINE.search(text) or _PRICE_LINE.match(text)):
                    label = "Formula"
            # list items
            if label == "Paragraph":
                if re.match(r"^\s*(?:[\u2022\*\-\+]\s+|\(?\d+\)\s+|\d+\.\s+|[a-z]\)\s+|[a-z]\.\s+)", text):
                    label = "ListItem"
            # captions
            if label == "Paragraph":
                if re.match(r"^(figure|fig\.|table|tab\.)\s*[\dIVX]+", text, re.I):
                    label = "FigureCaption" if text.lower().startswith(("fig", "figure")) else "TableCaption"
            # keyword headings
            if label == "Paragraph":
                if _HWORDS.match(text) and words <= 8:
                    label = "Heading"
            # numbered headings
            if label == "Paragraph":
                if _NUM_HEADING.match(text) and words <= 14:
                    label = "Heading"
            # title detection (first page, largest font, near top)
            if label == "Paragraph":
                if page == 0 and avg >= max_first - 0.1 and y0 <= 0.35 * ph and words >= 4 and not _PRICE_LINE.match(text):
                    label = "Title"
            # generic headings (bold or larger than body)
            if label == "Paragraph":
                if (bold or avg >= body * 1.18) and words <= 12 and not _PRICE_LINE.match(text):
                    label = "Heading"
            # footers (small numbers at bottom)
            if label == "Paragraph":
                if words <= 3 and avg <= body * 0.85 and y1 >= 0.90 * ph and text.isdigit():
                    label = "Footer"
        output.append({**s, "label": label})
    return output