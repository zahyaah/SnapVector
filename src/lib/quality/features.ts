import type { Point } from '../geometry/loop.js';
import { signedArea } from '../geometry/loop.js';

/**
 * Features of one SAM prediction, for the mask quality predictor. eval/quality/features.py
 * computes the same ones for training; features.test.ts holds the two together.
 */
export interface QualityInput {
  readonly logits: Float32Array;
  readonly width: number;
  readonly height: number;
  readonly predictedIou: number;
  readonly loop: readonly Point[];
  readonly embedding: Float32Array;
}

export interface QualityFeatures {
  readonly predicted_iou: number;
  readonly stability_score: number;
  readonly area_ratio: number;
  readonly perimeter_area_ratio: number;
  readonly component_count: number;
  readonly loop_tightness: number;
  readonly embedding_mean: number;
  readonly embedding_std: number;
  readonly embedding_mean_abs: number;
}

const STABILITY_OFFSET = 1;

interface Shape {
  readonly mask: Uint8Array;
  readonly area: number;
  readonly stability: number;
}

function threshold(logits: Float32Array): Shape {
  const mask = new Uint8Array(logits.length);
  let area = 0;
  let tight = 0;
  let loose = 0;
  for (let i = 0; i < logits.length; i++) {
    const value = logits[i]!;
    if (value > 0) {
      mask[i] = 1;
      area++;
    }
    if (value > STABILITY_OFFSET) tight++;
    if (value > -STABILITY_OFFSET) loose++;
  }
  return { mask, area, stability: loose === 0 ? 0 : tight / loose };
}

/** Pixel edges between foreground and background, the image border included. */
function perimeter(mask: Uint8Array, width: number, height: number): number {
  let edges = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const index = y * width + x;
      if (mask[index] !== 1) continue;
      if (x === 0 || mask[index - 1] !== 1) edges++;
      if (x === width - 1 || mask[index + 1] !== 1) edges++;
      if (y === 0 || mask[index - width] !== 1) edges++;
      if (y === height - 1 || mask[index + width] !== 1) edges++;
    }
  }
  return edges;
}

/** 4-connected components, the same connectivity as lib/mask. */
function componentCount(mask: Uint8Array, width: number): number {
  const pending = mask.slice();
  const stack: number[] = [];
  let count = 0;
  const visit = (index: number): void => {
    if (pending[index] !== 1) return;
    pending[index] = 0;
    stack.push(index);
  };
  for (let start = 0; start < pending.length; start++) {
    if (pending[start] !== 1) continue;
    count++;
    visit(start);
    while (stack.length > 0) {
      const index = stack.pop()!;
      const x = index % width;
      if (x > 0) visit(index - 1);
      if (x < width - 1) visit(index + 1);
      visit(index - width);
      visit(index + width);
    }
  }
  return count;
}

function embeddingStats(values: Float32Array): [number, number, number] {
  let sum = 0;
  let absolute = 0;
  for (const value of values) {
    sum += value;
    absolute += Math.abs(value);
  }
  const mean = sum / values.length;
  let squares = 0;
  for (const value of values) squares += (value - mean) ** 2;
  return [mean, Math.sqrt(squares / values.length), absolute / values.length];
}

export function qualityFeatures(input: QualityInput): QualityFeatures {
  const { width, height } = input;
  const { mask, area, stability } = threshold(input.logits);
  const loopArea = Math.abs(signedArea(input.loop));
  const [mean, std, meanAbs] = embeddingStats(input.embedding);
  return {
    predicted_iou: input.predictedIou,
    stability_score: stability,
    area_ratio: area / (width * height),
    // Over the square root of the area, so it does not change with image resolution.
    perimeter_area_ratio: area === 0 ? 0 : perimeter(mask, width, height) / Math.sqrt(area),
    component_count: componentCount(mask, width),
    loop_tightness: loopArea > 0 ? area / loopArea : 0,
    embedding_mean: mean,
    embedding_std: std,
    embedding_mean_abs: meanAbs,
  };
}
