// Records docs/demo.gif from the production build, and logs every network request the
// session makes to eval/results/network.json (the evidence for the privacy section).
//
// Run: npm run build && node scripts/record-demo.mjs   (needs Chrome and ffmpeg)
//
// Demo photo: COCO val2017 000000566758, CC BY 2.0,
// http://farm9.staticflickr.com/8476/8369612010_fc2424973c_z.jpg
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chromium } from 'playwright';
import { preview } from 'vite';

const demo = JSON.parse(readFileSync(new URL('./demo-loop.json', import.meta.url)));
const work = mkdtempSync(join(tmpdir(), 'snapvector-demo-'));
const photo = join(work, 'photo.jpg');
writeFileSync(photo, Buffer.from(await (await fetch(demo.image)).arrayBuffer()));

const server = await preview({ preview: { port: 4188 }, logLevel: 'error' });
const origin = 'http://localhost:4188';
const size = { width: 1280, height: 800 };
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL ?? 'chrome' });
const context = await browser.newContext({ viewport: size, recordVideo: { dir: work, size } });
const requests = [];
context.on('request', (request) => {
  const url = new URL(request.url());
  if (!url.protocol.startsWith('http')) return;
  requests.push({
    method: request.method(),
    host: url.origin === origin ? 'same origin' : url.host,
    bodyBytes: request.postDataBuffer()?.length ?? 0,
  });
});

const recordingStart = Date.now();
const page = await context.newPage();
await page.goto(origin);
await page.waitForSelector('#model-status[data-tone="ready"]', { timeout: 300_000 });
const clipStart = (Date.now() - recordingStart) / 1000;
await page.waitForTimeout(600);
await page.setInputFiles('#file-input', photo);
await page.waitForFunction(
  () => document.querySelector('.inference-status')?.textContent?.startsWith('Ready'),
  null,
  { timeout: 120_000 },
);
await page.evaluate(() => document.querySelector('.workspace').scrollIntoView());
await page.waitForTimeout(500);

const box = await page.locator('.stage__canvas--overlay').boundingBox();
const at = ([x, y]) => [
  box.x + (x / demo.width) * box.width,
  box.y + (y / demo.height) * box.height,
];
await page.mouse.move(...at(demo.polygon[0]));
await page.mouse.down();
for (const point of [...demo.polygon.slice(1), demo.polygon[0]]) {
  await page.mouse.move(...at(point));
  await page.waitForTimeout(25);
}
await page.mouse.up();
await page.waitForSelector('.result-preview svg', { timeout: 60_000 });
await page.waitForTimeout(2500);
const clipEnd = (Date.now() - recordingStart) / 1000;

const video = page.video();
await context.close();
const videoPath = await video.path();
const gif = new URL('../docs/demo.gif', import.meta.url).pathname;
execFileSync('ffmpeg', [
  '-y',
  '-loglevel',
  'error',
  '-ss',
  String(clipStart),
  '-to',
  String(clipEnd),
  '-i',
  videoPath,
  '-vf',
  'fps=10,scale=900:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer',
  gif,
]);

const hosts = {};
for (const r of requests) hosts[r.host] = (hosts[r.host] ?? 0) + 1;
writeFileSync(
  new URL('../eval/results/network.json', import.meta.url),
  `${JSON.stringify(
    {
      browser: `Chrome ${browser.version()}`,
      session: 'load page, load models, open an image, draw a loop, get the SVG',
      requestsByHost: hosts,
      nonGetRequests: requests.filter((r) => r.method !== 'GET').length,
      requestBodyBytes: requests.reduce((sum, r) => sum + r.bodyBytes, 0),
    },
    null,
    1,
  )}\n`,
);
await browser.close();
await new Promise((resolve) => server.httpServer.close(resolve));
rmSync(work, { recursive: true, force: true });
console.log(hosts);
