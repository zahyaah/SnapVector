# SnapVector

Draw a rough loop around anything in an image and get that object's real pixels back as a
transparent SVG cutout, computed entirely in your browser.
**[snapvector.vercel.app](https://snapvector.vercel.app)**

![Opening a photo of a bus, drawing a rough loop around it, and getting the cutout](docs/demo.gif)

<sub>Demo photo: [COCO val2017 000000566758](http://farm9.staticflickr.com/8476/8369612010_fc2424973c_z.jpg),
CC BY 2.0. Recorded by [scripts/record-demo.mjs](scripts/record-demo.mjs) with the wait for the model download cut.</sub>

## Privacy design

- **No image leaves the browser.** There is no backend and no upload endpoint. The
  [MobileSAM](https://github.com/ChaoningZhang/MobileSAM) models run locally through
  ONNX Runtime Web, and the SVG is assembled in the page.
- **No analytics**, on image content or otherwise. The app has no analytics script.
- **What is stored, and where:** the model weights, in this browser's Cache Storage
  (`snapvector-models-v1`), and your light or dark choice, in `localStorage`
  (`snapvector:theme`). Images and results are never stored.
- **What others can see:** the site's host sees the requests for the page, and Hugging
  Face sees the model download (your IP address and browser, as with any download).

**Verify it yourself:** open DevTools, go to the Network tab, then load an image and
draw a loop. Every request is a GET for the app or the model files, and none carries your
image. A scripted session recorded this:

<!-- begin:network -->

| Host | Requests |
|---|---|
| same origin | 13 |
| huggingface.co | 2 |
| us.aws.cdn.hf.co | 2 |

Non-GET requests: 0. Bytes sent in request bodies: 0. Recorded in Chrome 159.0.8154.59. Source: [network.json](eval/results/network.json).

<!-- end:network -->

## Results

### Segmentation

Prompts are simulated from COCO ground truth. A **loop** is the mask outline grown by 5 to
15% of the object size and jittered, then turned into a SAM prompt by the app's own code.
A **point** is one click at the middle of the object. All models get the same prompts.

<!-- begin:segmentation -->

| Model | Prompt | Mean IoU [95% CI] | IoU >= 0.5 | IoU >= 0.75 | Boundary F [95% CI] |
|---|---|---|---|---|---|
| MobileSAM ONNX (browser models) | loop | 0.800 [0.772, 0.827] | 0.933 | 0.733 | 0.784 [0.750, 0.814] |
| MobileSAM ONNX (browser models) | point | 0.604 [0.557, 0.653] | 0.627 | 0.447 | 0.601 [0.551, 0.654] |
| MobileSAM PyTorch (same weights) | loop | 0.800 [0.772, 0.827] | 0.933 | 0.733 | 0.784 [0.750, 0.814] |
| MobileSAM PyTorch (same weights) | point | 0.604 [0.557, 0.653] | 0.627 | 0.447 | 0.601 [0.551, 0.654] |
| SAM ViT-B PyTorch (server reference) | loop | 0.766 [0.733, 0.797] | 0.873 | 0.680 | 0.722 [0.688, 0.754] |
| SAM ViT-B PyTorch (server reference) | point | 0.522 [0.466, 0.573] | 0.513 | 0.367 | 0.506 [0.449, 0.560] |

150 instances of COCO val2017, seed 42. Browser ONNX minus PyTorch on loop prompts, paired: +0.0000 mean IoU, largest single difference 0.0073. Source: [segmentation.json](eval/results/segmentation.json). Median IoU and the split by object size are in [segmentation.md](eval/results/segmentation.md).

<!-- end:segmentation -->

![Fraction of instances above each IoU threshold](eval/results/iou_distribution.png)

SAM ViT-B scores below the much smaller MobileSAM on these prompts. See the caveat under
[Limitations](#limitations-and-failure-analysis) before reading much into that.

### Latency

<!-- begin:latency -->

Milliseconds, median / p95. Download and session creation are single measurements.

| Device | Provider | Download | Sessions | Encoder | Decoder | Vectorize | Click to result | Source |
|---|---|---|---|---|---|---|---|---|
| Laptop | pending device run | pending device run | pending device run | pending device run | pending device run | pending device run | pending device run | |
| Mid-range Android phone | pending device run | pending device run | pending device run | pending device run | pending device run | pending device run | pending device run | |
| iPhone 14 | pending device run | pending device run | pending device run | pending device run | pending device run | pending device run | pending device run | |
| Server SAM ViT-B (Apple M1) | PyTorch CPU | n/a | n/a | 4655 / 9524 | 42 / 96 | n/a | n/a | [JSON](eval/results/segmentation.json) |

Source: [latency.json](eval/results/latency.json).

<!-- end:latency -->

The server row was timed on an 8 GB laptop that was also running other programs, which
likely inflates its 95th percentile.

### Export fidelity

The app's own export code, run on the browser models' loop-prompt masks. The outline
alone keeps only the object nearest your loop, so it differs more from the raw model
mask than from the cleaned one.

<!-- begin:export -->

| Measure | Median | Mean | 5th to 95th percentile |
|---|---|---|---|
| Subpaths per SVG | 1.0 | 2.0 | 1.0 to 7.1 |
| Nodes per SVG | 27 | 39 | 7 to 117 |
| SVG size, KB | 69 | 103 | 15 to 334 |
| IoU, vector outline vs model mask | 0.965 | 0.931 | 0.800 to 0.988 |
| IoU, vector outline vs cleaned mask | 0.975 | 0.969 | 0.936 to 0.991 |
| IoU, SVG rendered by Chrome vs model mask | 0.985 | 0.950 | 0.817 to 0.998 |

150 of 150 masks exported, in Chrome 159.0.8154.59. Source: [export_fidelity.json](eval/results/export_fidelity.json).

<!-- end:export -->

## Mask quality predictor

A small model estimates how well a mask matches the object, from SAM's score, the mask's
stability and shape, how tightly it fills your loop, and statistics of the image
embedding. It is tested on 150 images it never saw.

<!-- begin:quality -->

| Predictor | MAE [95% CI] | Spearman [95% CI] | ECE |
|---|---|---|---|
| LightGBM (shipped) | 0.0692 [0.0561, 0.0850] | 0.809 [0.739, 0.857] | 0.0184 |
| Ridge regression | 0.0754 [0.0628, 0.0928] | 0.744 [0.648, 0.824] | 0.0117 |
| SAM's own score, linearly calibrated | 0.0887 [0.0740, 0.1069] | 0.645 [0.519, 0.747] | 0.0154 |
| SAM's own score, as is | 0.1389 [0.1167, 0.1641] | 0.645 [0.519, 0.747] | 0.1376 |

Against the calibrated SAM score, LightGBM's MAE differs by -0.0195 [-0.0291, -0.0099]. Against the raw score, its Spearman correlation differs by 0.164 [0.072, 0.276].

**Flagging bad masks** (true IoU below 0.5; the eval set has only 10 of them), each predictor at the threshold chosen on training data:

| Predictor | Threshold | Masks flagged | Precision | Recall |
|---|---|---|---|---|
| LightGBM (shipped) | 0.53 | 5 | 0.60 | 0.30 |
| Ridge regression | 0.56 | 8 | 0.50 | 0.40 |
| SAM's own score, linearly calibrated | 0.63 | 7 | 0.43 | 0.30 |
| SAM's own score, as is | 0.83 | 3 | 1.00 | 0.30 |

Trained on 1800 predictions from 600 images. Source: [quality.json](eval/results/quality.json), [quality.md](eval/results/quality.md).

<!-- end:quality -->

**Read this honestly.** The trained model ranks and estimates mask quality better than
SAM's own score. It is **not** shown to be better at the one thing the app uses it for,
flagging bad masks: it catches the same share of them as SAM's raw score at that score's
threshold, with lower precision, on very few examples. Expect the "low confidence mask"
warning to miss most bad masks.

![Calibration curve](eval/results/calibration.png)

## Architecture

1. **Loop to prompt.** The loop becomes a box plus a few points inside and outside it.
2. **Segment.** The encoder runs once per image and the decoder once per loop, in
   WebAssembly.
3. **Vectorize.** Hole filling and smoothing, marching squares, Douglas-Peucker, then
   cubic Bezier fitting.
4. **Export.** The photo pixels inside the mask are cropped, embedded in the SVG and
   clipped by the vector outline. Nothing is redrawn or recolored.
5. **Check.** The quality predictor flags masks it expects to be poor.

Everything under `src/lib/` is plain functions with unit tests and no DOM. The app is
vanilla TypeScript and Vite with one runtime dependency, `onnxruntime-web`. Evaluation
and training code is Python, in `eval/`.

| Decision | Record |
|---|---|
| Client-side only | [ADR-0001](docs/adr/0001-client-side-first-architecture.md) |
| Vanilla TypeScript and Vite | [ADR-0002](docs/adr/0002-vanilla-typescript-and-vite.md) |
| MobileSAM over SAM ViT-H | [ADR-0003](docs/adr/0003-mobilesam-over-sam-vit-h.md) |
| Model delivery and caching | [ADR-0004](docs/adr/0004-model-delivery-and-caching.md) |
| Hand-written vectorization | [ADR-0005](docs/adr/0005-hand-written-vectorization.md) |
| Performance checkpoint | [ADR-0006](docs/adr/0006-performance-checkpoint.md) |
| Real-photo cutout | [ADR-0007](docs/adr/0007-real-photo-cutout.md) |
| Astryx theme tokens, CSS only | [ADR-0008](docs/adr/0008-astryx-theme-tokens-only.md) |
| Mask quality predictor | [ADR-0009](docs/adr/0009-mask-quality-predictor.md) |

## Limitations and failure analysis

The ten worst loop-prompt cases are pictured and explained in
[eval/results/failures/analysis.md](eval/results/failures/analysis.md). The recurring
causes are objects that overlap or touch the target, thin structures, and places where
COCO's annotation draws the object differently. The model's own score stays high on all
ten.

- **Simulated users.** Loops come from ground truth masks, not from people.
- **Small images.** COCO images are at most 640 px; the app accepts up to 2048 px.
- **Not the browser runtime.** The accuracy numbers come from the same ONNX files on
  native onnxruntime with Pillow resizing, not WebAssembly with canvas resizing.
- **The ViT-B result is not cross-checked.** It was run through the SAM implementation
  that ships inside the MobileSAM package. Its configuration matches ViT-B, the weights
  load exactly and the checkpoint hash is right, but it was not compared with Meta's own
  package. It also holds only for these loose, simulated prompts.
- **The SVG is not purely vector.** It carries the cutout as an embedded PNG.
- **Quality training data** is a split of COCO val2017, not train2017.
- **Not done:** the optional DAVIS subset, and latency on real devices (the pending rows).
- Drawing a loop needs a pointer; there is no keyboard alternative yet.

## What I would do next

1. **Collect real loops** from a few people on larger photos, and rerun the benchmark and
   the quality model on them.
2. **Make the warning useful** by training on harder prompts so there are more bad masks
   to learn from, and choosing the threshold for recall.
3. **Move inference off the main thread** and try WebGPU, measured with `/bench` before
   and after.

## Reproduce each number

Needs Node 24, [uv](https://docs.astral.sh/uv/), Google Chrome, ffmpeg and, on macOS,
`brew install libomp` for LightGBM. Seeds are fixed, and the
sampled ids are committed in [eval/data/](eval/data/).

| Numbers | Command |
|---|---|
| Everything below except device latency | `make all` |
| Dependencies | `make setup` |
| Data, weights and simulated prompts | `make data prompts` |
| Segmentation table, plot, failure images | `make segmentation` |
| Export fidelity table | `make export` |
| Quality predictor | `make quality` |
| Network table and demo GIF | `make demo` |
| README tables | `make readme` |
| Tests | `make test` |
| Five-image smoke run (what CI does) | `make setup-smoke smoke` |

**Device latency:** open `/bench` on the device, choose its class, press *Run benchmark*,
copy the JSON into `eval/results/devices/<name>.json`, then run
`make latency readme`.

## Local development

```bash
npm install
npm run dev       # http://localhost:5173
npm run check     # typecheck, lint, unit tests
npm run a11y      # axe and overflow scan (needs `npm run preview` running)
```

More background: [SPEC.md](SPEC.md), [tasks/plan.md](tasks/plan.md), [docs/](docs/).

## License

MIT, see [LICENSE](LICENSE). Model weights: MobileSAM and SAM are Apache-2.0; the ONNX
export is MIT. COCO images keep their own Flickr licences.
