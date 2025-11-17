"""Top‑level package for SciTrans‑LM.

This package exposes the core components of the SciTrans‑LM document translation pipeline.  See the
module documentation for details about each subpackage:

* :mod:`scitrans_lm.ingest` – functions to ingest PDFs, DOCX, HTML and images into structured text blocks.
* :mod:`scitrans_lm.classify` – heuristics and models to label text blocks (title, paragraph, heading, table cell, formula, etc.).
* :mod:`scitrans_lm.pipeline` – masking, orchestration and high‑level control of the translation workflow.
* :mod:`scitrans_lm.translate` – interfaces to translation providers and glossary enforcement.
* :mod:`scitrans_lm.refine` – post‑translation refinement and quality evaluation.
* :mod:`scitrans_lm.render` – rendering translated blocks back into PDF documents.

The :mod:`scitrans_lm.cli` module provides a command line interface for running the pipeline.
"""

from importlib import metadata as _metadata

try:
    __version__ = _metadata.version(__name__)
except _metadata.PackageNotFoundError:  # pragma: no cover - during local development
    __version__ = "0.0.0"

__all__ = ["ingest", "classify", "pipeline", "translate", "refine", "render", "cli"]