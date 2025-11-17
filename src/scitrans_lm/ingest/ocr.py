"""OCR ingestion utilities.

This module performs optical character recognition on images or scanned PDFs.
It uses ``pytesseract`` to extract word-level information and groups words
into line blocks.  It is useful when dealing with PDFs that contain only
images (e.g. scanned documents) or standalone image files.

To use this module you must install the ``pytesseract`` and ``Pillow``
packages and have the ``tesseract`` executable available on your system.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Dict, List, Optional

import fitz  # PyMuPDF

try:
    # These optional dependencies may not be installed.  They will be imported
    # lazily inside the extract function.
    import pytesseract  # type: ignore
    from PIL import Image  # type: ignore
except ImportError:
    pytesseract = None  # type: ignore
    Image = None  # type: ignore


def _emit_blocks(page_idx: int, width: int, height: int, records: List[Dict[str, Any]], out: List[Dict[str, Any]]) -> None:
    """Group tesseract OCR results by line and emit paragraphs into ``out``."""
    # group words by block/paragraph/line numbers
    by_line: Dict[tuple[int, int, int], List[Dict[str, Any]]] = {}
    for r in records:
        if r.get("conf", "-1") in ("-1", -1):
            continue
        text = r.get("text", "").strip()
        if not text:
            continue
        key = (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))
        by_line.setdefault(key, []).append(r)
    for key, words in by_line.items():
        xs: List[int] = []
        ys: List[int] = []
        texts: List[str] = []
        for w in words:
            xs.extend([int(w["left"]), int(w["left"]) + int(w["width"])])
            ys.extend([int(w["top"]), int(w["top"]) + int(w["height"])])
            texts.append(w["text"])
        if not texts:
            continue
        out.append({
            "page": page_idx,
            "page_size": (float(width), float(height)),
            "bbox": (float(min(xs)), float(min(ys)), float(max(xs)), float(max(ys))),
            "text": " ".join(texts),
            "avg_font_size": 0.0,
            "fonts": [],
            "bold": False,
            "italic": False,
            "colors": [[0, 0, 0]],
            "spans": [],
            "region": "body",
            "column": 0,
        })


def extract_blocks(path: Path, dpi: int = 200, lang: str = "eng") -> List[Dict[str, Any]]:
    """Perform OCR on a PDF or image file.

    Parameters
    ----------
    path:
        Path to a PDF or an image file (png, jpg, tif).
    dpi:
        Resolution used when rasterising PDF pages.  Higher values improve
        accuracy but slow down processing.
    lang:
        Tesseract language code.  Use multiple languages by separating codes
        with ``+`` (e.g. ``"eng+fra"``).

    Returns
    -------
    list of dict
        A list of blocks similar to those produced by PDF ingestion.  These
        blocks contain recognised text but no font or colour metadata.
    """
    # lazily import OCR dependencies to avoid module import failure if pytesseract
    # and Pillow are not installed.  Raise a clear error only when OCR is used.
    if pytesseract is None or Image is None:
        raise ImportError(
            "pytesseract and Pillow must be installed to use the OCR ingestion back‑end"
        )
    p = Path(path)
    out: List[Dict[str, Any]] = []
    if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
        img = Image.open(str(p))
        data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
        records = [dict(zip(data.keys(), vals)) for vals in zip(*data.values())]
        _emit_blocks(0, img.width, img.height, records, out)
        return out
    # otherwise treat as PDF
    doc = fitz.open(str(p))
    for page_index, page in enumerate(doc):
        # rasterise page at desired DPI
        matrix = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB)
        img = Image.open(io.BytesIO(pix.tobytes()))
        data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
        records = [dict(zip(data.keys(), vals)) for vals in zip(*data.values())]
        _emit_blocks(page_index, img.width, img.height, records, out)
    doc.close()
    return out