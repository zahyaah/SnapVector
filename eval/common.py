"""Shared paths, constants and annotation helpers for the SnapVector evaluation."""

from __future__ import annotations

import json
import platform
import subprocess
from pathlib import Path

import numpy as np
from pycocotools import mask as coco_mask

EVAL = Path(__file__).resolve().parent
REPO = EVAL.parent
DATA = EVAL / "data"
CACHE = EVAL / "cache"
RESULTS = EVAL / "results"
IMAGES = CACHE / "images"
MODELS = CACHE / "models"

SEED = 42
EVAL_COUNT = 150
TRAIN_COUNT = 600
MIN_AREA_FRACTION = 0.01
MAX_AREA_FRACTION = 0.60
ENCODER_INPUT_SIZE = 1024

# Relative object size. COCO's pixel bins would leave "small" almost empty here, because
# every sampled object already covers at least 1% of its image.
SIZE_BINS = (("small", 0.01, 0.05), ("medium", 0.05, 0.20), ("large", 0.20, 0.6000001))


def size_bin(area_fraction: float) -> str:
    for name, low, high in SIZE_BINS:
        if low <= area_fraction < high:
            return name
    raise ValueError(f"area fraction outside the sampled range: {area_fraction}")


def read_json(path: Path):
    return json.loads(path.read_text())


def write_json(path: Path, value, indent: int | None = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=indent) + "\n")


def load_records(split: str) -> list[dict]:
    """The sampled instances of a split, with their segmentations."""
    if split == "smoke":
        return read_json(DATA / "smoke_annotations.json")
    return read_json(CACHE / f"records_{split}.json")


def ground_truth(record: dict) -> np.ndarray:
    segmentation = record["segmentation"]
    rles = coco_mask.frPyObjects(segmentation, record["height"], record["width"])
    if isinstance(rles, list):
        rles = coco_mask.merge(rles)
    return coco_mask.decode(rles).astype(bool)


def encode_mask(mask: np.ndarray) -> str:
    rle = coco_mask.encode(np.asfortranarray(mask.astype(np.uint8)))
    return rle["counts"].decode("ascii")


def decode_mask(counts: str, height: int, width: int) -> np.ndarray:
    rle = {"counts": counts.encode("ascii"), "size": [height, width]}
    return coco_mask.decode(rle).astype(bool)


def hardware() -> dict:
    cpu = platform.processor() or platform.machine()
    memory_gb = None
    if platform.system() == "Darwin":
        cpu = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        memory_gb = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True)) // 2**30
    return {"cpu": cpu, "memory_gb": memory_gb, "os": platform.platform()}
