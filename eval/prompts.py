"""Simulates user input from each ground truth mask.

(a) A rough freehand loop: dilate the mask by a random 5-15% of the object size (square
    root of its area), take the outer contour, jitter it along its normals with smoothed
    noise, and close it.
(b) A single positive point at the maximum of the mask's distance transform.

Writes loops and points to eval/data/loops_<split>.json. eval/to_sam_prompts.mjs then
turns each loop into SAM prompts using the web app's own loopToSamPrompt.
"""

from __future__ import annotations

import sys

import cv2
import numpy as np

from common import DATA, SEED, ground_truth, load_records, write_json

DILATE_RANGE = (0.05, 0.15)
LOOP_POINTS = 64
JITTER_FRACTION = 0.03  # standard deviation of the jitter, as a fraction of object size
SMOOTHING_SIGMA = 2.0  # in loop points
# Extra loop variants per training image, so the quality model sees more than one drawing
# of the same object. Cross-validation is grouped by image.
VARIANTS = {"eval": 1, "smoke": 1, "train": 3}


def distance_point(mask: np.ndarray) -> tuple[float, float]:
    padded = np.pad(mask.astype(np.uint8), 1)
    distance = cv2.distanceTransform(padded, cv2.DIST_L2, 5)
    y, x = np.unravel_index(int(np.argmax(distance)), distance.shape)
    return float(x - 1 + 0.5), float(y - 1 + 0.5)


def resample_closed(points: np.ndarray, count: int) -> np.ndarray:
    closed = np.vstack([points, points[:1]])
    lengths = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    cumulative = np.concatenate([[0], np.cumsum(lengths)])
    positions = np.linspace(0, cumulative[-1], count, endpoint=False)
    return np.stack([np.interp(positions, cumulative, closed[:, i]) for i in range(2)], axis=1)


def smooth_circular(values: np.ndarray, sigma: float) -> np.ndarray:
    radius = int(3 * sigma)
    kernel = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    kernel /= np.linalg.norm(kernel)  # keeps the standard deviation of white noise at 1
    wrapped = np.concatenate([values[-radius:], values, values[:radius]])
    return np.convolve(wrapped, kernel, mode="valid")


def rough_loop(mask: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    size = float(np.sqrt(mask.sum()))
    radius = max(1, int(round(rng.uniform(*DILATE_RANGE) * size)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    padded = np.pad(mask.astype(np.uint8), radius + 1)
    dilated = cv2.dilate(padded, kernel)
    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    # One loop around everything the instance owns, as a user would draw it.
    if len(contours) > 1:
        outline = cv2.convexHull(np.vstack(contours))
    else:
        outline = contours[0]
    points = resample_closed(outline[:, 0, :].astype(float) - (radius + 1), LOOP_POINTS)

    tangents = np.roll(points, -1, axis=0) - np.roll(points, 1, axis=0)
    normals = np.stack([tangents[:, 1], -tangents[:, 0]], axis=1)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
    offsets = smooth_circular(rng.standard_normal(LOOP_POINTS), SMOOTHING_SIGMA)
    points = points + normals * offsets[:, None] * JITTER_FRACTION * size

    height, width = mask.shape
    points[:, 0] = np.clip(points[:, 0], 0, width - 1)
    points[:, 1] = np.clip(points[:, 1], 0, height - 1)
    return points


def main(split: str) -> None:
    rows = []
    for record in load_records(split):
        mask = ground_truth(record)
        loops = []
        for variant in range(VARIANTS[split]):
            rng = np.random.default_rng([SEED, record["ann_id"], variant])
            loops.append(np.round(rough_loop(mask, rng), 2).tolist())
        rows.append(
            {
                "ann_id": record["ann_id"],
                "width": record["width"],
                "height": record["height"],
                "loops": loops,
                "point": distance_point(mask),
            }
        )
    write_json(DATA / f"loops_{split}.json", rows, indent=None)
    print(f"{split}: {len(rows)} instances, {VARIANTS[split]} loop(s) each")


if __name__ == "__main__":
    for name in sys.argv[1:] or ["eval", "train"]:
        main(name)
