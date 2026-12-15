// Port of tt_referee/detector.py prep() and decode(). Pure functions: no DOM, no ONNX.

export const IN_W = 512, IN_H = 288, FRAMES_IN = 3;
const PLANE = IN_W * IN_H;
// Python applies these to BGR channels as-is (BlurBall does the same), so B uses 0.485/0.229.
const MEAN = [0.485, 0.456, 0.406], STD = [0.229, 0.224, 0.225];

/** Write one 512x288 RGBA frame (canvas ImageData order) as BGR, /255, mean/std, CHW at slot k of 3. */
export function prepInto(out: Float32Array, k: number, rgba: Uint8ClampedArray | Uint8Array): void {
  const base = k * 3 * PLANE;
  for (let i = 0; i < PLANE; i++) {
    const p = i * 4;
    out[base + i] = (rgba[p + 2] / 255 - MEAN[0]) / STD[0]; // B
    out[base + PLANE + i] = (rgba[p + 1] / 255 - MEAN[1]) / STD[1]; // G
    out[base + 2 * PLANE + i] = (rgba[p] / 255 - MEAN[2]) / STD[2]; // R
  }
}

export type Ball = [number, number, number] | null; // (x, y, score) in video pixels

/**
 * Sigmoid, threshold, 8-connected components, keep the blob with the largest heatmap sum (as Python's
 * bincount/argmax does), heatmap-weighted centroid scaled to a w x h video.
 */
export function decode(logits: Float32Array, offset: number, h: number, w: number, threshold = 0.5): Ball {
  const hm = new Float32Array(PLANE);
  let any = false;
  for (let i = 0; i < PLANE; i++) {
    const v = 1 / (1 + Math.exp(-logits[offset + i]));
    if (v > threshold) { hm[i] = v; any = true; }
  }
  if (!any) return null;
  const seen = new Uint8Array(PLANE), stack: number[] = [];
  let best: [number, number, number] = [0, 0, -1]; // sum x*w, sum y*w, sum w
  for (let s = 0; s < PLANE; s++) {
    if (!hm[s] || seen[s]) continue;
    let sx = 0, sy = 0, sw = 0;
    seen[s] = 1;
    stack.push(s);
    while (stack.length) {
      const i = stack.pop()!, x = i % IN_W, y = (i - x) / IN_W, v = hm[i];
      sx += x * v; sy += y * v; sw += v;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const nx = x + dx, ny = y + dy, j = ny * IN_W + nx;
        if (nx >= 0 && nx < IN_W && ny >= 0 && ny < IN_H && hm[j] && !seen[j]) { seen[j] = 1; stack.push(j); }
      }
    }
    if (sw > best[2]) best = [sx, sy, sw]; // strict: ties keep the first blob in raster order, like argmax
  }
  const [sx, sy, sw] = best;
  return [(sx / sw) * w / IN_W, (sy / sw) * h / IN_H, sw];
}
