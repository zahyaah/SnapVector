import { describe, expect, it } from 'vitest';

import { assessMask } from './assess.js';
import { qualityFeatures, type QualityFeatures } from './features.js';
import fixtures from './fixtures.json';
import modelJson from './model.json';
import { predictIou, type QualityModel } from './predict.js';

const model = modelJson as unknown as QualityModel;

// Five fixed examples with the values eval/quality/features.py computes for them.
describe('quality features match the Python implementation', () => {
  it.each(fixtures)('$name', (fixture) => {
    const input = {
      logits: Float32Array.from(fixture.logits),
      width: fixture.width,
      height: fixture.height,
      predictedIou: fixture.predictedIou,
      loop: fixture.loop,
      embedding: Float32Array.from(fixture.embedding),
    };
    const actual = qualityFeatures(input);
    for (const [name, expected] of Object.entries(fixture.features)) {
      expect(actual[name as keyof QualityFeatures], name).toBeCloseTo(expected, 6);
    }
    expect(predictIou(model, actual)).toBeCloseTo(fixture.prediction, 6);
    expect(assessMask(input).lowConfidence).toBe(fixture.prediction < model.threshold);
  });
});
