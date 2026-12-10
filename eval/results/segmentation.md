# Segmentation benchmark

150 instances. Brackets are 95% bootstrap intervals.

| Model | Prompt | Mean IoU | Median IoU | IoU>=0.5 | IoU>=0.75 | Boundary F |
|---|---|---|---|---|---|---|
| MobileSAM ONNX (browser models) | loop | 0.800 [0.772, 0.827] | 0.858 [0.844, 0.871] | 0.933 [0.893, 0.967] | 0.733 [0.660, 0.807] | 0.784 [0.750, 0.814] |
| MobileSAM ONNX (browser models) | point | 0.604 [0.557, 0.653] | 0.654 [0.578, 0.792] | 0.627 [0.547, 0.707] | 0.447 [0.373, 0.527] | 0.601 [0.551, 0.654] |
| MobileSAM PyTorch (same weights) | loop | 0.800 [0.772, 0.827] | 0.858 [0.844, 0.872] | 0.933 [0.893, 0.967] | 0.733 [0.660, 0.807] | 0.784 [0.750, 0.814] |
| MobileSAM PyTorch (same weights) | point | 0.604 [0.557, 0.653] | 0.654 [0.577, 0.792] | 0.627 [0.547, 0.707] | 0.447 [0.373, 0.527] | 0.601 [0.551, 0.654] |
| SAM ViT-B PyTorch (server reference) | loop | 0.766 [0.733, 0.797] | 0.836 [0.806, 0.866] | 0.873 [0.820, 0.920] | 0.680 [0.607, 0.753] | 0.722 [0.688, 0.754] |
| SAM ViT-B PyTorch (server reference) | point | 0.522 [0.466, 0.573] | 0.518 [0.401, 0.641] | 0.513 [0.427, 0.593] | 0.367 [0.287, 0.440] | 0.506 [0.449, 0.560] |

## By object size (mean IoU)

| Model | Prompt | small | medium | large |
|---|---|---|---|---|
| MobileSAM ONNX (browser models) | loop | 0.768 [0.724, 0.804] (n=58) | 0.824 [0.781, 0.862] (n=70) | 0.809 [0.716, 0.880] (n=22) |
| MobileSAM ONNX (browser models) | point | 0.570 [0.490, 0.640] (n=58) | 0.614 [0.542, 0.686] (n=70) | 0.662 [0.528, 0.782] (n=22) |
| MobileSAM PyTorch (same weights) | loop | 0.768 [0.724, 0.804] (n=58) | 0.824 [0.781, 0.862] (n=70) | 0.809 [0.715, 0.880] (n=22) |
| MobileSAM PyTorch (same weights) | point | 0.570 [0.490, 0.640] (n=58) | 0.614 [0.542, 0.686] (n=70) | 0.662 [0.528, 0.782] (n=22) |
| SAM ViT-B PyTorch (server reference) | loop | 0.763 [0.716, 0.802] (n=58) | 0.751 [0.694, 0.806] (n=70) | 0.819 [0.738, 0.886] (n=22) |
| SAM ViT-B PyTorch (server reference) | point | 0.543 [0.460, 0.618] (n=58) | 0.509 [0.426, 0.584] (n=70) | 0.508 [0.338, 0.654] (n=22) |

## ONNX minus PyTorch, paired by instance

| Prompt | Mean IoU difference | Largest absolute difference |
|---|---|---|
| loop | +0.0000 [-0.0001, +0.0001] | 0.0073 |
| point | +0.0000 [-0.0000, +0.0001] | 0.0040 |

![IoU distributions](iou_distribution.png)
