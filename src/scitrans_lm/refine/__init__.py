"""Post‑translation refinement and quality evaluation.

After obtaining initial translations, you may wish to evaluate their quality
and perform additional refinement.  The modules in this package provide
utilities for computing BLEU and COMET scores and for performing
lightweight refinement of translation output.
"""

from .comet_filter import filter_candidates  # noqa: F401
from .refine_llm import refine_with_llm  # noqa: F401

__all__ = ["filter_candidates", "refine_with_llm"]