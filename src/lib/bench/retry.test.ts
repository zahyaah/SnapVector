import { describe, expect, it } from 'vitest';
import { timedWithRetry } from './retry.js';

const noWait = (): Promise<void> => Promise.resolve();

/** Fails `failures` times the way Safari does on a DNS drop, then succeeds. */
function flaky(failures: number): () => Promise<string> {
  let calls = 0;
  return () =>
    ++calls <= failures
      ? Promise.reject(new TypeError('Load failed'))
      : Promise.resolve('bytes');
}

describe('timedWithRetry', () => {
  it('recovers from a transient failure and says how many attempts it took', async () => {
    const result = await timedWithRetry('Model download', flaky(2), { wait: noWait });
    expect(result.value).toBe('bytes');
    expect(result.attempts).toBe(3);
  });

  it('times only the successful attempt, not the failures or the pauses', async () => {
    let clock = 0;
    let calls = 0;
    const result = await timedWithRetry(
      'Model download',
      () => {
        clock += ++calls === 1 ? 5000 : 40;
        return calls === 1 ? Promise.reject(new Error('x')) : Promise.resolve(1);
      },
      { wait: noWait, now: () => clock },
    );
    expect(result.ms).toBe(40);
  });

  it('names the step and keeps the cause when every attempt fails', async () => {
    await expect(timedWithRetry('Model download', flaky(99), { wait: noWait })).rejects.toThrow(
      'Model download failed after 3 attempts: Load failed',
    );
  });
});
