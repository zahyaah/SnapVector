# Ten worst loop-prompt cases (browser models)

Green outline: COCO ground truth. Magenta: predicted mask. White: the simulated loop.
Ranked by IoU among the images whose licence allows derivatives (see `index.json` for
numbers, licences and sources). The causes below are a reading of each picture, not a
measured attribution.

| # | Image | What went wrong |
|---|---|---|
| 1 | ![](01_1952917.jpg) | **Wrong object inside the loop.** The target is a plant with thin leaves. The model took the solid body behind it, which fills far more of the loop. |
| 2 | ![](02_391977.jpg) | **Annotation convention.** The ground truth covers the table top without the plates. The model returned plates, cloth and the hanging skirt as one table. |
| 3 | ![](03_98004.jpg) | **Occlusion.** The target couch has a person sitting on it. The mask includes the person and a basket, which the ground truth excludes. |
| 4 | ![](04_443469.jpg) | **Similar tones and a clipped subject.** The mask leaves out much of the face and spills into the dark area below the body. |
| 5 | ![](05_1305458.jpg) | **Small subject in a dim crowd.** The mask runs into a neighbouring person in similar dark clothing. |
| 6 | ![](06_2159097.jpg) | **Two touching objects.** The target is the rider. The mask includes much of the motorcycle, which the loop also surrounds. |
| 7 | ![](07_356276.jpg) | **Split object with a look-alike neighbour.** A pole cuts the car in two and the mask continues into same-coloured bodywork outside the target. The model's own score was 0.98: confidently wrong. |
| 8 | ![](08_126838.jpg) | **Thin, cluttered structure.** The target bicycle sits on a rack among spokes and frames. The mask takes in surrounding metalwork. |
| 9 | ![](09_177845.jpg) | **Coarse ground truth.** The annotation is a triangle that includes the sky and water between the masts. The mask follows the hull and masts. |
| 10 | ![](10_608482.jpg) | **Thin parts across another object.** Two narrow skis cross the skier's legs. The mask takes part of the legs and misses parts of the skis. |

Patterns: occluders and touching neighbours (3, 6, 7, 10), thin structures (1, 8, 10),
and disagreement with how COCO drew the object (2, 9). The model's own predicted IoU is
high (0.77 to 0.98) on all ten, which is why a separate quality predictor was tried.
