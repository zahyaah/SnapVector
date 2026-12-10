import { qualityFeatures, type QualityInput } from './features.js';
import modelJson from './model.json';
import { predictIou, type QualityModel } from './predict.js';

// Written by eval/quality/train.py. Imported dynamically by the app, so it stays out of
// the initial bundle.
const model = modelJson as unknown as QualityModel;

export interface MaskQuality {
  readonly predictedIou: number;
  readonly lowConfidence: boolean;
}

export function assessMask(input: QualityInput): MaskQuality {
  const predictedIou = predictIou(model, qualityFeatures(input));
  return { predictedIou, lowConfidence: predictedIou < model.threshold };
}
