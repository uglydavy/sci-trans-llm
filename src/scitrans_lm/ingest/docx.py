"""DOCX ingestion utilities.

This module converts DOCX files into PDFs and then delegates to
:func:`scitrans_lm.ingest.pdf.extract_blocks` for text extraction.  Word
processing documents often contain complex formatting, tables and figures
that are best preserved by first converting them to PDF using a tool like
``docx2pdf`` or a headless LibreOffice instance.

Inspiration for this approach comes from PDFMathTranslate, which uses
external conversion to ensure consistent layout before parsing【817073355767553†L92-L124】.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from .pdf import extract_blocks as extract_pdf_blocks

def extract_blocks(
    docx_path: Path,
    pages: Optional[str] = None,
    converter: str = "docx2pdf",
    office_path: Optional[str] = None,
    layout_model: Optional[Any] = None,
    layout_thresh: float = 0.5,
) -> List[Dict[str, Any]]:
    """Extract structured text blocks from a DOCX file.

    This function converts a Word document (.docx) into a PDF and then
    reuses the PDF ingestion logic.  Conversion is performed with the
    ``docx2pdf`` Python package by default, which requires either
    Microsoft Word (on Windows/macOS) or LibreOffice (on Linux) to be
    installed.  You can override the conversion command by setting
    ``converter="soffice"`` to call LibreOffice directly.

    Parameters
    ----------
    docx_path:
        Path to the DOCX file.
    pages:
        Page selection string (passed to PDF ingestion).  Note that page
        numbers refer to the generated PDF pages.
    converter:
        Either ``"docx2pdf"`` (default) or ``"soffice"``.  The latter uses
        LibreOffice’s command line interface if installed.  On Windows,
        ``docx2pdf`` leverages Word via COM; on macOS it uses the same.
    office_path:
        Optional path to the LibreOffice ``soffice`` binary when using
        ``converter="soffice"``.  If ``None``, ``soffice`` is expected to be
        on the system ``PATH``.
    layout_model:
        Optional layout detector passed through to PDF ingestion.
    layout_thresh:
        Detection threshold for the layout model.

    Returns
    -------
    list of dict
        List of blocks as returned by :func:`scitrans_lm.ingest.pdf.extract_blocks`.
    """
    # create a temporary directory to hold the intermediate PDF
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_pdf = Path(tmpdir) / (docx_path.stem + ".pdf")
        if converter == "docx2pdf":
            try:
                from docx2pdf import convert as _docx2pdf_convert  # type: ignore
            except ImportError as exc:
                raise RuntimeError(
                    "docx2pdf is not installed; run `pip install docx2pdf` or set converter='soffice'"
                ) from exc
            # convert using docx2pdf
            _docx2pdf_convert(str(docx_path), str(tmp_pdf))
        elif converter == "soffice":
            # call LibreOffice command line
            soffice = office_path or "soffice"
            cmd = f'"{soffice}" --headless --convert-to pdf --outdir "{tmpdir}" "{docx_path}"'
            ret = os.system(cmd)
            if ret != 0 or not tmp_pdf.exists():
                raise RuntimeError(
                    f"LibreOffice conversion failed (exit code {ret}); make sure soffice is installed and on PATH."
                )
        else:
            raise ValueError(f"Unsupported converter: {converter}")
        # now extract blocks from the generated PDF
        return extract_pdf_blocks(
            tmp_pdf,
            pages=pages,
            layout_model=layout_model,
            layout_thresh=layout_thresh,
        )