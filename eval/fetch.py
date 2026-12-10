"""Downloads annotations, images and model weights. Nothing downloaded is committed.

Usage: fetch.py annotations | images <split>... | models [onnx|mobile|vitb]...
Model files are checked against eval/data/checksums.json, which is committed.
"""

from __future__ import annotations

import hashlib
import sys
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import CACHE, DATA, IMAGES, MODELS, load_records, read_json, write_json

# The COCO bucket, addressed through S3 directly: images.cocodataset.org is the same
# data over plain HTTP.
COCO = "https://s3.amazonaws.com/images.cocodataset.org/"
ANNOTATIONS_URL = COCO + "annotations/annotations_trainval2017.zip"
ATTEMPTS = 8
IMAGE_URL = COCO + "val2017/{}"
# The two ONNX files are exactly the ones the web app loads (src/lib/sam/model-urls.ts).
HF = "https://huggingface.co/Acly/MobileSAM/resolve/0d3b403339b4674a82493d5e97964dd78089ddc8/"
MODEL_FILES = {
    "onnx": [
        (HF + "mobile_sam_image_encoder.onnx", "mobile_sam_image_encoder.onnx"),
        (HF + "sam_mask_decoder_single.onnx", "sam_mask_decoder_single.onnx"),
    ],
    "mobile": [
        (
            "https://raw.githubusercontent.com/ChaoningZhang/MobileSAM/"
            "f706ad9c4eb7f219c00d9050e46328518ffb65d2/weights/mobile_sam.pt",
            "mobile_sam.pt",
        )
    ],
    "vitb": [
        ("https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth", "sam_vit_b_01ec64.pth")
    ],
}


def download(url: str, target: Path) -> None:
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    for attempt in range(ATTEMPTS):
        try:
            urllib.request.urlretrieve(url, partial)
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if attempt == ATTEMPTS - 1:
                raise
            time.sleep(2**attempt)
    partial.rename(target)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_annotations() -> None:
    target = CACHE / "instances_val2017.json"
    if target.exists():
        return
    archive = CACHE / "annotations.zip"
    download(ANNOTATIONS_URL, archive)
    with zipfile.ZipFile(archive) as zf:
        target.write_bytes(zf.read("annotations/instances_val2017.json"))
    archive.unlink()


def fetch_images(splits: list[str]) -> None:
    names = sorted({r["file_name"] for split in splits for r in load_records(split)})
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: download(IMAGE_URL.format(n), IMAGES / n), names))
    print(f"{len(names)} images present")


def fetch_models(groups: list[str]) -> None:
    checksum_file = DATA / "checksums.json"
    checksums = read_json(checksum_file) if checksum_file.exists() else {}
    for group in groups:
        for url, name in MODEL_FILES[group]:
            download(url, MODELS / name)
            actual = sha256(MODELS / name)
            expected = checksums.setdefault(name, actual)
            if actual != expected:
                raise SystemExit(f"checksum mismatch for {name}: {actual} != {expected}")
            print("verified", name)
    write_json(checksum_file, checksums)


def main() -> None:
    command, *args = sys.argv[1:]
    if command == "annotations":
        fetch_annotations()
    elif command == "images":
        fetch_images(args)
    elif command == "models":
        fetch_models(args or list(MODEL_FILES))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
