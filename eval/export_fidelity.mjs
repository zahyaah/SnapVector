// Runs the app's real export code in headless Chrome on the browser models' masks.
// Records path count, node count, SVG size and rasterization IoU per export, both from
// the app's own rasterizer and from Chrome rendering the downloaded SVG.
import { readFileSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright';
import { createServer } from 'vite';

const jobs = JSON.parse(readFileSync(new URL('./cache/export_jobs.json', import.meta.url)));
const server = await createServer({ server: { port: 5199 }, logLevel: 'error' });
await server.listen();
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL ?? 'chrome',
  timeout: 300_000,
});
const page = await browser.newPage();
await page.goto('http://localhost:5199/');

const rows = [];
for (const job of jobs) {
  const row = await page.evaluate(
    async ({ image, mask, width, height, anchor }) => {
      const { buildResult } = await import('/src/lib/svg/pipeline.ts');
      const { encodePngDataUri } = await import('/src/ui/png.ts');
      const bytes = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));

      const bitmap = await createImageBitmap(new Blob([bytes(image)]));
      const canvas = new OffscreenCanvas(width, height);
      const context = canvas.getContext('2d');
      context.drawImage(bitmap, 0, 0);
      const pixels = context.getImageData(0, 0, width, height);
      const model = { data: bytes(mask), width, height };

      const start = performance.now();
      const result = buildResult(model, anchor, pixels, encodePngDataUri);
      const buildMs = performance.now() - start;
      if (result === null) return null;
      const metrics = result.measure();

      // Independent check: let the browser render the SVG, then read its alpha. The
      // crop offset is recovered the same way the pipeline chose it.
      const { postprocessMask } = await import('/src/lib/mask/postprocess.ts');
      const { fillHoles } = await import('/src/lib/mask/binary-mask.ts');
      const cleaned = postprocessMask(fillHoles(model, 64), anchor);
      let minX = width;
      let minY = height;
      cleaned.data.forEach((v, i) => {
        if (!v) return;
        minX = Math.min(minX, i % width);
        minY = Math.min(minY, Math.floor(i / width));
      });
      const url = URL.createObjectURL(new Blob([result.svg], { type: 'image/svg+xml' }));
      const rendered = new Image();
      rendered.src = url;
      await rendered.decode();
      URL.revokeObjectURL(url);
      const frame = new OffscreenCanvas(width, height).getContext('2d');
      frame.drawImage(rendered, minX - 2, minY - 2);
      const alpha = frame.getImageData(0, 0, width, height).data;
      let intersection = 0;
      let union = 0;
      for (let i = 0; i < model.data.length; i++) {
        const a = alpha[i * 4 + 3] >= 128;
        const b = model.data[i] === 1;
        if (a && b) intersection++;
        if (a || b) union++;
      }
      return { ...metrics, iouBrowserRender: union ? intersection / union : 1, buildMs };
    },
    {
      image: readFileSync(job.image).toString('base64'),
      mask: readFileSync(job.mask).toString('base64'),
      width: job.width,
      height: job.height,
      anchor: job.anchor,
    },
  );
  rows.push({ ann_id: job.ann_id, exported: row !== null, ...row });
}

const version = browser.version();
await browser.close();
await server.close();

const exported = rows.filter((r) => r.exported);
const quantile = (values, q) => {
  const sorted = [...values].sort((a, b) => a - b);
  const position = (sorted.length - 1) * q;
  const low = Math.floor(position);
  const high = Math.ceil(position);
  return sorted[low] + (sorted[high] - sorted[low]) * (position - low);
};
const summary = Object.fromEntries(
  ['pathCount', 'nodeCount', 'svgBytes', 'iouVsModelMask', 'iouVsCleanedMask', 'iouBrowserRender'].map(
    (key) => {
      const values = exported.map((r) => r[key]);
      return [
        key,
        {
          mean: values.reduce((a, b) => a + b, 0) / values.length,
          median: quantile(values, 0.5),
          p5: quantile(values, 0.05),
          p95: quantile(values, 0.95),
        },
      ];
    },
  ),
);
writeFileSync(
  new URL('./results/export_fidelity.json', import.meta.url),
  `${JSON.stringify({ browser: `Chrome ${version}`, masks: rows.length, exported: exported.length, summary, rows }, null, 1)}\n`,
);
console.log(`${exported.length}/${rows.length} exported`, summary);
