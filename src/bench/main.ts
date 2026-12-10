import * as ort from 'onnxruntime-web/wasm';

import { MEASURED_RUNS, runProtocol, WARMUP_RUNS } from '../lib/bench/protocol.js';
import { timedWithRetry } from '../lib/bench/retry.js';
import { loopToSamPrompt } from '../lib/geometry/prompt.js';
import { assessMask } from '../lib/quality/assess.js';
import { runDecoder, runEncoder } from '../lib/sam/decode.js';
import { DECODER_MODEL_URL, ENCODER_MODEL_URL } from '../lib/sam/model-urls.js';
import { encoderInputSize, pixelsToEncoderTensor } from '../lib/sam/preprocess.js';
import { buildResult } from '../lib/svg/pipeline.js';
import { encodePngDataUri } from '../ui/png.js';

// A loop around the large shape in the bundled test image, as fractions of its size.
const LOOP_CENTRE = { x: 0.5, y: 0.52 };
const LOOP_RADIUS = { x: 0.27, y: 0.34 };

function element(selector: string): HTMLElement {
  const found = document.querySelector<HTMLElement>(selector);
  if (found === null) throw new Error(`Bench markup is missing ${selector}`);
  return found;
}

async function timed<T>(work: () => Promise<T> | T): Promise<[T, number]> {
  const start = performance.now();
  const value = await work();
  return [value, performance.now() - start];
}

function usedHeapBytes(): number | null {
  // Chromium only. Covers the JS heap, not the WASM memory the models live in.
  const memory = (performance as { memory?: { usedJSHeapSize: number } }).memory;
  return memory?.usedJSHeapSize ?? null;
}

async function download(url: string): Promise<ArrayBuffer> {
  // `no-store` bypasses the HTTP cache and never touches the app's Cache API copy.
  const response = await fetch(url, { cache: 'no-store' });
  if (!response.ok) throw new Error(`Download failed with HTTP ${String(response.status)}`);
  return response.arrayBuffer();
}

async function loadTestImage(): Promise<HTMLCanvasElement> {
  const response = await fetch(new URL('./test-image.jpg', import.meta.url));
  const bitmap = await createImageBitmap(await response.blob());
  const canvas = document.createElement('canvas');
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  canvas.getContext('2d')?.drawImage(bitmap, 0, 0);
  return canvas;
}

function resizedPixels(source: HTMLCanvasElement, width: number, height: number): ImageData {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d');
  if (context === null) throw new Error('2D canvas context unavailable');
  context.drawImage(source, 0, 0, width, height);
  return context.getImageData(0, 0, width, height);
}

async function bench(report: (message: string) => void): Promise<object> {
  report('Downloading models without the cache…');
  const {
    value: [encoderBytes, decoderBytes],
    ms: downloadMs,
    attempts: downloadAttempts,
  } = await timedWithRetry(
    'Model download from Hugging Face (check your connection or DNS)',
    () => Promise.all([download(ENCODER_MODEL_URL), download(DECODER_MODEL_URL)]),
  );
  const downloadedBytes = encoderBytes.byteLength + decoderBytes.byteLength;

  report('Creating sessions…');
  const [[encoder, decoder], sessionMs] = await timed(() =>
    Promise.all([
      ort.InferenceSession.create(encoderBytes, { executionProviders: ['wasm'] }),
      ort.InferenceSession.create(decoderBytes, { executionProviders: ['wasm'] }),
    ]),
  );

  const image = await loadTestImage();
  const size = { width: image.width, height: image.height };
  const loop = Array.from({ length: 64 }, (_, i) => {
    const angle = (i / 64) * Math.PI * 2;
    return {
      x: size.width * (LOOP_CENTRE.x + LOOP_RADIUS.x * Math.cos(angle)),
      y: size.height * (LOOP_CENTRE.y + LOOP_RADIUS.y * Math.sin(angle)),
    };
  });
  const prompt = loopToSamPrompt(loop, size);
  if (!prompt.ok) throw new Error('The bench loop is degenerate');
  const source = image.getContext('2d')?.getImageData(0, 0, size.width, size.height);
  if (!source) throw new Error('2D canvas context unavailable');

  let peakHeap = usedHeapBytes();
  const samples = await runProtocol(
    async () => {
      const target = encoderInputSize(size);
      const [tensor, preprocessMs] = await timed(() =>
        pixelsToEncoderTensor(resizedPixels(image, target.width, target.height)),
      );
      const [embedding, encoderMs] = await timed(() => runEncoder(encoder, tensor));
      // Everything from here is what one drawn loop costs the user.
      const clickStart = performance.now();
      const [mask, decoderMs] = await timed(() =>
        runDecoder(decoder, embedding, prompt.value, size),
      );
      const [result, vectorizeMs] = await timed(() =>
        buildResult(mask, prompt.value.points[0]!, source, encodePngDataUri),
      );
      if (result === null) throw new Error('The bench loop produced no cutout');
      assessMask({
        logits: mask.logits,
        width: mask.width,
        height: mask.height,
        predictedIou: mask.iou,
        loop,
        embedding: embedding.data as Float32Array,
      });
      const totalMs = performance.now() - clickStart;

      const heap = usedHeapBytes();
      if (heap !== null) peakHeap = Math.max(peakHeap ?? 0, heap);
      return { preprocessMs, encoderMs, decoderMs, vectorizeMs, totalMs };
    },
    (done, total) => {
      report(`Run ${String(done)} of ${String(total)}…`);
    },
  );

  return {
    schema: 1,
    protocol: { warmup: WARMUP_RUNS, measured: MEASURED_RUNS, image: size },
    device_class: (element('#device-class') as HTMLSelectElement).value,
    device_label: (element('#device-label') as HTMLInputElement).value,
    date: new Date().toISOString(),
    user_agent: navigator.userAgent,
    hardware_concurrency: navigator.hardwareConcurrency,
    execution_provider: 'wasm',
    wasm_threads: crossOriginIsolated ? (ort.env.wasm.numThreads ?? null) : 1,
    webgpu_available: 'gpu' in navigator,
    model_bytes: downloadedBytes,
    model_download_ms: downloadMs,
    model_download_attempts: downloadAttempts,
    session_creation_ms: sessionMs,
    peak_js_heap_bytes: peakHeap,
    samples,
  };
}

const runButton = element('#bench-run') as HTMLButtonElement;
const copyButton = element('#bench-copy') as HTMLButtonElement;
const output = element('#bench-output') as HTMLTextAreaElement;
const status = element('#bench-status');

runButton.addEventListener('click', () => {
  runButton.disabled = true;
  copyButton.disabled = true;
  output.value = '';
  bench((message) => {
    status.textContent = message;
  })
    .then((result) => {
      output.value = JSON.stringify(result, null, 1);
      copyButton.disabled = false;
      status.textContent = 'Done. Copy the JSON into eval/results/devices/.';
    })
    .catch((error: unknown) => {
      status.textContent = `Failed: ${error instanceof Error ? error.message : String(error)}`;
    })
    .finally(() => {
      runButton.disabled = false;
    });
});

copyButton.addEventListener('click', () => {
  // The clipboard API needs a secure context; selecting the text works everywhere.
  output.select();
  navigator.clipboard.writeText(output.value).then(
    () => {
      status.textContent = 'Copied.';
    },
    () => {
      status.textContent = 'Copy failed. The text is selected: copy it by hand.';
    },
  );
});
