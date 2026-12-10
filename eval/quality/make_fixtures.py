"""Five fixed examples, with the features and the shipped model's output as Python
computes them. src/lib/quality/features.test.ts must reproduce both."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import REPO, SEED, write_json  # noqa: E402
from features import mask_features  # noqa: E402
from model_json import predict  # noqa: E402

WIDTH, HEIGHT = 16, 12


def disc(cx: float, cy: float, radius: float) -> np.ndarray:
    y, x = np.mgrid[0:HEIGHT, 0:WIDTH]
    return radius - np.hypot(x - cx, y - cy)


def examples():
    rng = np.random.default_rng(SEED)
    two = np.maximum(disc(3, 4, 2.5), disc(11, 7, 3.5))
    cases = {
        "disc": disc(8, 6, 4),
        "two_components": two,
        "touches_border": disc(0, 0, 5),
        "noisy": disc(8, 6, 3) + rng.normal(0, 1.5, (HEIGHT, WIDTH)),
        "empty": -np.ones((HEIGHT, WIDTH)),
    }
    for index, (name, logits) in enumerate(cases.items()):
        logits = np.round(logits, 3).astype(np.float32)
        loop = [[1.0, 1.0], [13.0 - index, 1.5], [12.0, 10.0], [2.0, 9.0 + index / 2]]
        embedding = np.round(rng.normal(0.1 * index, 0.3, 32), 4).astype(np.float32)
        yield name, logits, 0.95 - 0.1 * index, loop, embedding


def main() -> None:
    model = json.loads((REPO / "src/lib/quality/model.json").read_text())
    rows = []
    for name, logits, predicted_iou, loop, embedding in examples():
        features = mask_features(logits, predicted_iou, loop, embedding)
        rows.append(
            {
                "name": name,
                "width": WIDTH,
                "height": HEIGHT,
                "logits": [float(v) for v in logits.ravel()],
                "predictedIou": predicted_iou,
                "loop": [{"x": x, "y": y} for x, y in loop],
                "embedding": [float(v) for v in embedding],
                "features": features,
                "prediction": predict(model, features),
            }
        )
    write_json(REPO / "src/lib/quality/fixtures.json", rows, indent=None)
    print(f"wrote {len(rows)} fixtures")


if __name__ == "__main__":
    main()
