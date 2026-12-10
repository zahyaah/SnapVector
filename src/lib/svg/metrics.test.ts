import { describe, expect, it } from 'vitest';
import { createBinaryMask } from '../mask/binary-mask.js';
import { flattenPathData, pathStats, placedIou, rasterizePathData } from './metrics.js';

// A straight-edged square written as cubics, covering [1,5] by [1,5].
const SQUARE = 'M1,1C2,1 4,1 5,1C5,2 5,4 5,5C4,5 2,5 1,5C1,4 1,2 1,1Z';
const HOLE = 'M2,2C2,2 4,2 4,2C4,2 4,4 4,4C4,4 2,4 2,4C2,4 2,2 2,2Z';

function area(data: Uint8Array): number {
  return data.reduce((sum, value) => sum + value, 0);
}

describe('pathStats', () => {
  it('counts subpaths and cubic nodes', () => {
    expect(pathStats(`${SQUARE} ${HOLE}`)).toEqual({ pathCount: 2, nodeCount: 8 });
  });

  it('is zero for an empty path', () => {
    expect(pathStats('')).toEqual({ pathCount: 0, nodeCount: 0 });
  });
});

describe('rasterizePathData', () => {
  it('fills exactly the pixels whose centres are inside', () => {
    const mask = rasterizePathData(SQUARE, 8, 8);
    expect(area(mask.data)).toBe(16);
    expect(mask.data[1 * 8 + 1]).toBe(1);
    expect(mask.data[5 * 8 + 5]).toBe(0);
  });

  it('cuts a hole with the even-odd rule', () => {
    expect(area(rasterizePathData(`${SQUARE} ${HOLE}`, 8, 8).data)).toBe(12);
  });

  it('flattens one polygon per subpath', () => {
    expect(flattenPathData(`${SQUARE} ${HOLE}`)).toHaveLength(2);
  });
});

describe('placedIou', () => {
  const whole = createBinaryMask(6, 6);
  for (const index of [14, 15, 20, 21]) whole.data[index] = 1; // 2x2 at (2,2)
  const part = createBinaryMask(2, 2);
  part.data.fill(1);

  it('is 1 when the placed part matches', () => {
    expect(placedIou(part, 2, 2, whole)).toBe(1);
  });

  it('counts overlap and union across the offset', () => {
    expect(placedIou(part, 3, 2, whole)).toBeCloseTo(2 / 6);
  });

  it('treats two empty masks as identical', () => {
    expect(placedIou(createBinaryMask(2, 2), 0, 0, createBinaryMask(4, 4))).toBe(1);
  });
});
