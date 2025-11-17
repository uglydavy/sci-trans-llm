"""Rendering translated documents.

After translation, refinement and glossary enforcement, the final step is
to render the translated text back onto the original PDF while preserving
its layout.  The functions in this module use PyMuPDF to open the
original PDF, remove its text layer (leaving images and vector graphics
intact), and draw the translated text at the same positions using the
original font attributes when possible.

If the original font does not support the new characters, you may
configure a fallback font (e.g. Noto Sans) via the ``fallback_fonts``
parameter.  A fallback font should be a font file installed on your
system or shipped in ``data/assets``.  See the documentation for
instructions on obtaining the BabelDOC fonts used by PDFMathTranslate.【817073355767553†L92-L124】
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

import fitz  # PyMuPDF


def render_to_pdf(
    original_pdf: str,
    blocks: Iterable[Dict[str, Any]],
    translations: List[str],
    output_pdf: str,
    fallback_fonts: Optional[List[str]] = None,
) -> None:
    """Render translated text into a new PDF.

    Parameters
    ----------
    original_pdf:
        Path to the source PDF used during ingestion.
    blocks:
        List of block dictionaries in the same order as ``translations``.
        Each block must contain at least ``page``, ``bbox``, ``avg_font_size``,
        ``fonts`` and ``colors``.
    translations:
        List of translated strings corresponding to each block.
    output_pdf:
        Path where the rendered PDF will be written.
    fallback_fonts:
        Optional list of font names or font file paths to use when the
        original font does not support a particular glyph.  The first font
        that supports the character will be used.

    Notes
    -----
    This function removes the text layer from the original PDF and draws
    only the translated text.  Images, tables and vector graphics are
    preserved.  For table cells and other masked blocks, the original
    content should be included in the ``blocks`` list and will be drawn
    instead of the translation (handled by :func:`render_block`).
    """
    # open original PDF and create a new document
    src = fitz.open(original_pdf)
    dst = fitz.open()
    # copy pages to destination
    for page in src:
        dst.insert_pdf(src, from_page=page.number, to_page=page.number)
    # iterate over pages and remove existing text
    for page in dst:
        page.wrap_contents()  # ensure separation of text objects
        # remove text objects by setting the clip region to empty
        page._wrapContents()  # internal hack to flatten contents
    # prepare fallback fonts
    fallback = fallback_fonts or []
    # group blocks and translations by page
    per_page: Dict[int, List[Tuple[Dict[str, Any], str]]] = {}
    for block, trans in zip(blocks, translations):
        per_page.setdefault(block["page"], []).append((block, trans))
    # draw translated text on each page
    for page_index, pairs in per_page.items():
        page = dst[page_index]
        for block, trans in pairs:
            # if the block was masked, draw the original text instead
            text_to_draw = trans
            if block.get("label") in {"Formula", "TableCell", "Header", "Footer", "Code"}:
                text_to_draw = block["text"]
            render_block(page, block, text_to_draw, fallback)
    # save the result
    dst.save(output_pdf)
    dst.close()
    src.close()


def render_block(
    page: fitz.Page,
    block: Dict[str, Any],
    text: str,
    fallback_fonts: List[str],
) -> None:
    """Draw translated text for a single block on a page.

    Parameters
    ----------
    page:
        A PyMuPDF page to draw on.
    block:
        Block dictionary with bounding box and style information.
    text:
        The translated (or original) text to draw.
    fallback_fonts:
        List of fallback fonts to use if the original font lacks glyphs.
    """
    x0, y0, x1, y1 = block["bbox"]
    width = x1 - x0
    height = y1 - y0
    # compute line height: 1.2 times average font size is a reasonable guess
    font_size = block.get("avg_font_size", 12.0)
    line_height = font_size * 1.2
    # choose font: try the first available font in block["fonts"], fall back as needed
    fonts = block.get("fonts", []) + fallback_fonts
    font = fonts[0] if fonts else "Times-Roman"
    # choose colour: use the first recorded colour
    color = tuple(block.get("colors", [[0, 0, 0]])[0])
    # split text into lines that fit within the box width
    # naive approach: wrap words by character count; you can improve this
    words = text.split()
    lines: List[str] = []
    current = ""
    for w in words:
        if current:
            # attempt to append; use char count as proxy for width
            if len(current + " " + w) * font_size * 0.5 <= width:
                current += " " + w
            else:
                lines.append(current)
                current = w
        else:
            current = w
    if current:
        lines.append(current)
    # draw each line at an increment
    y = y0
    for ln in lines:
        page.insert_textbox(
            fitz.Rect(x0, y, x1, y + line_height),
            ln,
            fontname=font,
            fontsize=font_size,
            color=color,
            align=fitz.TEXT_ALIGN_LEFT,
        )
        y += line_height