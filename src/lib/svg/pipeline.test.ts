import { describe, expect, it } from 'vitest';

import type { PixelBuffer } from '../image/pixel-buffer.js';
import { createBinaryMask, setPixel, type BinaryMask } from '../mask/binary-mask.js';
import { rasterizePathData } from './metrics.js';
import { buildResult } from './pipeline.js';

const FAKE_PNG = 'data:image/png;base64,QUJD';

function fillRect(mask: BinaryMask, x0: number, y0: number, x1: number, y1: number): void {
  for (let y = y0; y < y1; y++) {
    for (let x = x0; x < x1; x++) setPixel(mask, x, y, 1);
  }
}

/** A photo whose color encodes position, so a wrongly-copied pixel is detectable. */
function gradientImage(width: number, height: number): PixelBuffer {
  const data = new Uint8ClampedArray(width * height * 4);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      data.set([x * 4, y * 4, 77, 255], (y * width + x) * 4);
    }
  }
  return { data, width, height };
}

/** Runs the pipeline with a recording encoder, returning the SVG and what it was given. */
function run(mask: BinaryMask, anchor: { x: number; y: number }, image: PixelBuffer) {
  const encoded: PixelBuffer[] = [];
  const svg =
    buildResult(mask, anchor, image, (pixels) => {
      encoded.push(pixels);
      return FAKE_PNG;
    })?.svg ?? null;
  return { svg, encoded };
}

function pixelAt(buffer: PixelBuffer, x: number, y: number): number[] {
  const i = (y * buffer.width + x) * 4;
  return [...buffer.data.slice(i, i + 4)];
}

function countMoveCommands(svg: string): number {
  const match = /<path d="([^"]*)"/.exec(svg);
  return match ? (match[1]!.match(/M/g) ?? []).length : 0;
}

describe('buildResult: cuts the real photo out of the marked region', () => {
  it('embeds the cropped photo, clipped by one outline, sized to the subject plus padding', () => {
    const mask = createBinaryMask(40, 40);
    fillRect(mask, 10, 10, 30, 30);

    const { svg, encoded } = run(mask, { x: 20, y: 20 }, gradientImage(40, 40));

    expect(svg).not.toBeNull();
    expect(svg).toContain(`<image href="${FAKE_PNG}"`);
    expect(svg).toContain('clip-path="url(#cutout)"');
    expect(countMoveCommands(svg!)).toBe(1);
    // 20x20 subject plus 2px of padding on every side.
    expect(svg).toContain('viewBox="0 0 24 24"');
    expect(encoded).toHaveLength(1);
    expect([encoded[0]!.width, encoded[0]!.height]).toEqual([24, 24]);
  });

  it("copies the photo's own pixels, unchanged, for every pixel inside the mask", () => {
    const mask = createBinaryMask(40, 40);
    fillRect(mask, 10, 10, 30, 30);
    const image = gradientImage(40, 40);

    const { encoded } = run(mask, { x: 20, y: 20 }, image);
    const cut = encoded[0]!;

    // Crop origin is (10 - 2, 10 - 2) = (8, 8): cut(x, y) is photo(x + 8, y + 8). Sample
    // away from the square's corners, which the pipeline's smoothing deliberately rounds.
    for (const [x, y] of [
      [5, 5],
      [10, 10],
      [18, 18],
      [5, 18],
      [15, 8],
    ] as const) {
      expect(pixelAt(cut, x, y)).toEqual(pixelAt(image, x + 8, y + 8));
    }
  });

  it('makes everything outside the mask fully transparent, padding included', () => {
    const mask = createBinaryMask(40, 40);
    fillRect(mask, 10, 10, 30, 30);

    const { encoded } = run(mask, { x: 20, y: 20 }, gradientImage(40, 40));
    const cut = encoded[0]!;

    for (const [x, y] of [
      [0, 0],
      [1, 12],
      [23, 23],
      [12, 1],
    ] as const) {
      expect(pixelAt(cut, x, y)[3]).toBe(0);
    }
  });

  it('leaves a real hole transparent and traces it as a second subpath', () => {
    const mask = createBinaryMask(60, 60);
    fillRect(mask, 10, 10, 50, 50);
    for (let y = 20; y < 40; y++) {
      for (let x = 20; x < 40; x++) setPixel(mask, x, y, 0); // 400px hole
    }

    const { svg, encoded } = run(mask, { x: 15, y: 15 }, gradientImage(60, 60));

    expect(countMoveCommands(svg!)).toBe(2);
    // Crop origin is (8, 8); the hole center (30, 30) is (22, 22) in the cut-out.
    expect(pixelAt(encoded[0]!, 22, 22)[3]).toBe(0);
    expect(pixelAt(encoded[0]!, 4, 4)[3]).toBe(255);
  });

  it('fills a small speck hole instead of leaving a visible artifact', () => {
    const mask = createBinaryMask(40, 40);
    fillRect(mask, 5, 5, 35, 35);
    for (let y = 18; y < 23; y++) {
      for (let x = 18; x < 23; x++) setPixel(mask, x, y, 0); // 5x5 hole
    }

    const { svg, encoded } = run(mask, { x: 10, y: 10 }, gradientImage(40, 40));

    expect(countMoveCommands(svg!)).toBe(1);
    expect(pixelAt(encoded[0]!, 20 - 3, 20 - 3)[3]).toBe(255); // crop origin (3, 3)
  });

  it('ignores a disconnected blob far from the anchor: not cropped to, not copied', () => {
    const mask = createBinaryMask(60, 60);
    fillRect(mask, 10, 10, 30, 30);
    fillRect(mask, 45, 45, 55, 55);

    const { svg, encoded } = run(mask, { x: 15, y: 15 }, gradientImage(60, 60));

    expect(svg).toContain('viewBox="0 0 24 24"');
    expect(encoded[0]!.width).toBe(24);
  });

  it('returns null, and never encodes, when no foreground survives', () => {
    const { svg, encoded } = run(
      createBinaryMask(40, 40),
      { x: 20, y: 20 },
      gradientImage(40, 40),
    );

    expect(svg).toBeNull();
    expect(encoded).toHaveLength(0);
  });
});

