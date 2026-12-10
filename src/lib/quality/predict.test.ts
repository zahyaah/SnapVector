import { describe, expect, it } from 'vitest';

import type { QualityFeatures } from './features.js';
import { predictIou, type QualityModel } from './predict.js';

const features: QualityFeatures = {
  predicted_iou: 0.8,
  stability_score: 0.9,
  area_ratio: 0.2,
  perimeter_area_ratio: 0.1,
  component_count: 1,
  loop_tightness: 0.7,
  embedding_mean: 0,
  embedding_std: 1,
  embedding_mean_abs: 0.5,
};

describe('predictIou', () => {
  it('sums tree leaves, going left when the value is at or below the split', () => {
    const model: QualityModel = {
      features: ['predicted_iou', 'component_count'],
      threshold: 0.5,
      trees: [
        [0, 0.8, 0.5, 0.9],
        [1, 0.5, 0, [0, 0.5, 0, 0.25]],
      ],
    };
    expect(predictIou(model, features)).toBeCloseTo(0.75);
  });

  it('applies a standardized linear model', () => {
    const model: QualityModel = {
      features: ['predicted_iou'],
      threshold: 0.5,
      linear: { mean: [0.6], scale: [0.2], coefficients: [0.1], intercept: 0.5 },
    };
    expect(predictIou(model, features)).toBeCloseTo(0.6);
  });

  it('clamps to the IoU range', () => {
    expect(predictIou({ features: [], threshold: 0.5, trees: [3] }, features)).toBe(1);
    expect(predictIou({ features: [], threshold: 0.5, trees: [-3] }, features)).toBe(0);
  });
});
