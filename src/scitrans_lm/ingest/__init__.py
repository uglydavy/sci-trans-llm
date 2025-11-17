"""Back‑ends for ingesting documents into structured text blocks.

Use :func:`scitrans_lm.ingest.pdf.extract_blocks` for PDFs,
:func:`scitrans_lm.ingest.docx.extract_blocks` for DOCX files,
:func:`scitrans_lm.ingest.html.extract_blocks` for HTML, or
:func:`scitrans_lm.ingest.ocr.extract_blocks` for scanned PDFs or images.

You can extend this package by adding additional modules that follow the
same pattern: return a list of block dictionaries with at least the keys
``page``, ``page_size``, ``bbox``, ``text``, ``avg_font_size``,
``fonts``, ``bold``, ``italic``, ``colors``, ``spans``, ``region`` and
``column``.
"""

from .pdf import extract_blocks as extract_pdf_blocks  # noqa: F401
from .docx import extract_blocks as extract_docx_blocks  # noqa: F401
from .html import extract_blocks as extract_html_blocks  # noqa: F401
from .ocr import extract_blocks as extract_ocr_blocks  # noqa: F401

__all__ = [
    "extract_pdf_blocks",
    "extract_docx_blocks",
    "extract_html_blocks",
    "extract_ocr_blocks",
]