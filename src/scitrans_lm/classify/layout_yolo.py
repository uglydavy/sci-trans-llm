"""DocLayout‑YOLO integration.

This module provides a wrapper around a YOLO‑based document layout
detection model.  The model identifies high‑level page elements such as
tables, figures and titles.  You can download pre‑trained weights from
the DocLayout‑YOLO project (https://github.com/PDFMathTranslate/PDFMathTranslate)
or train your own model.  At runtime you should load the model and pass
it into :func:`scitrans_lm.ingest.pdf.extract_blocks` via the
``layout_model`` parameter.

The wrapper exposes a single function :func:`predict_layout` that accepts
a PIL image and returns a list of detections.  Each detection is a
dictionary with keys ``bbox`` (page coordinate bounding box), ``label``
(string) and ``score`` (confidence).  We only handle the ``table`` class
here, but you can extend it to handle ``figure`` or ``title`` as well.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

try:
    import torch  # type: ignore
except ImportError:
    torch = None  # type: ignore

try:
    from PIL import Image  # type: ignore
except ImportError:
    Image = None  # type: ignore


class DocLayoutYOLO:
    """Wrap a YOLO model for document layout detection.

    Parameters
    ----------
    weights:
        Path to the YOLO weights file (.pt).  You can obtain pre‑trained
        weights from the DocLayout‑YOLO project.  If ``None``, the model
        will not be loaded and predictions will return an empty list.
    device:
        Torch device to run the model on (e.g. ``"cpu"`` or ``"cuda:0"``).

    Notes
    -----
    This class is a thin wrapper around a YOLO model loaded via
    ``torch.hub.load()``.  It expects the model to return detections in
    the format ``(x0, y0, x1, y1, confidence, class_id)``.  Only the
    ``table`` class is recognised by default (class ID 0).  You can modify
    ``CLASS_NAMES`` to support additional classes.
    """
    CLASS_NAMES = {0: "table"}

    def __init__(self, weights: Optional[Path] = None, device: str = "cpu") -> None:
        self.device = device
        self.model: Any = None
        if weights is not None:
            if torch is None:
                raise ImportError("torch is required to load the YOLO model")
            # Load YOLO model using torch hub
            self.model = torch.hub.load(
                "ultralytics/yolov5",  # type: ignore
                "custom",
                path=str(weights),
                device=device,
                trust_repo=True,
            )

    def __call__(self, image: Any) -> List[Dict[str, Any]]:
        """Detect page layout elements in the given image.

        Parameters
        ----------
        image:
            A PIL Image or numpy array representing the page.

        Returns
        -------
        list of dict
            List of detections with keys ``bbox`` (x0,y0,x1,y1), ``label``
            (e.g. "table") and ``score``.
        """
        if self.model is None:
            return []
        if Image is not None and isinstance(image, Image.Image):
            img = image
        else:
            # if given a numpy array or something else, convert via PIL
            img = Image.fromarray(image)
        results = self.model(img, size=640)
        detections: List[Dict[str, Any]] = []
        for *bbox, conf, cls_id in results.xyxy[0].tolist():  # type: ignore
            cls_id = int(cls_id)
            label = self.CLASS_NAMES.get(cls_id)
            if label is None:
                continue
            x0, y0, x1, y1 = bbox
            detections.append({
                "bbox": (float(x0), float(y0), float(x1), float(y1)),
                "label": label,
                "score": float(conf),
            })
        return detections


def predict_layout(page_image: Any, model: DocLayoutYOLO) -> List[Dict[str, Any]]:
    """Predict layout elements on a page image using a DocLayoutYOLO model.

    This helper simply calls the model.  It exists to mirror the API
    expected by :func:`scitrans_lm.ingest.pdf.extract_blocks` when passing
    ``layout_model``.  You could implement your own predictor with the same
    signature if you prefer a different model.
    """
    return model(page_image) if model is not None else []