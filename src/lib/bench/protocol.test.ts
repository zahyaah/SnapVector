import { describe, expect, it } from 'vitest';
import { MEASURED_RUNS, runProtocol, WARMUP_RUNS } from './protocol.js';

describe('runProtocol', () => {
  it('discards exactly the warm-up runs', async () => {
    let call = 0;
    const samples = await runProtocol(() => Promise.resolve(++call));
    expect(call).toBe(WARMUP_RUNS + MEASURED_RUNS);
    expect(samples).toHaveLength(MEASURED_RUNS);
    expect(samples[0]).toBe(WARMUP_RUNS + 1);
  });

  it('reports progress over all runs', async () => {
    const seen: number[] = [];
    await runProtocol(
      () => Promise.resolve(0),
      (done) => seen.push(done),
      1,
      2,
    );
    expect(seen).toEqual([1, 2, 3]);
  });
});
