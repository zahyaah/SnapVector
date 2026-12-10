"""Samples the eval and train instances from COCO val2017 and commits their ids.

One instance per image, iscrowd=0, area between 1% and 60% of the image. The two splits
share no image.
"""

from __future__ import annotations

import random

from common import (
    CACHE,
    DATA,
    EVAL_COUNT,
    MAX_AREA_FRACTION,
    MIN_AREA_FRACTION,
    SEED,
    TRAIN_COUNT,
    read_json,
    write_json,
)

SMOKE_COUNT = 5


def main() -> None:
    coco = read_json(CACHE / "instances_val2017.json")
    images = {image["id"]: image for image in coco["images"]}

    eligible: dict[int, list[dict]] = {}
    for ann in sorted(coco["annotations"], key=lambda a: a["id"]):
        image = images[ann["image_id"]]
        fraction = ann["area"] / (image["width"] * image["height"])
        if ann["iscrowd"] == 0 and MIN_AREA_FRACTION <= fraction <= MAX_AREA_FRACTION:
            eligible.setdefault(ann["image_id"], []).append(ann)

    rng = random.Random(SEED)
    image_ids = sorted(eligible)
    rng.shuffle(image_ids)

    records = []
    for image_id in image_ids[: EVAL_COUNT + TRAIN_COUNT]:
        ann = rng.choice(eligible[image_id])
        image = images[image_id]
        records.append(
            {
                "image_id": image_id,
                "ann_id": ann["id"],
                "file_name": image["file_name"],
                "width": image["width"],
                "height": image["height"],
                "area_fraction": ann["area"] / (image["width"] * image["height"]),
                "category": next(c["name"] for c in coco["categories"] if c["id"] == ann["category_id"]),
                "license": image["license"],
                "flickr_url": image.get("flickr_url", ""),
                "segmentation": ann["segmentation"],
            }
        )

    splits = {"eval": records[:EVAL_COUNT], "train": records[EVAL_COUNT:]}
    for split, rows in splits.items():
        write_json(CACHE / f"records_{split}.json", rows, indent=None)
        write_json(
            DATA / f"ids_{split}.json",
            {
                "source": "COCO val2017",
                "seed": SEED,
                "instances": [{"image_id": r["image_id"], "ann_id": r["ann_id"]} for r in rows],
            },
            indent=None,
        )
    # A tiny committed excerpt so CI does not need the 241 MB annotation archive.
    write_json(DATA / "smoke_annotations.json", splits["eval"][:SMOKE_COUNT], indent=None)

    overlap = {r["image_id"] for r in splits["eval"]} & {r["image_id"] for r in splits["train"]}
    assert not overlap, f"train and eval share images: {overlap}"
    print({split: len(rows) for split, rows in splits.items()}, "eligible images:", len(image_ids))


if __name__ == "__main__":
    main()
