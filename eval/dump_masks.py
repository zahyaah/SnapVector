"""Writes the browser models' loop-prompt masks as raw bytes for export_fidelity.mjs."""

from __future__ import annotations

from common import CACHE, IMAGES, decode_mask, load_records, read_json, write_json


def main() -> None:
    records = {r["ann_id"]: r for r in load_records("eval")}
    prompts = {p["ann_id"]: p for p in read_json(CACHE.parent / "data" / "prompts_eval.json")}
    output = CACHE / "masks"
    output.mkdir(parents=True, exist_ok=True)
    jobs = []
    for row in read_json(CACHE / "pred_onnx_eval.json")["rows"]:
        if row["prompt"] != "loop":
            continue
        record = records[row["ann_id"]]
        mask = decode_mask(row["rle"], record["height"], record["width"])
        path = output / f"{row['ann_id']}.bin"
        path.write_bytes(mask.astype("uint8").tobytes())
        jobs.append(
            {
                "ann_id": row["ann_id"],
                "image": str(IMAGES / record["file_name"]),
                "mask": str(path),
                "width": record["width"],
                "height": record["height"],
                "anchor": prompts[row["ann_id"]]["loops"][0]["points"][0],
            }
        )
    write_json(CACHE / "export_jobs.json", jobs, indent=None)


if __name__ == "__main__":
    main()
