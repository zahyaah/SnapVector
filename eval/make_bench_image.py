"""Generates the synthetic image bundled with /bench. Generated, so it has no licence
encumbrance; latency does not depend on what the picture shows."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from common import REPO, SEED


def main() -> None:
    width, height = 1024, 768
    rng = np.random.default_rng(SEED)
    base = np.linspace(190, 120, height)[:, None, None] * np.ones((1, width, 3))
    noise = rng.normal(0, 9, (height, width, 3))
    image = Image.fromarray(np.clip(base + noise, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    draw.ellipse((300, 190, 730, 610), fill=(196, 92, 48))
    draw.ellipse((370, 250, 520, 380), fill=(232, 150, 96))
    draw.rectangle((80, 560, 240, 700), fill=(54, 98, 140))
    draw.polygon([(790, 120), (950, 330), (700, 300)], fill=(66, 128, 84))
    image.filter(ImageFilter.GaussianBlur(0.8)).save(REPO / "src/bench/test-image.jpg", quality=85)


if __name__ == "__main__":
    main()
