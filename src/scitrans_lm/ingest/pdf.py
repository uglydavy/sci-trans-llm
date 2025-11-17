"""PDF ingestion utilities.

The :mod:`scitrans_lm.ingest.pdf` module contains functions to extract structured
text from PDF files using PyMuPDF.  Each text block returned by these functions
includes its bounding box, font metadata, colour and page information, which
later stages can use to reconstruct the layout.  Optionally, a layout model
such as DocLayout‑YOLO can be used to detect tables, figures or charts so
that they can be treated differently during classification and rendering.

This module exposes two primary entry points:

* :func:`extract_spans` returns a flat list of text spans with fine‑grained
  metadata.  Spans correspond to contiguous runs of characters sharing the
  same font properties.  Use this function for debugging or when you need
  per‑span information.

* :func:`extract_blocks` groups spans into larger blocks (roughly paragraphs)
  and computes aggregate statistics (e.g. average font size, colours) for
  each block.  Blocks include a ``region`` field that may be set to ``"table"``
  when a table is detected by the layout detector.  Downstream code should
  prefer blocks over spans when performing classification and translation.

The design here follows the approach described in the PDFMathTranslate tool
documentation, which emphasises layout‑aware extraction using PyMuPDF and
optionally a YOLO‑based layout detector【817073355767553†L92-L124】.

"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import fitz  # PyMuPDF


def _color_int_to_rgb(n: int) -> Tuple[int, int, int]:
    """Convert a 24‑bit integer colour to an (R, G, B) tuple.

    PyMuPDF returns colours as integers packed into three bytes (0xRRGGBB).
    This helper unpacks such a value into separate channels.
    """
    return ((n >> 16) & 255, (n >> 8) & 255, n & 255)


def extract_spans(pdf_path: Path, pages: Optional[str] = None) -> List[Dict[str, Any]]:
    """Extract raw text spans from a PDF.

    Each span corresponds to a contiguous run of text sharing the same font,
    size and colour.  This low‑level representation is primarily useful for
    debugging or when building your own block grouping logic.  For most
    applications you should call :func:`extract_blocks` instead, which groups
    spans into paragraphs and computes aggregate statistics.

    Parameters
    ----------
    pdf_path:
        Path to the PDF file to parse.
    pages:
        Optional string specifying which pages to extract.  Use comma‑separated
        indices (1‑based) or ranges (e.g. "1,3-5").  If ``None`` (default),
        all pages are processed.

    Returns
    -------
    list of dict
        A list of dictionaries, one per span, with the following keys:

        - ``page``: zero‑based page index.
        - ``bbox``: (x0, y0, x1, y1) bounding box in PDF coordinate space.
        - ``text``: the span text.
        - ``font``: font name.
        - ``size``: font size (float).
        - ``color``: (R, G, B) colour tuple.
        - ``bold``: boolean indicating bold style.
        - ``italic``: boolean indicating italic style.

    Notes
    -----
    This function uses ``page.get_text("dict")`` rather than ``rawdict``
    because the latter omits the ``text`` field for spans.  The dictionary
    returned by PyMuPDF contains a list of blocks; each block has lines,
    and each line has spans.  See the PyMuPDF documentation for details.
    """
    doc = fitz.open(pdf_path)
    selected = _parse_page_spec(pages, doc.page_count)
    spans: List[Dict[str, Any]] = []
    for i, page in enumerate(doc):
        if i not in selected:
            continue
        blocks = page.get_text("dict").get("blocks", [])
        for block in blocks:
            if block.get("type", 0) != 0:
                # skip image and drawing blocks
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    text = span.get("text", "")
                    if not text.strip():
                        continue
                    font_name: str = span.get("font", "")
                    size = float(span.get("size", 0.0))
                    flags = int(span.get("flags", 0))
                    color_int = int(span.get("color", 0))
                    rgb = _color_int_to_rgb(color_int)
                    bold = (flags & 2) != 0 or ("Bold" in font_name)
                    italic = (flags & 1) != 0 or ("Italic" in font_name)
                    spans.append({
                        "page": i,
                        "bbox": tuple(span.get("bbox", (0, 0, 0, 0))),
                        "text": text,
                        "font": font_name,
                        "size": size,
                        "color": rgb,
                        "bold": bold,
                        "italic": italic,
                    })
    doc.close()
    return spans


def _parse_page_spec(spec: Optional[str], page_count: int) -> set[int]:
    """Parse a page specification string into a set of page indices.

    The input string may contain comma‑separated indices or ranges (1‑based).
    ``None`` means all pages.  Out‑of‑range values are ignored.
    """
    if spec is None:
        return set(range(page_count))
    indices: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_str, end_str = part.split("-", 1)
            try:
                start = max(1, int(start_str))
                end = min(page_count, int(end_str))
                indices.update(range(start - 1, end))
            except ValueError:
                continue
        else:
            try:
                idx = int(part)
                if 1 <= idx <= page_count:
                    indices.add(idx - 1)
            except ValueError:
                continue
    return indices


def extract_blocks(
    pdf_path: Path,
    pages: Optional[str] = None,
    layout_model: Optional[Any] = None,
    layout_thresh: float = 0.5,
) -> List[Dict[str, Any]]:
    """Extract structured text blocks from a PDF.

    This is the primary ingestion function.  It parses the specified pages of
    a PDF using PyMuPDF and groups raw spans into larger blocks (roughly
    corresponding to paragraphs).  It computes aggregated metadata for each
    block, including average font size, font family list, colour set and
    flags indicating bold/italic usage.  Blocks are sorted by reading order
    (column, then top‑to‑bottom) so that classification operates on a
    logically ordered sequence.

    Parameters
    ----------
    pdf_path:
        Path to the PDF file to ingest.
    pages:
        Optional page specification as in :func:`extract_spans`.
    layout_model:
        An optional layout detection model.  This should be a callable that
        accepts a page image and returns a list of bounding boxes with class
        labels (e.g. ``{"bbox": (x0,y0,x1,y1), "label": "table", "score": 0.9}``).
        If provided, detected tables will set the ``region`` of corresponding
        blocks to ``"table"``.  You can pass a pre‑loaded DocLayout‑YOLO model
        (see :mod:`scitrans_lm.classify.layout_yolo`) here.  If ``None``, no
        layout detection is performed and blocks are labelled ``"body"`` by default.
    layout_thresh:
        Detection score threshold above which a detected object is considered
        valid.  Only used when ``layout_model`` is provided.

    Returns
    -------
    list of dict
        A list of blocks with keys:

        - ``page``: zero‑based page index.
        - ``page_size``: (width, height) of the page.
        - ``bbox``: bounding box of the block.
        - ``text``: concatenated text of the block.
        - ``avg_font_size``: average font size across spans.
        - ``fonts``: sorted list of font names used in the block.
        - ``bold``: whether any span in the block is bold.
        - ``italic``: whether any span in the block is italic.
        - ``colors``: list of unique colours used in the block.
        - ``spans``: list of span dictionaries comprising the block.
        - ``region``: ``"table"`` if a table was detected overlapping this block,
          otherwise ``"body"``.
        - ``column``: column index (0 for single‑column documents; 0/1 for two
          columns).  Determined by splitting the page at its midpoint.

    See Also
    --------
    :func:`extract_spans` for a low‑level extraction function.
    :mod:`scitrans_lm.classify.layout_yolo` for an example layout model.
    """
    doc = fitz.open(pdf_path)
    selected = _parse_page_spec(pages, doc.page_count)
    results: List[Dict[str, Any]] = []

    for page_index, page in enumerate(doc):
        if page_index not in selected:
            continue
        page_width, page_height = page.rect.width, page.rect.height
        # run layout detection if a model is provided
        detected_tables: List[Tuple[float, float, float, float]] = []
        if layout_model is not None:
            # Render page to a pixmap for detection.  Downscale to speed up detection.
            # Note: we use a low resolution because DocLayout‑YOLO is resolution invariant.
            pix = page.get_pixmap(matrix=fitz.Matrix(1/4, 1/4), colorspace=fitz.csRGB)
            from PIL import Image  # type: ignore
            image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            # call the model; each detection should have bbox in page coordinates.
            detections = layout_model(image)
            # scale bboxes back to original page size
            scale_x = page_width / pix.width
            scale_y = page_height / pix.height
            for det in detections:
                if det.get("score", 0.0) >= layout_thresh and det.get("label") == "table":
                    x0, y0, x1, y1 = det["bbox"]
                    detected_tables.append((x0*scale_x, y0*scale_y, x1*scale_x, y1*scale_y))

        # gather blocks from text
        text_blocks = [b for b in page.get_text("dict").get("blocks", []) if b.get("type", 0) == 0]
        block_list: List[Dict[str, Any]] = []
        for block in text_blocks:
            bb = tuple(block.get("bbox", (0, 0, 0, 0)))
            lines = block.get("lines", [])
            texts: List[str] = []
            fonts: set[str] = set()
            sizes: List[float] = []
            colors: set[Tuple[int, int, int]] = set()
            bold_any = False
            italic_any = False
            spans_list: List[Dict[str, Any]] = []
            for line in lines:
                parts: List[str] = []
                for span in line.get("spans", []):
                    txt = span.get("text", "")
                    if not txt:
                        continue
                    font_name = span.get("font", "")
                    size = float(span.get("size", 0.0))
                    flags = int(span.get("flags", 0))
                    color_int = int(span.get("color", 0))
                    rgb = _color_int_to_rgb(color_int)
                    is_bold = (flags & 2) != 0 or ("Bold" in font_name)
                    is_italic = (flags & 1) != 0 or ("Italic" in font_name)
                    fonts.add(font_name)
                    sizes.append(size)
                    colors.add(rgb)
                    bold_any |= is_bold
                    italic_any |= is_italic
                    spans_list.append({
                        "text": txt,
                        "font": font_name,
                        "size": size,
                        "color": rgb,
                        "bold": is_bold,
                        "italic": is_italic,
                        "bbox": tuple(span.get("bbox", (0,0,0,0))),
                    })
                    parts.append(txt)
                if parts:
                    texts.append("".join(parts))
            text = "\n".join(texts).strip()
            if not text:
                continue
            avg_size = (sum(sizes) / len(sizes)) if sizes else 0.0
            region = "body"
            # mark as table if overlaps with any detected table bbox
            for tbb in detected_tables:
                if _bbox_intersects(bb, tbb):
                    region = "table"
                    break
            block_list.append({
                "page": page_index,
                "page_size": (page_width, page_height),
                "bbox": bb,
                "text": text,
                "avg_font_size": avg_size,
                "fonts": sorted(fonts),
                "bold": bold_any,
                "italic": italic_any,
                "colors": [list(c) for c in sorted(colors)],
                "spans": spans_list,
                "region": region,
            })
        # assign column indices for multi‑column layouts
        _assign_columns(block_list, page_width)
        # sort by column then vertical position
        block_list.sort(key=lambda b: (b.get("column", 0), b["bbox"][1], b["bbox"][0]))
        results.extend(block_list)
    doc.close()
    return results


def _bbox_intersects(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
    """Return True if two bounding boxes intersect."""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    return not (ax1 <= bx0 or bx1 <= ax0 or ay1 <= by0 or by1 <= ay0)


def _assign_columns(blocks: List[Dict[str, Any]], page_width: float) -> None:
    """Assign a ``column`` index to each block.

    If a page contains at least six blocks, we guess it may be two‑column
    layout.  We split the page at its midpoint and label blocks on the
    left as column 0 and those on the right as column 1.  If only one
    column is detected, all blocks are assigned column 0.
    """
    if len(blocks) < 6:
        for b in blocks:
            b["column"] = 0
        return
    mid_x = page_width / 2
    left_count = sum(1 for b in blocks if (b["bbox"][0] + b["bbox"][2]) / 2 < mid_x)
    right_count = len(blocks) - left_count
    if left_count >= 3 and right_count >= 3:
        for b in blocks:
            cx = (b["bbox"][0] + b["bbox"][2]) / 2
            b["column"] = 0 if cx < mid_x else 1
    else:
        for b in blocks:
            b["column"] = 0