describe('buildResult: export fidelity', () => {
  function disc(size: number, cx: number, cy: number, radius: number): BinaryMask {
    const mask = createBinaryMask(size, size);
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        if ((x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2) setPixel(mask, x, y, 1);
      }
    }
    return mask;
  }

  const measure = (mask: BinaryMask) =>
    buildResult(mask, { x: 60, y: 60 }, gradientImage(120, 120), () => FAKE_PNG)!.measure();

  it('rasterizes back to nearly the mask it was traced from', () => {
    expect(measure(disc(120, 60, 60, 40)).iouVsCleanedMask).toBeGreaterThan(0.98);
  });

  it('is not shifted by half a pixel from the mask', () => {
    // Curve fitting leaves a small per-shape wobble, so average the centroid error over
    // several radii. A missing pixel-centre offset shows up as about -0.4 px on average.
    const radii = [15, 25, 40, 50, 55];
    let errorX = 0;
    let errorY = 0;
    for (const radius of radii) {
      const mask = disc(120, 60, 60, radius);
      const { svg } = buildResult(mask, { x: 60, y: 60 }, gradientImage(120, 120), () => {
        return FAKE_PNG;
      })!;
      const size = Number(/viewBox="0 0 (\d+)/.exec(svg)![1]);
      const raster = rasterizePathData(/<path d="([^"]*)"/.exec(svg)![1]!, size, size);
      let sumX = 0;
      let sumY = 0;
      let count = 0;
      raster.data.forEach((value, index) => {
        if (value !== 1) return;
        sumX += index % size;
        sumY += Math.floor(index / size);
        count++;
      });
      // The crop is centred on the disc, so its centre pixel is (size - 1) / 2.
      errorX += sumX / count - (size - 1) / 2;
      errorY += sumY / count - (size - 1) / 2;
    }
    expect(Math.abs(errorX / radii.length)).toBeLessThan(0.25);
    expect(Math.abs(errorY / radii.length)).toBeLessThan(0.25);
  });

  it('reports where the crop sits in the source image', () => {
    const mask = createBinaryMask(120, 120);
    fillRect(mask, 20, 30, 60, 70);
    const result = buildResult(mask, { x: 40, y: 50 }, gradientImage(120, 120), () => FAKE_PNG);
    // The foreground starts at (20, 30); the crop adds 2 px of padding.
    expect(result?.origin).toEqual({ x: 18, y: 28 });
  });

  it('reports path count, node count and byte size', () => {
    const metrics = measure(disc(120, 60, 60, 40));
    expect(metrics.pathCount).toBe(1);
    expect(metrics.nodeCount).toBeGreaterThan(3);
    expect(metrics.svgBytes).toBeGreaterThan(100);
  });
});
