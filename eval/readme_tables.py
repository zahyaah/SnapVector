"""Writes the README's tables from the committed result files, so that every number in
them traces to eval/results/. Each table sits between `<!-- begin:name -->` and
`<!-- end:name -->`. Standard library only.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from aggregate_latency import to_markdown

REPO = Path(__file__).resolve().parents[1]
RESULTS = REPO / "eval" / "results"


def load(name: str) -> dict:
    return json.loads((RESULTS / name).read_text())


def interval(entry: dict, digits: int = 3) -> str:
    return f"{entry['value']:.{digits}f} [{entry['ci95'][0]:.{digits}f}, {entry['ci95'][1]:.{digits}f}]"


def segmentation() -> str:
    data = load("segmentation.json")
    lines = [
        "| Model | Prompt | Mean IoU [95% CI] | IoU >= 0.5 | IoU >= 0.75 | Boundary F [95% CI] |",
        "|---|---|---|---|---|---|",
    ]
    for model in data["models"].values():
        for prompt, result in model["by_prompt"].items():
            s = result["all"]
            lines.append(
                f"| {model['label']} | {prompt} | {interval(s['mean_iou'])} | {s['iou_ge_0_5']['value']:.3f} | "
                f"{s['iou_ge_0_75']['value']:.3f} | {interval(s['boundary_f'])} |"
            )
    loop = data["onnx_minus_pytorch_iou"]["loop"]
    lines += [
        "",
        f"{data['dataset']['instances']} instances of {data['dataset']['name']}, seed {data['dataset']['seed']}. "
        f"Browser ONNX minus PyTorch on loop prompts, paired: {loop['mean_difference']:+.4f} mean IoU, "
        f"largest single difference {loop['max_abs_difference']:.4f}. "
        "Source: [segmentation.json](eval/results/segmentation.json). Median IoU and the split by "
        "object size are in [segmentation.md](eval/results/segmentation.md).",
    ]
    return "\n".join(lines)


def latency() -> str:
    table = to_markdown(load("latency.json"))
    table = table.replace("](devices/", "](eval/results/devices/").replace("](segmentation.json)", "](eval/results/segmentation.json)")
    return table.rstrip() + "\n\nSource: [latency.json](eval/results/latency.json)."


def export() -> str:
    data = load("export_fidelity.json")
    rows = [
        ("Subpaths per SVG", "pathCount", "{:.1f}"),
        ("Nodes per SVG", "nodeCount", "{:.0f}"),
        ("SVG size, KB", "svgBytes", "{:.0f}"),
        ("IoU, vector outline vs model mask", "iouVsModelMask", "{:.3f}"),
        ("IoU, vector outline vs cleaned mask", "iouVsCleanedMask", "{:.3f}"),
        ("IoU, SVG rendered by Chrome vs model mask", "iouBrowserRender", "{:.3f}"),
    ]
    lines = ["| Measure | Median | Mean | 5th to 95th percentile |", "|---|---|---|---|"]
    for label, key, fmt in rows:
        s = data["summary"][key]
        scale = 1024 if key == "svgBytes" else 1
        value = lambda v: fmt.format(v / scale)  # noqa: E731
        lines.append(f"| {label} | {value(s['median'])} | {value(s['mean'])} | {value(s['p5'])} to {value(s['p95'])} |")
    lines += [
        "",
        f"{data['exported']} of {data['masks']} masks exported, in {data['browser']}. "
        "Source: [export_fidelity.json](eval/results/export_fidelity.json).",
    ]
    return "\n".join(lines)


def quality() -> str:
    data = load("quality.json")
    names = {
        "lightgbm": "LightGBM (shipped)",
        "ridge": "Ridge regression",
        "sam_score_calibrated": "SAM's own score, linearly calibrated",
        "sam_score_raw": "SAM's own score, as is",
    }
    lines = ["| Predictor | MAE [95% CI] | Spearman [95% CI] | ECE |", "|---|---|---|---|"]
    for key, label in names.items():
        m = data["models"][key]
        lines.append(
            f"| {label} | {interval({'value': m['mae'], 'ci95': m['mae_ci95']}, 4)} | "
            f"{interval({'value': m['spearman'], 'ci95': m['spearman_ci95']})} | {m['ece']:.4f} |"
        )
    shipped = data["models"]["lightgbm"]
    delta = shipped["mae_minus_sam_calibrated"]
    spear = shipped["spearman_minus_sam_raw"]
    bad = round(data["eval"]["bad_fraction"] * data["eval"]["rows"])
    lines += [
        "",
        f"Against the calibrated SAM score, LightGBM's MAE differs by {interval(delta, 4)}. "
        f"Against the raw score, its Spearman correlation differs by {interval(spear)}.",
        "",
        f"**Flagging bad masks** (true IoU below {data['bad_iou']}; the eval set has only {bad} of them), "
        "each predictor at the threshold chosen on training data:",
        "",
        "| Predictor | Threshold | Masks flagged | Precision | Recall |",
        "|---|---|---|---|---|",
    ]
    for key, label in names.items():
        f = data["models"][key]["at_own_validation_threshold"]
        lines.append(f"| {label} | {f['threshold']:.2f} | {f['flagged']} | {f['precision']:.2f} | {f['recall']:.2f} |")
    lines += [
        "",
        f"Trained on {data['train']['rows']} predictions from {data['train']['images']} images. "
        "Source: [quality.json](eval/results/quality.json), [quality.md](eval/results/quality.md).",
    ]
    return "\n".join(lines)


def network() -> str:
    data = load("network.json")
    lines = ["| Host | Requests |", "|---|---|"]
    lines += [f"| {host} | {count} |" for host, count in data["requestsByHost"].items()]
    lines += [
        "",
        f"Non-GET requests: {data['nonGetRequests']}. Bytes sent in request bodies: {data['requestBodyBytes']}. "
        f"Recorded in {data['browser']}. Source: [network.json](eval/results/network.json).",
    ]
    return "\n".join(lines)


def main() -> None:
    readme = REPO / "README.md"
    text = readme.read_text()
    for name, build in (("network", network), ("segmentation", segmentation), ("latency", latency), ("export", export), ("quality", quality)):
        pattern = re.compile(f"(<!-- begin:{name} -->\n).*?(<!-- end:{name} -->)", re.S)
        text, count = pattern.subn(lambda m: m[1] + "\n" + build() + "\n\n" + m[2], text)
        if count != 1:
            raise SystemExit(f"README needs exactly one '{name}' block, found {count}")
    readme.write_text(text)


if __name__ == "__main__":
    main()
