import { describe, expect, it } from 'vitest';

import { buildSvgDocument } from './document.js';

const IMG = 'data:image/png;base64,iVBORw0KGgo=';
const opts = (over: Partial<Parameters<typeof buildSvgDocument>[0]> = {}) => ({
  width: 10,
  height: 10,
  pathData: 'M0,0C1,1 2,2 3,3Z',
  imageHref: IMG,
  ...over,
});

describe('buildSvgDocument: well-formed output', () => {
  it('emits a root <svg> with a matching viewBox and width/height', () => {
    const svg = buildSvgDocument(opts({ width: 200, height: 100 }));
    expect(svg).toContain('viewBox="0 0 200 100"');
    expect(svg).toContain('width="200"');
    expect(svg).toContain('height="100"');
    expect(svg.startsWith('<svg')).toBe(true);
    expect(svg.trim().endsWith('</svg>')).toBe(true);
  });

  it('declares the SVG namespace', () => {
    expect(buildSvgDocument(opts())).toContain('xmlns="http://www.w3.org/2000/svg"');
  });

  it('embeds the photo as an <image> clipped by the outline path', () => {
    const svg = buildSvgDocument(opts());
    expect(svg).toContain(`<image href="${IMG}"`);
    expect(svg).toContain('clip-path="url(#cutout)"');
    expect(svg).toContain('<clipPath id="cutout"><path d="M0,0C1,1 2,2 3,3Z"');
  });

  it('clips with evenodd so hole subpaths cut real holes', () => {
    expect(buildSvgDocument(opts())).toContain('clip-rule="evenodd"');
  });

  it('emits an empty document body when there is no outline', () => {
    const svg = buildSvgDocument(opts({ pathData: '' }));
    expect(svg).not.toContain('<image');
    expect(svg).not.toContain('<clipPath');
  });
});

describe('buildSvgDocument: contains nothing but the fixed template (safe by construction)', () => {
  it('never contains a <script> tag or an event-handler attribute', () => {
    const svg = buildSvgDocument(opts());
    expect(svg).not.toMatch(/<script/i);
    expect(svg).not.toMatch(/\son[a-z]+\s*=/i);
  });

  it('references no external resource: the only href is the embedded data URI', () => {
    const svg = buildSvgDocument(opts());
    const hrefs = svg.match(/href="[^"]*"/g) ?? [];
    expect(hrefs).toEqual([`href="${IMG}"`]);
    // The SVG namespace is an identifier, not a fetch; nothing else may name a URL.
    expect(svg.replace('xmlns="http://www.w3.org/2000/svg"', '')).not.toMatch(/https?:/i);
  });
});

describe('buildSvgDocument: input validation', () => {
  it('rejects non-finite width or height rather than emitting NaN/Infinity', () => {
    expect(() => buildSvgDocument(opts({ width: NaN }))).toThrow();
    expect(() => buildSvgDocument(opts({ height: Infinity }))).toThrow();
  });

  it('rejects zero or negative dimensions', () => {
    expect(() => buildSvgDocument(opts({ width: 0 }))).toThrow();
    expect(() => buildSvgDocument(opts({ height: -5 }))).toThrow();
  });

  it('rejects path data that is not a well-formed sequence of M/C/Z drawing commands', () => {
    expect(() => buildSvgDocument(opts({ pathData: 'MNaN,0Z' }))).toThrow();
    expect(() => buildSvgDocument(opts({ pathData: 'M0,Infinity Z' }))).toThrow();
    expect(() =>
      buildSvgDocument(opts({ pathData: 'M0,0Z<script>alert(1)</script>' })),
    ).toThrow();
  });

  it('rejects an image href that is not a base64 PNG data URI', () => {
    for (const imageHref of [
      'https://example.com/a.png',
      'data:image/svg+xml;base64,AAAA',
      'data:image/png;base64,AAAA" onload="alert(1)',
      'data:image/png;base64,AA"AA',
      'javascript:alert(1)',
      '',
    ]) {
      expect(() => buildSvgDocument(opts({ imageHref }))).toThrow();
    }
  });

  it('accepts multi-line-free base64 with padding', () => {
    expect(() =>
      buildSvgDocument(opts({ imageHref: 'data:image/png;base64,QUJD' })),
    ).not.toThrow();
    expect(() =>
      buildSvgDocument(opts({ imageHref: 'data:image/png;base64,QUI=' })),
    ).not.toThrow();
  });
});
