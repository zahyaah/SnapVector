export interface PixelBuffer {
  readonly data: Uint8ClampedArray;
  readonly width: number;
  readonly height: number;
}

export interface RgbColor {
  readonly r: number;
  readonly g: number;
  readonly b: number;
}
