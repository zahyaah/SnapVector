"""Renders the 10 worst browser-model loop predictions as overlay images.

Only images whose Flickr licence permits derivatives are rendered, since these files are
committed. Each is attributed in eval/results/failures/index.json.
Green: ground truth outline. Magenta: predicted mask. White: the simulated loop.
"""

from __future__ import annotations

import cv2
import numpy as np

from common import CACHE, DATA, IMAGES, RESULTS, decode_mask, ground_truth, load_records, read_json, write_json
from metrics import boundary

COUNT = 10
# COCO licence ids that allow derivative works: BY-NC-SA, BY-NC, BY, BY-SA,
# no known restrictions, US government work. Ids 3 and 6 are NoDerivs.
DERIVATIVE_LICENSES = {1, 2, 4, 5, 7, 8}
LICENSE_NAMES = {1: "CC BY-NC-SA 2.0", 2: "CC BY-NC 2.0", 4: "CC BY 2.0", 5: "CC BY-SA 2.0", 7: "No known copyright restrictions", 8: "United States Government Work"}


def main() -> None:
    records = {r["ann_id"]: r for r in load_records("eval")}
    prompts = {p["ann_id"]: p for p in read_json(DATA / "prompts_eval.json")}
    rows = [r for r in read_json(CACHE / "pred_onnx_eval.json")["rows"] if r["prompt"] == "loop"]
    rows.sort(key=lambda r: r["iou"])
    chosen = [r for r in rows if records[r["ann_id"]]["license"] in DERIVATIVE_LICENSES][:COUNT]

    output = RESULTS / "failures"
    output.mkdir(parents=True, exist_ok=True)
    index = []
    for rank, row in enumerate(chosen, 1):
        record = records[row["ann_id"]]
        image = cv2.imread(str(IMAGES / record["file_name"]), cv2.IMREAD_COLOR)
        mask = decode_mask(row["rle"], record["height"], record["width"])
        image[mask] = (0.5 * image[mask] + 0.5 * np.array([255, 40, 200])).astype(np.uint8)
        edge = cv2.dilate(boundary(ground_truth(record)).astype(np.uint8), np.ones((3, 3), np.uint8))
        image[edge.astype(bool)] = (60, 230, 60)
        loop = np.round(prompts[row["ann_id"]]["loops"][0]["polygon"]).astype(np.int32)
        cv2.polylines(image, [loop], True, (255, 255, 255), 2, cv2.LINE_AA)
        name = f"{rank:02d}_{row['ann_id']}.jpg"
        cv2.imwrite(str(output / name), image, [cv2.IMWRITE_JPEG_QUALITY, 80])
        index.append(
            {
                "rank": rank,
                "file": name,
                "ann_id": row["ann_id"],
                "image_id": row["image_id"],
                "category": record["category"],
                "area_fraction": record["area_fraction"],
                "iou": row["iou"],
                "predicted_iou": row["predicted_iou"],
                "license": LICENSE_NAMES[record["license"]],
                "source": record["flickr_url"],
            }
        )
    write_json(output / "index.json", index)
    for entry in index:
        print(entry["rank"], entry["category"], f"iou={entry['iou']:.3f}", f"pred={entry['predicted_iou']:.3f}", f"area={entry['area_fraction']:.3f}")


if __name__ == "__main__":
    main()
