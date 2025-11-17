## SciTrans‑LM

SciTrans‑LM is a comprehensive document‑level translation pipeline for scientific and technical documents.  The goal of this project is to translate complex PDFs and DOCX files while **preserving their original layout, formulas, tables, figures, fonts, colours and structure**.  The pipeline was designed as a clean‑room re‑implementation inspired by [PDFMathTranslate](https://github.com/PDFMathTranslate/PDFMathTranslate), incorporating many of the same ideas but extending them with a modular architecture, refined heuristics and additional back‑ends (HTML and OCR) for greater flexibility.

### Motivation

Translating scholarly documents is challenging because they contain more than plain text: equations, tables, references and multi‑column layouts must be handled carefully.  Many translation tools strip away formatting or mis‑process mathematical expressions.  SciTrans‑LM addresses these challenges by:

* **Extracting structured text with font and layout metadata** using PyMuPDF and optional layout detectors such as DocYOLO.  Text is grouped into paragraphs, headings, list items, figure/table captions or formulas, with bounding boxes and style information preserved.  This high‑quality ingestion is critical for reconstructing a translated document that looks like the original.
* **Classifying each text segment** into semantic categories (title, heading, paragraph, list item, table cell, formula, header/footer, etc.).  Our rule‑based classifier combines font sizes, bold/italic flags, positions and content patterns to assign labels.  Additional layout detectors can inform this step to identify tables and figures.
* **Masking and preserving non‑translatable content** such as formulas, numeric tables, and headers/footers.  These segments are replaced with placeholders before translation and restored afterwards, ensuring that your translator never mangles mathematical expressions or table layouts.
* **Supporting multiple translation providers** (OpenAI, DeepL, Google, etc.).  The `translate` package defines a simple interface so you can plug in your preferred engine.  You can also enforce custom glossaries to maintain terminology consistency.
* **Evaluating translation quality** with metrics such as BLEU and COMET.  The `refine` package offers post‑processing steps to select the best translation output or adjust phrasing based on quality scores.
* **Rendering the translated document** back to PDF using PyMuPDF, honouring the original font, size, colour and layout of each segment.  The optional BabelDOC font assets can be used to ensure that translated text with new glyphs (e.g. CJK characters) displays correctly.

### Project structure

```
SciTrans‑LM/
├── pyproject.toml        # Python packaging metadata
├── README.md             # This file
├── data/
│   └── glossary/         # Example glossary files for terminology enforcement
├── src/scitrans_lm/
│   ├── ingest/           # Ingestion back‑ends (PDF, DOCX, HTML, OCR)
│   ├── classify/         # Text segment classification and optional layout detectors
│   ├── pipeline/         # Masking and high‑level pipeline orchestration
│   ├── translate/        # Translation provider interfaces and glossary enforcement
│   ├── refine/           # Post‑translation refinement and quality evaluation
│   ├── render/           # PDF rendering of translated documents
│   ├── glossary/         # Glossary enforcement helpers
│   ├── cli.py            # Command line interface for running the whole pipeline
│   └── __init__.py
└── examples/             # Example scripts demonstrating ingestion/classification
```

### Using the pipeline

You can install SciTrans‑LM in editable mode and run the full translation pipeline on a PDF or DOCX file:

```sh
python3 -m pip install --upgrade pip
python3 -m pip install -e .  # install SciTrans‑LM and dependencies

# translate a PDF from English to French using the OpenAI translator
python3 -m scitrans_lm.cli --input path/to/file.pdf --source en --target fr \
    --translator openai --openai-api-key $OPENAI_API_KEY --output translated.pdf

# or simply ingest and classify to examine the document structure
python3 -m scitrans_lm.cli --input path/to/file.pdf --no-translate --dump-json blocks.jsonl
```

For more usage details, see the docstrings in each module and the examples in the `examples/` directory.

### APIs and external components

SciTrans‑LM integrates with several third‑party libraries and external tools:

| Component | Purpose | Motivation |
| --- | --- | --- |
| **PyMuPDF (`fitz`)** | Parse PDF files, extract text spans with font/size/colour, and render new PDFs. | Fast and robust PDF I/O. It gives us structured blocks, lines and spans with style info and coordinates, which are critical for layout‑preserving translation. |
| **pdfminer.six** | Optional fallback PDF parser when PyMuPDF fails. | Provides a different extraction algorithm that sometimes recovers text missed by PyMuPDF. |
| **DocYOLO / DocLayout‑YOLO** | Detect tables, figures and other layout elements via a pre‑trained object detection model. | Automatic layout detection helps classify blocks as table cells or figure captions beyond simple heuristics, improving translation accuracy. You will need to download the YOLO weights separately. |
| **docx2pdf** | Convert DOCX files to PDF for unified processing. | Many DOCX conversion tools lose layout details; `docx2pdf` leverages Word/LibreOffice to produce faithful PDFs that can be ingested by our PDF pipeline. |
| **beautifulsoup4, lxml** | Parse HTML files into text blocks. | Allows you to run the pipeline on HTML or web pages. |
| **pytesseract, Pillow** | OCR back‑end for scanned PDFs or images. | When a PDF contains only images (no embedded text), OCR extracts the text so it can be translated. |
| **OpenAI, DeepL, Google translators** | Translate natural language segments. | SciTrans‑LM abstracts translation providers behind a common interface; you can switch providers or add your own. |
| **BabelDOC fonts and assets** | Optional fonts used to render translated text containing characters not present in the original font. | Without these fonts, some characters may render as boxes (“tofu”). |
| **unbabel‑comet, sacrebleu** | Evaluate translation quality and select the best candidate. | Helps refine translation outputs when using multiple engines or performing round‑trip checks. |

### License

This project is released under the MIT license.  See the `LICENSE` file for details.