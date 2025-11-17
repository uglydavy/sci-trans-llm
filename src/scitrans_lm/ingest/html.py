"""HTML ingestion utilities.

This module provides a simple parser for HTML documents.  It uses
BeautifulSoup and lxml to walk through heading, paragraph, list and code
elements and converts them into the same block format returned by the PDF
ingester.  HTML ingestion is useful when translating web pages or rich
digital articles.  For scanned pages or PDFs with no embedded text,
consider using the OCR back‑end in :mod:`scitrans_lm.ingest.ocr`.

Note: HTML elements rarely have coordinate information.  We assign a
virtual page size and set all bounding boxes to (0,0,0,0).  The
``avg_font_size`` field is estimated from the heading level; you may
override it downstream if needed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from bs4 import BeautifulSoup


def _style_flags(style: str) -> Dict[str, Any]:
    """Extract basic style flags from an inline CSS style string."""
    out = {"bold": False, "italic": False, "color": None, "avg_font_size": 0.0}
    if not style:
        return out
    s = style.lower()
    if "font-weight" in s and any(k in s for k in ("bold", "600", "700", "800", "900")):
        out["bold"] = True
    if "font-style" in s and "italic" in s:
        out["italic"] = True
    if "color:" in s:
        try:
            out["color"] = s.split("color:")[1].split(";")[0].strip()
        except Exception:
            pass
    if "font-size" in s:
        try:
            fs = s.split("font-size:")[1].split(";")[0].strip()
            out["avg_font_size"] = float(fs.rstrip("px").rstrip("pt"))
        except Exception:
            pass
    return out


def extract_blocks(html_path: Path) -> List[Dict[str, Any]]:
    """Parse an HTML file into text blocks.

    Parameters
    ----------
    html_path:
        Path to an HTML file.

    Returns
    -------
    list of dict
        A list of blocks with keys matching those returned by
        :func:`scitrans_lm.ingest.pdf.extract_blocks`, except that ``bbox``
        values are all (0,0,0,0) and ``page_size`` is a dummy value (800, 1000).
    """
    html = Path(html_path).read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "lxml")
    page_w, page_h = 800.0, 1000.0
    blocks: List[Dict[str, Any]] = []
    tags = soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "code", "blockquote"])
    for tag in tags:
        text = tag.get_text(" ", strip=True)
        if not text:
            continue
        st = _style_flags(tag.get("style") or "")
        label_hint: str = "Paragraph"
        if tag.name.startswith("h"):
            label_hint = "Heading"
        elif tag.name == "li":
            label_hint = "ListItem"
        elif tag.name in ("pre", "code"):
            label_hint = "Code"
        blocks.append({
            "page": 0,
            "page_size": (page_w, page_h),
            "bbox": (0.0, 0.0, 0.0, 0.0),
            "text": text,
            "avg_font_size": st.get("avg_font_size") or (24.0 if tag.name == "h1" else 18.0 if tag.name == "h2" else 14.0 if tag.name == "h3" else 12.0),
            "fonts": [],
            "bold": st.get("bold", False),
            "italic": st.get("italic", False),
            "colors": [[0, 0, 0]] if not st.get("color") else [st.get("color")],
            "spans": [],
            "region": "body",
            "label_hint": label_hint,
            "column": 0,
        })
    return blocks