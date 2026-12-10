"""Features of one SAM prediction. src/lib/quality/features.ts computes the same ones;
src/lib/quality/features.test.ts checks the two against shared fixtures."""

from __future__ import annotations

import numpy as np
from scipy import ndimage

FEATURE_NAMES = (
    "predicted_iou",
    "stability_score",
    "area_ratio",
    "perimeter_area_ratio",
    "component_count",
    "loop_tightness",
    "embedding_mean",
    "embedding_std",
    "embedding_mean_abs",
)

STABILITY_OFFSET = 1.0


def stability_score(logits: np.ndarray) -> float:
    """SAM's stability score: IoU of the masks cut at +offset and -offset."""
    loose = int((logits > -STABILITY_OFFSET).sum())
    return float((logits > STABILITY_OFFSET).sum()) / loose if loose else 0.0


def perimeter(mask: np.ndarray) -> int:
    """Pixel edges between foreground and background, the image border included."""
    padded = np.pad(mask.astype(np.int8), 1)
    return int(np.abs(np.diff(padded, axis=0)).sum() + np.abs(np.diff(padded, axis=1)).sum())


def component_count(mask: np.ndarray) -> int:
    return int(ndimage.label(mask)[1])  # 4-connectivity, as in src/lib/mask


def polygon_area(polygon) -> float:
    points = np.asarray(polygon, dtype=float)
    x, y = points[:, 0], points[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2)


def mask_features(logits: np.ndarray, predicted_iou: float, loop, embedding: np.ndarray) -> dict:
    mask = logits > 0
    area = int(mask.sum())
    loop_area = polygon_area(loop)
    values = np.asarray(embedding, dtype=np.float64).ravel()
    return {
        "predicted_iou": float(predicted_iou),
        "stability_score": stability_score(logits),
        "area_ratio": area / mask.size,
        # Divided by the square root of the area, so the value does not change with
        # image resolution: COCO images are at most 640 px, uploads up to 2048 px.
        "perimeter_area_ratio": perimeter(mask) / np.sqrt(area).item() if area else 0.0,
        "component_count": component_count(mask),
        "loop_tightness": area / loop_area if loop_area > 0 else 0.0,
        "embedding_mean": float(values.mean()),
        "embedding_std": float(values.std()),
        "embedding_mean_abs": float(np.abs(values).mean()),
    }
