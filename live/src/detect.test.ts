import { describe, expect, it } from "vitest";
import { decode, IN_H, IN_W, prepInto } from "./detect";

const PLANE = IN_W * IN_H;
const logit = (p: number) => Math.log(p / (1 - p));

function heatmap(blobs: [number, number, number][]): Float32Array {
  const a = new Float32Array(PLANE).fill(-10); // sigmoid ~ 0
  for (const [x, y, p] of blobs) a[y * IN_W + x] = logit(p);
  return a;
}

describe("decode", () => {
  it("returns null when nothing is above the threshold", () => {
    expect(decode(heatmap([[10, 10, 0.5]]), 0, 1080, 1920)).toBeNull(); // threshold is strict (>)
  });

  it("keeps the blob with the largest heatmap sum and scales its weighted centroid to video pixels", () => {
    // blob A: one pixel 0.99; blob B: two diagonal (8-connected) pixels 0.6 + 0.9 = 1.5 -> B wins
    const hm = heatmap([[100, 50, 0.99], [200, 100, 0.6], [201, 101, 0.9]]);
    const [x, y, s] = decode(hm, 0, 1080, 1920)!;
    expect(s).toBeCloseTo(1.5, 5);
    expect(x).toBeCloseTo(((200 * 0.6 + 201 * 0.9) / 1.5) * 1920 / IN_W, 3);
    expect(y).toBeCloseTo(((100 * 0.6 + 101 * 0.9) / 1.5) * 1080 / IN_H, 3);
  });

  it("reads the heatmap at an offset (frame k of the 3 outputs)", () => {
    const three = new Float32Array(3 * PLANE).fill(-10);
    three.set(heatmap([[256, 144, 0.9]]), 2 * PLANE);
    expect(decode(three, 0, 288, 512)).toBeNull();
    expect(decode(three, 2 * PLANE, 288, 512)!.slice(0, 2)).toEqual([256, 144]);
  });
});

describe("prepInto", () => {
  it("writes RGBA as BGR planes with ImageNet mean/std at the frame slot", () => {
    const rgba = new Uint8Array(PLANE * 4);
    rgba.set([255, 0, 51, 255]); // first pixel: R=255, G=0, B=51
    const out = new Float32Array(9 * PLANE);
    prepInto(out, 1, rgba);
    const at = (c: number) => out[(3 + c) * PLANE];
    expect(at(0)).toBeCloseTo((0.2 - 0.485) / 0.229, 5); // B plane first
    expect(at(1)).toBeCloseTo((0 - 0.456) / 0.224, 5);
    expect(at(2)).toBeCloseTo((1 - 0.406) / 0.225, 5);
    expect(out[0]).toBe(0); // slot 0 untouched
  });
});
