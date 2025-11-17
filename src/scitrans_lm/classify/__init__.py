"""Classification subpackage.

This package exposes utilities to classify text blocks extracted during
ingestion into semantic categories.  Use
``from scitrans_lm.classify import structure`` to access the
rule‑based classifier.  The optional :mod:`layout_yolo` module can be used
to load a pre‑trained YOLO model for layout detection; see its
documentation for details.
"""

from .structure import classify_segments  # noqa: F401
from .layout_yolo import DocLayoutYOLO, predict_layout  # noqa: F401

__all__ = ["classify_segments", "DocLayoutYOLO", "predict_layout"]