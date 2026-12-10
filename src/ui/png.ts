import type { PixelBuffer } from '../lib/image/pixel-buffer.js';

/**
 * Encodes RGBA pixels as a `data:image/png;base64,...` URI via a throwaway canvas. PNG
 * (not JPEG) because the cut-out needs real transparency around the subject.
 */
export function encodePngDataUri(pixels: PixelBuffer): string {
  const canvas = document.createElement('canvas');
  canvas.width = pixels.width;
  canvas.height = pixels.height;
  const context = canvas.getContext('2d');
  if (context === null) throw new Error('2D canvas context unavailable');
  context.putImageData(
    new ImageData(new Uint8ClampedArray(pixels.data), pixels.width, pixels.height),
    0,
    0,
  );
  return canvas.toDataURL('image/png');
}
