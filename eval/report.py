"""Scores every model's predictions on the eval split.

Writes eval/results/segmentation.json, segmentation.md and iou_distribution.png.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from common import (  # noqa: E402
    CACHE,
    RESULTS,
    SEED,
    SIZE_BINS,
    decode_mask,
    ground_truth,
    load_records,
    read_json,
    size_bin,
    write_json,
)
from metrics import BOOTSTRAP_RESAMPLES, BOUNDARY_TOLERANCE_FRACTION, boundary_f, mask_iou, summarize  # noqa: E402

MODEL_LABELS = {
    "onnx": "MobileSAM ONNX (browser models)",
    "mobile": "MobileSAM PyTorch (same weights)",
    "vitb": "SAM ViT-B PyTorch (server reference)",
}
PROMPTS = ("loop", "point")


def timing(values) -> dict:
    return {"median": float(np.median(values)), "p95": float(np.percentile(values, 95)), "n": len(values)}


def cell(entry: dict) -> str:
    return f"{entry['value']:.3f} [{entry['ci95'][0]:.3f}, {entry['ci95'][1]:.3f}]"


def main() -> None:
    records = {r["ann_id"]: r for r in load_records("eval")}
    truths = {ann_id: ground_truth(r) for ann_id, r in records.items()}
    output: dict = {
        "dataset": {"name": "COCO val2017", "instances": len(records), "seed": SEED},
        "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
        "boundary_tolerance_fraction_of_diagonal": BOUNDARY_TOLERANCE_FRACTION,
        "size_bins_area_fraction": {name: [low, round(high, 2)] for name, low, high in SIZE_BINS},
        "models": {},
    }
    scores: dict = {}

    for model, label in MODEL_LABELS.items():
        predictions = read_json(CACHE / f"pred_{model}_eval.json")
        per_instance = []
        for row in predictions["rows"]:
            record = records[row["ann_id"]]
            mask = decode_mask(row["rle"], record["height"], record["width"])
            per_instance.append(
                {
                    "ann_id": row["ann_id"],
                    "image_id": row["image_id"],
                    "prompt": row["prompt"],
                    "size": size_bin(record["area_fraction"]),
                    "iou": mask_iou(mask, truths[row["ann_id"]]),
                    "boundary_f": boundary_f(mask, truths[row["ann_id"]]),
                    "predicted_iou": row["predicted_iou"],
                }
            )
        scores[model] = per_instance

        def subset(prompt, size=None):
            rows = [r for r in per_instance if r["prompt"] == prompt and size in (None, r["size"])]
            return summarize([r["iou"] for r in rows], [r["boundary_f"] for r in rows])

        output["models"][model] = {
            "label": label,
            "runtime": predictions["runtime"],
            "hardware": predictions["hardware"],
            "encoder_ms": timing(predictions["encode_ms"]),
            "decoder_ms": timing(predictions["decode_ms"]),
            "by_prompt": {
                prompt: {
                    "all": subset(prompt),
                    "by_size": {name: subset(prompt, name) for name, _, _ in SIZE_BINS},
                }
                for prompt in PROMPTS
            },
            "instances": per_instance,
        }

    # Paired difference on the same instances: what the ONNX export costs, if anything.
    paired = {}
    for prompt in PROMPTS:
        a = {r["ann_id"]: r["iou"] for r in scores["onnx"] if r["prompt"] == prompt}
        b = {r["ann_id"]: r["iou"] for r in scores["mobile"] if r["prompt"] == prompt}
        diff = np.array([a[k] - b[k] for k in sorted(a)])
        rng = np.random.default_rng(SEED)
        means = diff[rng.integers(0, len(diff), (BOOTSTRAP_RESAMPLES, len(diff)))].mean(axis=1)
        paired[prompt] = {
            "mean_difference": float(diff.mean()),
            "ci95": [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))],
            "max_abs_difference": float(np.abs(diff).max()),
        }
    output["onnx_minus_pytorch_iou"] = paired
    write_json(RESULTS / "segmentation.json", output)
    write_markdown(output)
    plot(scores)


def write_markdown(output: dict) -> None:
    header = "| Model | Prompt | Mean IoU | Median IoU | IoU>=0.5 | IoU>=0.75 | Boundary F |"
    lines = ["# Segmentation benchmark", "", f"{output['dataset']['instances']} instances. Brackets are 95% bootstrap intervals.", "", header, "|" + "---|" * 7]
    keys = ("mean_iou", "median_iou", "iou_ge_0_5", "iou_ge_0_75", "boundary_f")
    for model in output["models"].values():
        for prompt in PROMPTS:
            summary = model["by_prompt"][prompt]["all"]
            lines.append(f"| {model['label']} | {prompt} | " + " | ".join(cell(summary[k]) for k in keys) + " |")
    lines += ["", "## By object size (mean IoU)", "", "| Model | Prompt | " + " | ".join(n for n, _, _ in SIZE_BINS) + " |", "|" + "---|" * (2 + len(SIZE_BINS))]
    for model in output["models"].values():
        for prompt in PROMPTS:
            sizes = model["by_prompt"][prompt]["by_size"]
            lines.append(f"| {model['label']} | {prompt} | " + " | ".join(f"{cell(sizes[n]['mean_iou'])} (n={sizes[n]['n']})" for n, _, _ in SIZE_BINS) + " |")
    lines += ["", "## ONNX minus PyTorch, paired by instance", "", "| Prompt | Mean IoU difference | Largest absolute difference |", "|---|---|---|"]
    for prompt, diff in output["onnx_minus_pytorch_iou"].items():
        lines.append(f"| {prompt} | {diff['mean_difference']:+.4f} [{diff['ci95'][0]:+.4f}, {diff['ci95'][1]:+.4f}] | {diff['max_abs_difference']:.4f} |")
    lines += ["", "![IoU distributions](iou_distribution.png)", ""]
    (RESULTS / "segmentation.md").write_text("\n".join(lines))


def plot(scores: dict) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    grid = np.linspace(0, 1, 201)
    for axis, prompt in zip(axes, PROMPTS):
        for model, rows in scores.items():
            ious = np.array([r["iou"] for r in rows if r["prompt"] == prompt])
            axis.plot(grid, [(ious >= t).mean() for t in grid], label=MODEL_LABELS[model])
        axis.set_title(f"{prompt} prompt")
        axis.set_xlabel("IoU threshold")
        axis.grid(alpha=0.3)
    axes[0].set_ylabel("fraction of instances with IoU >= threshold")
    axes[0].legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(RESULTS / "iou_distribution.png", dpi=130)


if __name__ == "__main__":
    main()
