/** The fixed latency protocol: warm-up runs are executed and thrown away. */
export const WARMUP_RUNS = 3;
export const MEASURED_RUNS = 30;

export async function runProtocol<T>(
  run: () => Promise<T>,
  onRun?: (done: number, total: number) => void,
  warmup: number = WARMUP_RUNS,
  measured: number = MEASURED_RUNS,
): Promise<T[]> {
  const total = warmup + measured;
  const samples: T[] = [];
  for (let i = 0; i < total; i++) {
    const sample = await run();
    if (i >= warmup) samples.push(sample);
    onRun?.(i + 1, total);
  }
  return samples;
}
