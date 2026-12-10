export interface RetryOptions {
  readonly attempts?: number;
  readonly wait?: (ms: number) => Promise<void>;
  readonly now?: () => number;
}

export interface TimedResult<T> {
  readonly value: T;
  /** Duration of the successful attempt only, so retries never inflate a latency. */
  readonly ms: number;
  readonly attempts: number;
}

const sleep = (ms: number): Promise<void> => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Runs `work`, retrying with a growing pause. For network steps: a dropped DNS lookup
 * surfaces in Safari as a bare "Load failed", so the final error names the step.
 */
export async function timedWithRetry<T>(
  step: string,
  work: () => Promise<T>,
  { attempts = 3, wait = sleep, now = () => performance.now() }: RetryOptions = {},
): Promise<TimedResult<T>> {
  for (let attempt = 1; ; attempt++) {
    const start = now();
    try {
      const value = await work();
      return { value, ms: now() - start, attempts: attempt };
    } catch (error) {
      if (attempt >= attempts) {
        const cause = error instanceof Error ? error.message : String(error);
        throw new Error(`${step} failed after ${String(attempts)} attempts: ${cause}`, {
          cause: error,
        });
      }
      await wait(attempt * 1000);
    }
  }
}
