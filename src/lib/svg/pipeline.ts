import type { Point } from '../geometry/loop.js';
import type { PixelBuffer } from '../color/sample.js';
import { createBinaryMask, fillHoles, type BinaryMask } from '../mask/binary-mask.js';
import { postprocessMask } from '../mask/postprocess.js';
import { fitPolygon } from '../vectorize/bezier.js';
import { traceContours } from '../vectorize/contours.js';
import { buildPathData } from '../vectorize/path.js';
import { simplifyPolygon } from '../vectorize/simplify.js';
import { buildSvgDocument } from './document.js';

// Pixel-space constants, deliberately not resolution-relative (ADR-0005: the
// simplification tolerance is "the single knob governing whether output reads as
// clean vector or traced blob", tuned once against real MobileSAM output rather than
// derived per-image). The hole-fill threshold only needs to be big enough to erase
// small thresholding-noise specks inside an otherwise solid region — a real,
// intentionally-donut-shaped selection is holed on a much larger scale than that and
// survives untouched.
const SIMPLIFY_TOLERANCE_PX = 1.5;
const MAX_NOISE_HOLE_SIZE_PX = 64;
// Keeps traced edges off the crop border, so contours close cleanly.
const CROP_PADDING_PX = 2;

interface Box {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}

function foregroundBounds(mask: BinaryMask): Box | null {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -1;
  let maxY = -1;
  for (let y = 0; y < mask.height; y++) {
    for (let x = 0; x < mask.width; x++) {
      if (mask.data[y * mask.width + x] !== 1) continue;
      minX = Math.min(minX, x);
      minY = Math.min(minY, y);
      maxX = Math.max(maxX, x);
      maxY = Math.max(maxY, y);
    }
  }
  if (maxX < 0) return null;
  return {
    x: minX - CROP_PADDING_PX,
    y: minY - CROP_PADDING_PX,
    width: maxX - minX + 1 + CROP_PADDING_PX * 2,
    height: maxY - minY + 1 + CROP_PADDING_PX * 2,
  };
}

/** Copies `box` out of the mask; pixels outside the source (the padding) are 0. */
function cropMask(mask: BinaryMask, box: Box): BinaryMask {
  const out = createBinaryMask(box.width, box.height);
  for (let y = 0; y < box.height; y++) {
    for (let x = 0; x < box.width; x++) {
      const sx = box.x + x;
      const sy = box.y + y;
      if (sx < 0 || sy < 0 || sx >= mask.width || sy >= mask.height) continue;
      out.data[y * box.width + x] = mask.data[sy * mask.width + sx]!;
    }
  }
  return out;
}

function tracePath(mask: BinaryMask): string {
  const curves = traceContours(mask).map((polygon) =>
    fitPolygon(simplifyPolygon(polygon, SIMPLIFY_TOLERANCE_PX), SIMPLIFY_TOLERANCE_PX),
  );
  return buildPathData(curves);
}

/**
 * Copies `box` out of the source photo, keeping only pixels inside `mask` (everything
 * else becomes fully transparent). The embedded image therefore holds the cut-out
 * subject and nothing of the background around it, even if the SVG is ungrouped or the
 * image extracted from it.
 */
function cropMaskedPixels(pixels: PixelBuffer, mask: BinaryMask, box: Box): PixelBuffer {
  const data = new Uint8ClampedArray(box.width * box.height * 4);
  for (let y = 0; y < box.height; y++) {
    for (let x = 0; x < box.width; x++) {
      const sx = box.x + x;
      const sy = box.y + y;
      if (sx < 0 || sy < 0 || sx >= pixels.width || sy >= pixels.height) continue;
      if (mask.data[sy * mask.width + sx] !== 1) continue;
      const from = (sy * pixels.width + sx) * 4;
      data.set(pixels.data.subarray(from, from + 3), (y * box.width + x) * 4);
      data[(y * box.width + x) * 4 + 3] = 255;
    }
  }
  return { data, width: box.width, height: box.height };
}

/**
 * The full mask-to-SVG pipeline (`mask-postprocess` → `vectorize` → `svg-export`, per
 * SPEC's capability map), composed as one pure function over plain data so it can be
 * unit-tested like every module it calls — no DOM, no canvas, no model. The result is
 * the real photo, cut out: the subject's own pixels, cropped to its bounding box, clipped
 * by the traced vector outline so edges stay smooth at any zoom. Nothing is redrawn or
 * recolored. `encodePng` turns the cropped pixels into a PNG data URI; it is injected
 * because encoding needs a canvas, which this module deliberately does not touch.
 * Returns `null` for a mask with no surviving contour rather than an empty document.
 */
export function buildResultSvg(
  mask: BinaryMask,
  anchor: Point,
  sourcePixels: PixelBuffer,
  encodePng: (pixels: PixelBuffer) => string,
): string | null {
  const cleaned = postprocessMask(fillHoles(mask, MAX_NOISE_HOLE_SIZE_PX), anchor);
  const box = foregroundBounds(cleaned);
  if (box === null) return null;

  const pathData = tracePath(cropMask(cleaned, box));
  if (pathData === '') return null;

  const imageHref = encodePng(cropMaskedPixels(sourcePixels, cleaned, box));
  return buildSvgDocument({ width: box.width, height: box.height, pathData, imageHref });
}
