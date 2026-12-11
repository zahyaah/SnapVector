import type { QualityFeatures } from './features.js';

/** A leaf value, or [feature index, threshold, left (<=), right (>)]. */
export type TreeNode = number | readonly [number, number, TreeNode, TreeNode];

export interface QualityModel {
  readonly features: readonly (keyof QualityFeatures)[];
  /** Masks predicted below this IoU are flagged. Chosen on validation data. */
  readonly threshold: number;
  readonly trees: readonly TreeNode[];
}

function walk(node: TreeNode, values: readonly number[]): number {
  if (typeof node === 'number') return node;
  const [feature, split, left, right] = node;
  return walk(values[feature]! <= split ? left : right, values);
}

/** The predicted true IoU of a mask, clamped to [0, 1]. */
export function predictIou(model: QualityModel, features: QualityFeatures): number {
  const values = model.features.map((name) => features[name]);
  let score = 0;
  for (const tree of model.trees) score += walk(tree, values);
  return Math.min(1, Math.max(0, score));
}
