export interface SvgDocumentOptions {
  readonly width: number;
  readonly height: number;
  /** The outline the image is clipped to. */
  readonly pathData: string;
  /** The cut-out photo, as a `data:image/png;base64,...` URI. */
  readonly imageHref: string;
}

function assertInRange(value: number, min: number, max: number, label: string): void {
  if (!Number.isFinite(value) || value < min || value > max) {
    throw new Error(`buildSvgDocument: ${label} is out of range: ${String(value)}`);
  }
}

// Every path-data command this pipeline ever emits (path.ts) is built from digits,
// separators, and M/C/Z — so anything else appearing here, including the literal
// strings "NaN" or "Infinity" that a non-finite coordinate would print, means a
// non-finite value or foreign markup slipped through upstream and must not reach a
// downloaded file.
const SAFE_PATH_DATA_PATTERN = /^[MCZ0-9.,\s-]*$/;

function assertSafePathData(pathData: string): void {
  if (!SAFE_PATH_DATA_PATTERN.test(pathData)) {
    throw new Error(
      'buildSvgDocument: pathData contains characters outside the M/C/Z command set',
    );
  }
}

// base64 alphabet only: a data URI built from anything else (a quote, an angle bracket)
// could break out of the attribute it is written into.
const SAFE_IMAGE_HREF_PATTERN = /^data:image\/png;base64,[A-Za-z0-9+/]*={0,2}$/;

function assertSafeImageHref(imageHref: string): void {
  if (!SAFE_IMAGE_HREF_PATTERN.test(imageHref)) {
    throw new Error('buildSvgDocument: imageHref is not a base64 PNG data URI');
  }
}

/**
 * Assembles the final downloadable SVG document: a fixed template holding one embedded
 * PNG, clipped by one path. Nothing is interpolated as markup — only numbers, a
 * pre-validated path-data string and a pre-validated base64 PNG data URI — so there is
 * no room for scripts, event attributes, or external references. The data URI is
 * self-contained, so the file never fetches anything. `clip-rule="evenodd"` makes hole
 * subpaths (a donut, a mug handle) cut real holes regardless of winding (ADR-0005).
 */
export function buildSvgDocument(options: SvgDocumentOptions): string {
  const { width, height, pathData, imageHref } = options;

  assertInRange(width, 1, Number.MAX_SAFE_INTEGER, 'width');
  assertInRange(height, 1, Number.MAX_SAFE_INTEGER, 'height');
  assertSafePathData(pathData);
  assertSafeImageHref(imageHref);

  const w = String(width);
  const h = String(height);
  const body =
    pathData === ''
      ? ''
      : `<defs><clipPath id="cutout"><path d="${pathData}" clip-rule="evenodd"/></clipPath></defs>` +
        `<image href="${imageHref}" width="${w}" height="${h}" clip-path="url(#cutout)"/>`;

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}">${body}</svg>`;
}
