"""Five-image sanity run of the browser models, for CI. Not a benchmark."""

from __future__ import annotations

from common import CACHE, read_json

FLOOR = 0.5  # far below what the models reach; catches a broken pipeline, not drift


def main() -> None:
    rows = read_json(CACHE / "pred_onnx_smoke.json")["rows"]
    mean = sum(r["iou"] for r in rows) / len(rows)
    print(f"smoke: {len(rows)} predictions, mean IoU {mean:.3f}")
    if mean < FLOOR:
        raise SystemExit(f"mean IoU {mean:.3f} is below the sanity floor {FLOOR}")


if __name__ == "__main__":
    main()
