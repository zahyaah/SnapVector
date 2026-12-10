import type { Point } from '../geometry/loop.js';
import { createBinaryMask, type BinaryMask } from '../mask/binary-mask.js';

/**
 * Export fidelity measurements: how big the downloaded file is, how complex its outline
 * is, and how closely that outline matches the mask it was traced from.
 */

// Line segments per cubic when flattening. Fitted curves span a few pixels to a few
// hundred, so 24 keeps the flattening error far below one pixel.
const STEPS_PER_CURVE = 24;

export interface PathStats {
  /** Closed subpaths: one per outer boundary or hole. */
  readonly pathCount: number;
  /** On-curve anchor points, one per cubic segment of a closed subpath. */
  readonly nodeCount: number;
}

export function pathStats(pathData: string): PathStats {
  return {
    pathCount: pathData.split('M').length - 1,
    nodeCount: pathData.split('C').length - 1,
  };
}

function parseNumbers(text: string): number[] {
  return text
    .split(/[\s,]+/)
    .filter((part) => part !== '')
    .map(Number);
}

/** Flattens the `M x,y C ... Z` dialect that `buildPathData` emits into polygons. */
export function flattenPathData(pathData: string): Point[][] {
  const polygons: Point[][] = [];
  for (const subpath of pathData.split('M')) {
    if (subpath.trim() === '') continue;
    const [start = '', ...curves] = subpath.replace(/Z/g, '').split('C');
    const [sx = 0, sy = 0] = parseNumbers(start);
    let from: Point = { x: sx, y: sy };
    const polygon: Point[] = [from];
    for (const curve of curves) {
      const [x1 = 0, y1 = 0, x2 = 0, y2 = 0, x3 = 0, y3 = 0] = parseNumbers(curve);
      for (let step = 1; step <= STEPS_PER_CURVE; step++) {
        const t = step / STEPS_PER_CURVE;
        const u = 1 - t;
        const a = u * u * u;
        const b = 3 * u * u * t;
        const c = 3 * u * t * t;
        const d = t * t * t;
        polygon.push({
          x: a * from.x + b * x1 + c * x2 + d * x3,
          y: a * from.y + b * y1 + c * y2 + d * y3,
        });
      }
      from = { x: x3, y: y3 };
    }
    polygons.push(polygon);
  }
  return polygons;
}

/**
 * Even-odd scanline fill sampled at pixel centres, which is how an SVG renderer decides
 * whether pixel (x, y), covering [x, x+1] by [y, y+1], is inside the clip path.
 */
export function rasterizePathData(pathData: string, width: number, height: number): BinaryMask {
  const mask = createBinaryMask(width, height);
  const polygons = flattenPathData(pathData);

  for (let y = 0; y < height; y++) {
    const scan = y + 0.5;
    const crossings: number[] = [];
    for (const polygon of polygons) {
      for (let i = 0; i < polygon.length; i++) {
        const a = polygon[i]!;
        const b = polygon[(i + 1) % polygon.length]!;
        if (a.y <= scan === b.y <= scan) continue;
        crossings.push(a.x + ((scan - a.y) / (b.y - a.y)) * (b.x - a.x));
      }
    }
    crossings.sort((a, b) => a - b);
    for (let i = 0; i + 1 < crossings.length; i += 2) {
      const first = Math.max(0, Math.ceil(crossings[i]! - 0.5));
      const last = Math.min(width - 1, Math.floor(crossings[i + 1]! - 0.5));
      for (let x = first; x <= last; x++) mask.data[y * width + x] = 1;
    }
  }
  return mask;
}

/**
 * IoU between `part`, a mask placed at (`offsetX`, `offsetY`) inside the frame of
 * `whole`, and `whole` itself. Two empty masks count as identical.
 */
export function placedIou(
  part: BinaryMask,
  offsetX: number,
  offsetY: number,
  whole: BinaryMask,
): number {
  let partArea = 0;
  let intersection = 0;
  for (let y = 0; y < part.height; y++) {
    for (let x = 0; x < part.width; x++) {
      if (part.data[y * part.width + x] !== 1) continue;
      partArea++;
      const wx = offsetX + x;
      const wy = offsetY + y;
      if (wx < 0 || wy < 0 || wx >= whole.width || wy >= whole.height) continue;
      if (whole.data[wy * whole.width + wx] === 1) intersection++;
    }
  }
  let wholeArea = 0;
  for (const value of whole.data) wholeArea += value;
  const union = partArea + wholeArea - intersection;
  return union === 0 ? 1 : intersection / union;
}
