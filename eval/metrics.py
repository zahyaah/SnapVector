"""Segmentation metrics and bootstrap confidence intervals."""

from __future__ import annotations

import cv2
import numpy as np

from common import SEED

BOOTSTRAP_RESAMPLES = 1000
BOUNDARY_TOLERANCE_FRACTION = 0.008  # of the image diagonal, as in the DAVIS benchmark


def mask_iou(a: np.ndarray, b: np.ndarray) -> float:
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 1.0


def boundary(mask: np.ndarray) -> np.ndarray:
    pixels = mask.astype(np.uint8)
    cross = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
    eroded = cv2.erode(pixels, cross, borderType=cv2.BORDER_CONSTANT, borderValue=0)
    return (pixels - eroded).astype(bool)


def boundary_f(prediction: np.ndarray, truth: np.ndarray) -> float:
    """F-score of boundary pixels, matched within a small distance."""
    height, width = truth.shape
    tolerance = max(1, int(round(BOUNDARY_TOLERANCE_FRACTION * np.hypot(height, width))))
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * tolerance + 1, 2 * tolerance + 1))
    pred_edge, true_edge = boundary(prediction), boundary(truth)
    if not pred_edge.any() or not true_edge.any():
        return float(pred_edge.any() == true_edge.any())
    near_true = cv2.dilate(true_edge.astype(np.uint8), disc).astype(bool)
    near_pred = cv2.dilate(pred_edge.astype(np.uint8), disc).astype(bool)
    precision = (pred_edge & near_true).sum() / pred_edge.sum()
    recall = (true_edge & near_pred).sum() / true_edge.sum()
    return float(2 * precision * recall / (precision + recall)) if precision + recall else 0.0


def bootstrap_ci(values: np.ndarray, statistic=np.mean) -> list[float]:
    """Percentile 95% interval, resampling instances (one per image) with replacement."""
    rng = np.random.default_rng(SEED)
    indices = rng.integers(0, len(values), size=(BOOTSTRAP_RESAMPLES, len(values)))
    samples = statistic(values[indices], axis=1)
    return [float(np.percentile(samples, 2.5)), float(np.percentile(samples, 97.5))]


def summarize(ious, boundary_scores) -> dict:
    ious = np.asarray(ious, float)
    scores = np.asarray(boundary_scores, float)
    metrics = {
        "mean_iou": (ious, np.mean),
        "median_iou": (ious, np.median),
        "iou_ge_0_5": ((ious >= 0.5).astype(float), np.mean),
        "iou_ge_0_75": ((ious >= 0.75).astype(float), np.mean),
        "boundary_f": (scores, np.mean),
    }
    summary: dict = {"n": int(len(ious))}
    for name, (values, statistic) in metrics.items():
        summary[name] = {"value": float(statistic(values)), "ci95": bootstrap_ci(values, statistic)}
    return summary
