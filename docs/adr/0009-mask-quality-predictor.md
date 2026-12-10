# ADR-0009: Ship a small trained predictor of mask quality, as JSON trees

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** @zahyaah

## Context

SAM reports its own predicted IoU, and it stays high on masks that are plainly wrong.
The app had no better signal to warn the user with.

## Decision

Train a LightGBM regressor to predict a mask's true IoU from features the browser already
has. Choose hyperparameters, the model and the warning threshold by image-grouped
cross-validation on 600 training images, and report on 150 images never used for either.
Export the trees as JSON and evaluate them with a short TypeScript function, so no new
runtime dependency is added. Python and TypeScript features are held together by shared
fixtures. The perimeter feature is divided by the square root of the area so that it
does not depend on image resolution.

## Consequences

- Better MAE and rank correlation than SAM's score (see `eval/results/quality.json`).
- Not demonstrably better at flagging bad masks: such masks are rare, and the warning
  misses most of them. The UI wording claims low confidence only.
- The model must be retrained if the encoder or decoder changes.
- Features were computed with Pillow resizing and native onnxruntime, while the browser
  uses canvas resizing and WebAssembly. The effect of that gap is not measured.

## Alternatives considered

**SAM's score alone.** Simplest, and as good at flagging in this data; worse at
estimating quality.

**Ridge regression.** Smaller, but weaker in cross-validation.

**Export to ONNX.** Would reuse the runtime, at the cost of an export toolchain for a
model that is a list of if-statements.
