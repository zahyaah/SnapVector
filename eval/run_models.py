"""Runs one model over a split with the committed prompts.

Usage: run_models.py <onnx|mobile|vitb> <eval|train|smoke> [--limit N]

onnx   the exact encoder and decoder the browser loads, on onnxruntime CPU
mobile MobileSAM in PyTorch with the same weights
vitb   SAM ViT-B in PyTorch, the server reference

Writes eval/cache/pred_<model>_<split>.json: one row per (instance, prompt) with the mask
as RLE, true IoU, timings, and (onnx only) the quality-model features.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

from common import (
    CACHE,
    DATA,
    ENCODER_INPUT_SIZE,
    IMAGES,
    MODELS,
    SEED,
    encode_mask,
    ground_truth,
    hardware,
    load_records,
    read_json,
    write_json,
)

sys.path.insert(0, str(Path(__file__).resolve().parent / "quality"))
from features import mask_features  # noqa: E402


def iou(a: np.ndarray, b: np.ndarray) -> float:
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 1.0


class OnnxModel:
    """Mirrors src/lib/sam: same graphs, same tensors, same coordinate scaling."""

    def __init__(self) -> None:
        import onnxruntime as ort

        self.runtime = f"onnxruntime {ort.__version__} (CPU)"
        options = ort.SessionOptions()
        providers = ["CPUExecutionProvider"]
        self.encoder = ort.InferenceSession(str(MODELS / "mobile_sam_image_encoder.onnx"), options, providers=providers)
        self.decoder = ort.InferenceSession(str(MODELS / "sam_mask_decoder_single.onnx"), options, providers=providers)

    def encode(self, image: Image.Image) -> None:
        width, height = image.size
        self.size = (width, height)
        self.scale = ENCODER_INPUT_SIZE / max(width, height)
        resized = image.resize(
            (int(width * self.scale + 0.5), int(height * self.scale + 0.5)), Image.BILINEAR
        )
        self.embedding = self.encoder.run(None, {"input_image": np.asarray(resized, np.float32)})[0]

    def decode(self, points, labels, box):
        coords, tags = list(points), list(labels)
        if box is None:
            coords.append((0.0, 0.0))  # SAM's padding point when there is no box
            tags.append(-1)
        else:
            coords += [(box[0], box[1]), (box[2], box[3])]
            tags += [2, 3]
        width, height = self.size
        masks, scores, _ = self.decoder.run(
            ["masks", "iou_predictions", "low_res_masks"],
            {
                "image_embeddings": self.embedding,
                "point_coords": np.asarray([coords], np.float32) * np.float32(self.scale),
                "point_labels": np.asarray([tags], np.float32),
                "mask_input": np.zeros((1, 1, 256, 256), np.float32),
                "has_mask_input": np.zeros(1, np.float32),
                "orig_im_size": np.asarray([height, width], np.float32),
            },
        )
        return masks[0, 0], float(scores[0, 0])


class TorchModel:
    def __init__(self, registry_key: str, checkpoint: str) -> None:
        import torch
        from mobile_sam import SamPredictor, sam_model_registry

        torch.manual_seed(SEED)
        self.torch = torch
        self.runtime = f"torch {torch.__version__} (CPU, {torch.get_num_threads()} threads)"
        model = sam_model_registry[registry_key](checkpoint=str(MODELS / checkpoint))
        model.eval()
        self.predictor = SamPredictor(model)

    def encode(self, image: Image.Image) -> None:
        self.predictor.set_image(np.asarray(image))

    def decode(self, points, labels, box):
        # Same mask selection as the single-mask ONNX decoder: with a box (five or more
        # prompt tokens) it returns SAM's single-mask token; with one point it returns
        # the best-scoring of the three multimask tokens.
        masks, scores, _ = self.predictor.predict(
            point_coords=np.asarray(points, np.float32),
            point_labels=np.asarray(labels, np.int32),
            box=None if box is None else np.asarray(box, np.float32),
            multimask_output=box is None,
            return_logits=True,
        )
        best = int(np.argmax(scores))
        return masks[best], float(scores[best])


def build(name: str):
    if name == "onnx":
        return OnnxModel()
    if name == "mobile":
        return TorchModel("vit_t", "mobile_sam.pt")
    return TorchModel("vit_b", "sam_vit_b_01ec64.pth")


def prompt_list(entry: dict):
    for variant, loop in enumerate(entry["loops"]):
        yield (
            "loop",
            variant,
            [(p["x"], p["y"]) for p in loop["points"]],
            [1 if p["label"] == "foreground" else 0 for p in loop["points"]],
            [loop["box"][k] for k in ("minX", "minY", "maxX", "maxY")],
            loop["polygon"],
        )
    yield ("point", 0, [tuple(entry["point"])], [1], None, None)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=["onnx", "mobile", "vitb"])
    parser.add_argument("split", choices=["eval", "train", "smoke"])
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    records = load_records(args.split)[: args.limit]
    prompts = {p["ann_id"]: p for p in read_json(DATA / f"prompts_{args.split}.json")}
    model = build(args.model)
    rows, encode_ms, decode_ms = [], [], []

    for index, record in enumerate(records):
        image = Image.open(IMAGES / record["file_name"]).convert("RGB")
        truth = ground_truth(record)
        start = time.perf_counter()
        model.encode(image)
        encode_ms.append((time.perf_counter() - start) * 1000)

        for kind, variant, points, labels, box, polygon in prompt_list(prompts[record["ann_id"]]):
            if args.split == "train" and kind != "loop":
                continue  # the app only has loop input, so the quality model trains on it
            start = time.perf_counter()
            logits, score = model.decode(points, labels, box)
            decode_ms.append((time.perf_counter() - start) * 1000)
            mask = logits > 0
            row = {
                "image_id": record["image_id"],
                "ann_id": record["ann_id"],
                "prompt": kind,
                "variant": variant,
                "iou": iou(mask, truth),
                "predicted_iou": score,
                "rle": encode_mask(mask),
            }
            if args.model == "onnx" and kind == "loop":
                row["features"] = mask_features(logits, score, polygon, model.embedding)
            rows.append(row)
        if (index + 1) % 25 == 0:
            print(f"{args.model} {args.split}: {index + 1}/{len(records)}", flush=True)

    write_json(
        CACHE / f"pred_{args.model}_{args.split}.json",
        {
            "model": args.model,
            "runtime": model.runtime,
            "hardware": hardware(),
            "encode_ms": encode_ms,
            "decode_ms": decode_ms,
            "rows": rows,
        },
        indent=None,
    )
    print(f"{args.model} {args.split}: mean IoU {np.mean([r['iou'] for r in rows]):.4f}")


if __name__ == "__main__":
    main()
