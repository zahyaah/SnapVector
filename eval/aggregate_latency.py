"""Turns eval/results/devices/*.json (copied from /bench) into a median and p95 table,
alongside server SAM latency from the segmentation benchmark.

Writes eval/results/latency.json and latency.md. A device class with no file is listed
as "pending device run".
"""

from __future__ import annotations

import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
EXPECTED = {"laptop": "Laptop", "android": "Mid-range Android phone", "iphone14": "iPhone 14"}
PER_RUN = ("encoderMs", "decoderMs", "vectorizeMs", "totalMs")
PENDING = "pending device run"


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def summarize_device(data: dict, source: str) -> dict:
    row = {
        "source": source,
        "device_class": data["device_class"],
        "device_label": data["device_label"],
        "user_agent": data["user_agent"],
        "hardware_concurrency": data["hardware_concurrency"],
        "execution_provider": data["execution_provider"],
        "model_download_ms": data["model_download_ms"],
        "session_creation_ms": data["session_creation_ms"],
        "peak_js_heap_bytes": data["peak_js_heap_bytes"],
        "runs": len(data["samples"]),
    }
    for key in PER_RUN:
        values = [sample[key] for sample in data["samples"]]
        row[key] = {"median": percentile(values, 0.5), "p95": percentile(values, 0.95)}
    return row


def aggregate(results: Path) -> dict:
    devices = [
        summarize_device(json.loads(path.read_text()), f"devices/{path.name}")
        for path in sorted((results / "devices").glob("*.json"))
    ]
    segmentation = results / "segmentation.json"
    server = None
    if segmentation.exists():
        vitb = json.loads(segmentation.read_text())["models"]["vitb"]
        server = {key: vitb[key] for key in ("label", "runtime", "hardware", "encoder_ms", "decoder_ms")}
    present = {d["device_class"] for d in devices}
    return {"devices": devices, "pending": [c for c in EXPECTED if c not in present], "server_sam": server}


def to_markdown(data: dict) -> str:
    def pair(entry: dict) -> str:
        return f"{entry['median']:.0f} / {entry['p95']:.0f}"

    lines = [
        "Milliseconds, median / p95. Download and session creation are single measurements.",
        "",
        "| Device | Provider | Download | Sessions | Encoder | Decoder | Vectorize | Click to result | Source |",
        "|" + "---|" * 9,
    ]
    for d in data["devices"]:
        label = d["device_label"] or EXPECTED.get(d["device_class"], d["device_class"])
        lines.append(
            f"| {label} | {d['execution_provider']} | {d['model_download_ms']:.0f} | {d['session_creation_ms']:.0f} | "
            + " | ".join(pair(d[k]) for k in PER_RUN)
            + f" | [JSON]({d['source']}) |"
        )
    for device in data["pending"]:
        lines.append(f"| {EXPECTED[device]} | " + " | ".join([PENDING] * 7) + " | |")
    server = data["server_sam"]
    if server:
        lines.append(
            f"| Server SAM ViT-B ({server['hardware']['cpu']}) | PyTorch CPU | n/a | n/a | "
            f"{pair(server['encoder_ms'])} | {pair(server['decoder_ms'])} | n/a | n/a | [JSON](segmentation.json) |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    data = aggregate(RESULTS)
    (RESULTS / "latency.json").write_text(json.dumps(data, indent=1) + "\n")
    (RESULTS / "latency.md").write_text("# Latency\n\n" + to_markdown(data))
    print(to_markdown(data))


if __name__ == "__main__":
    main()
