# ADR-0007: Output the real photo pixels as a clipped cutout, not a redrawn vector

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** @zahyaah

## Context

The original export (ADR-0005, SPEC §1) traced the mask into a Bezier outline and filled
it with a flat color sampled from the source pixels. For a plain shape that works. For a
real object such as a croissant or a cup, the result was a single-colored silhouette.
The user's feedback was that the selection looked right but the output looked vague and
inaccurate.

Two redrawn alternatives were tried and rejected by the user:

1. A flat average-color fill (the original behavior).
2. A six-color flat palette (k-means layers over the outline).

Both regenerate the object. The user's requirement is different: the result must be the
actual pixels of the photo inside the marked region, on a transparent background.

## Decision

`buildResultSvg` now emits an SVG that embeds the real photo and clips it to the traced
outline:

- The mask is cleaned (`fillHoles`, `postprocessMask`) and its bounding box is cropped
  with 2 px of padding.
- The source pixels in that box are copied, with alpha set to 0 outside the mask, and
  encoded as a PNG data URI by an injected `encodePng` function. The DOM canvas lives in
  `src/ui/png.ts`, so `src/lib/**` stays DOM-free and unit-testable.
- The traced Bezier outline becomes a `<clipPath>` (`clip-rule="evenodd"`, so holes
  stay holes). The `<image>` uses it as its `clip-path`. The outline keeps the edge
  smooth at any zoom; the PNG supplies the real pixels.
- `document.ts` validates both the path data (`^[MCZ0-9.,\s-]*$`) and the image href
  (`^data:image\/png;base64,[A-Za-z0-9+/]*={0,2}$`). No other href or external URL can
  be emitted.

The flat-color sampler (`color/palette.ts`, `sampleAverageColor`) and the unused
`version.ts` were deleted. `color/` is gone; `PixelBuffer` now lives in `image/pixel-buffer.ts`.

## Consequences

**Good**

- The output is what the user drew around: real pixels, transparent elsewhere.
- Hole handling and outline smoothness from ADR-0005 are kept, now used as a clip.
- Pixel identity inside the mask and transparency outside it are covered by unit tests.

**Bad**

- The SVG is no longer a pure vector. File size grows to about 540 KB for a 537x551
  cutout because the PNG is embedded as base64.
- Tools differ in how they render a clipped `<image>`. It was checked in Chromium only;
  Figma and Inkscape were not opened (same limit as SPEC §9.7).

**Neutral**

- ADR-0005 remains correct for the vectorization stage. Only its flat-fill export is
  superseded.
- A "Download PNG" button is a small follow-up if a plain raster is preferred. It reuses
  the same cropped pixels.

## Alternatives considered

**Flat average-color fill.** Rejected: loses all detail.

**k-means flat palette layers.** Rejected: still a redraw, and the user rejected it.

**Plain PNG only.** Not rejected on merit: it is the simplest output. The SVG form was
kept because the product promise is an SVG cutout, and the clip outline stays vector.
