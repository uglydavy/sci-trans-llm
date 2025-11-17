"""Filter translation candidates using COMET.

The COMET model (https://github.com/Unbabel/COMET) provides a neural
metric for evaluating translation quality.  This module loads a COMET
model (by default ``wmt22-comet-da``) and scores multiple candidate
translations of the same source sentence.  It returns the candidate
with the highest score.  If COMET is not installed or loading fails,
it falls back to a simple heuristic (choose the first candidate).
"""

from __future__ import annotations

from typing import Iterable, List, Sequence, Tuple

try:
    from comet import download_model, load_from_checkpoint  # type: ignore
except ImportError:
    download_model = None  # type: ignore
    load_from_checkpoint = None  # type: ignore


def filter_candidates(
    source: str,
    candidates: Sequence[str],
    references: Sequence[str] | None = None,
    model_name: str = "Unbabel/wmt22-comet-da",
) -> Tuple[str, float]:
    """Select the best translation candidate using COMET.

    Parameters
    ----------
    source:
        Source sentence.
    candidates:
        List of candidate translations to evaluate.
    references:
        Optional list of reference translations.  If provided, COMET will
        compute reference‑based scores; otherwise it falls back to
        reference‑free evaluation.
    model_name:
        Name of the COMET model to download and load.

    Returns
    -------
    tuple of (best_candidate, score)
        The candidate with the highest COMET score and its score.  If
        COMET is unavailable, returns the first candidate and score 0.0.
    """
    if download_model is None or load_from_checkpoint is None:
        # COMET is not installed
        return candidates[0], 0.0
    # download and load the model (cached locally)
    try:
        model_path = download_model(model_name)
        model = load_from_checkpoint(model_path)
        # prepare input for COMET
        data = []
        for cand in candidates:
            if references:
                data.append({"src": source, "mt": cand, "ref": references[0]})
            else:
                data.append({"src": source, "mt": cand})
        scores = model.predict(data, batch_size=8, gpus=0)
        # pick candidate with maximum score
        best_idx = 0
        best_score = float("-inf")
        for i, score in enumerate(scores):
            if score > best_score:
                best_score = score
                best_idx = i
        return candidates[best_idx], float(best_score)
    except Exception:
        # fallback: return first candidate
        return candidates[0], 0.0