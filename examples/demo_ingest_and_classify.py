"""Demo script for ingesting and classifying a document.

Run this script with ``python -m examples.demo_ingest_and_classify --input file.pdf``
to see how the ingestion and classification stages work.  It will print
each block along with its label.  If you omit ``--input``, the script
generates a small synthetic PDF with a variety of elements.
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import fitz

from scitrans_lm.ingest.pdf import extract_blocks as extract_pdf_blocks
from scitrans_lm.ingest.docx import extract_blocks as extract_docx_blocks
from scitrans_lm.classify import classify_segments


def make_sample_pdf(path: Path) -> None:
    """Generate a synthetic PDF with headings, paragraphs, bullets, etc."""
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4
    # Title
    page.insert_text((72, 72), "Sample Document", fontsize=20, fontname="Times-Bold")
    # Header
    page.insert_text((72, 50), "Demo Header", fontsize=8, fontname="Times-Italic")
    # Heading
    page.insert_text((72, 120), "Introduction", fontsize=16, fontname="Times-Bold")
    # Paragraph
    page.insert_textbox(
        fitz.Rect(72, 140, 523, 240),
        "This is the first paragraph of the introduction section. It provides some explanatory text.",
        fontsize=11,
        fontname="Times-Roman",
    )
    # List items
    page.insert_text((72, 260), "\u2022 First bullet point explaining an item", fontsize=11)
    page.insert_text((72, 276), "- Second bullet point with a dash", fontsize=11)
    # Figure caption
    page.insert_text((72, 310), "Figure 1: Example figure caption demonstrating the caption detection.", fontsize=9, fontname="Times-Italic")
    # Reference
    page.insert_text((72, 330), "Doe, J. 2023. Example Title. Journal Name.", fontsize=9)
    # Footer
    page.insert_text((280, 820), "Page 1", fontsize=8)
    doc.save(str(path))
    doc.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=str, help="Path to a PDF or DOCX file to process")
    args = ap.parse_args()
    if args.input:
        p = Path(args.input)
        if p.suffix.lower() == ".pdf":
            blocks = extract_pdf_blocks(p)
        elif p.suffix.lower() == ".docx":
            blocks = extract_docx_blocks(p)
        else:
            raise SystemExit("Unsupported file type; use PDF or DOCX")
    else:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            make_sample_pdf(Path(tmp.name))
            blocks = extract_pdf_blocks(Path(tmp.name))
    labeled = classify_segments(blocks)
    print("\nExtracted and classified segments:\n")
    for blk in labeled:
        print(f"Page {blk['page']+1:>2} | {blk['label']:<13} | {blk['text'][:100]}")


if __name__ == "__main__":
    main()