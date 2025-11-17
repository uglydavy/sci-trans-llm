"""Command line interface for SciTrans‑LM.

This CLI allows you to run the full translation pipeline or inspect
intermediate outputs.  It supports ingesting PDFs, DOCX, HTML and
images, classifying segments, masking formulas and tables, translating
with a chosen provider, applying a glossary, refining outputs and
rendering the final PDF.

Run ``python -m scitrans_lm.cli --help`` for usage details.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Optional

from .classify import classify_segments, DocLayoutYOLO
from .glossary.enforce import load_glossary, enforce_glossary
from .ingest import extract_pdf_blocks, extract_docx_blocks, extract_html_blocks, extract_ocr_blocks
from .pipeline.masking import mask_for_translation, unmask_text
from .render.overlay import render_to_pdf
from .translate import get_translator


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="SciTrans‑LM: layout‑preserving document translation.")
    parser.add_argument("--input", type=str, required=True, help="Path to the input document (PDF, DOCX, HTML, image)")
    parser.add_argument("--output", type=str, help="Path to the output PDF (if translating)")
    parser.add_argument("--source", type=str, default="en", help="Source language code (e.g. en)")
    parser.add_argument("--target", type=str, default="fr", help="Target language code (e.g. fr)")
    parser.add_argument("--translator", type=str, default="identity", help="Name of translation provider (identity, dummy, openai)")
    parser.add_argument("--pages", type=str, help="Page selection (e.g. 1,3-5)")
    parser.add_argument("--layout-weights", type=str, help="Path to DocLayout‑YOLO weights (.pt) for table detection")
    parser.add_argument("--no-translate", action="store_true", help="Only ingest and classify, do not translate")
    parser.add_argument("--dump-json", type=str, help="Path to dump raw blocks as JSON Lines")
    parser.add_argument("--glossary", type=str, help="Path to a YAML glossary file to enforce translations")
    parser.add_argument("--fallback-fonts", type=str, nargs="*", default=[], help="List of font files or names for rendering fallback")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.exists():
        parser.error(f"Input file {input_path} does not exist")
    # decide which ingest function to call based on extension
    suffix = input_path.suffix.lower()
    layout_model = None
    if args.layout_weights:
        layout_model = DocLayoutYOLO(Path(args.layout_weights))
    if suffix == ".pdf":
        blocks = extract_pdf_blocks(input_path, pages=args.pages, layout_model=layout_model)
    elif suffix == ".docx":
        blocks = extract_docx_blocks(input_path, pages=args.pages, layout_model=layout_model)
    elif suffix in (".html", ".htm"):
        blocks = extract_html_blocks(input_path)
    else:
        # assume image or scanned PDF
        blocks = extract_ocr_blocks(input_path)
    # classify segments
    labeled = classify_segments(blocks)
    # dump raw blocks if requested
    if args.dump_json:
        out_file = Path(args.dump_json)
        with out_file.open("w", encoding="utf-8") as f:
            for blk in labeled:
                f.write(json.dumps(blk, ensure_ascii=False) + "\n")
        print(f"Wrote raw blocks to {out_file}")
        if args.no_translate:
            return
    # skip translation if requested
    if args.no_translate:
        # pretty‑print blocks to stdout
        for blk in labeled:
            print(f"Page {blk['page']+1:>2} | {blk['label']:<13} | {blk['text'][:80]}")
        return
    # mask non‑translatable content
    masked, token_table = mask_for_translation(labeled)
    # prepare translatable texts (we translate Title, Heading, Paragraph, FigureCaption, TableCaption)
    trans_blocks: List[Dict[str, Any]] = []
    trans_texts: List[str] = []
    for blk in masked:
        if blk.get("label") in {"Paragraph", "Heading", "Title", "FigureCaption", "TableCaption", "ListItem"}:
            trans_blocks.append(blk)
            trans_texts.append(blk["text"])
    # translate
    translator = get_translator(args.translator)
    translated = translator.translate(trans_texts, args.source, args.target)
    # restore inline math placeholders inside translations
    translated = [unmask_text(t, token_table) for t in translated]
    # enforce glossary if provided

    if args.glossary:
        entries = load_glossary(Path(args.glossary))
        translated = [enforce_glossary(t, entries) for t in translated]
    # optionally refine translations using COMET and LLM (not implemented in CLI yet)
    # assign translations back to blocks
    j = 0
    final_texts: List[str] = []
    for blk in masked:
        if blk.get("label") in {"Paragraph", "Heading", "Title", "FigureCaption", "TableCaption", "ListItem"}:
            final_texts.append(translated[j])
            j += 1
        else:
            final_texts.append(blk["text"])
    # render to PDF
    if not args.output:
        parser.error("--output is required when translating")
    render_to_pdf(str(input_path), masked, final_texts, args.output, fallback_fonts=args.fallback_fonts)
    print(f"Wrote translated PDF to {args.output}")


if __name__ == "__main__":  # pragma: no cover
    main()