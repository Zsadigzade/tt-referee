// Browser inference: onnxruntime-web, WebGPU when the browser has an adapter, else wasm.
import * as ort from "onnxruntime-web";
import { decode, FRAMES_IN, IN_H, IN_W, prepInto, type Ball } from "./detect";

export interface Detector { provider: string; detect(frames: ImageData[], h: number, w: number): Promise<Ball[]> }

async function hasWebGpu(): Promise<boolean> {
  const gpu = (navigator as Navigator & { gpu?: { requestAdapter(): Promise<unknown> } }).gpu;
  return !!gpu && !!(await gpu.requestAdapter().catch(() => null));
}

export async function loadDetector(model: ArrayBuffer): Promise<Detector> {
  // Threads need cross-origin isolation (COOP/COEP headers, set in vite.config.ts).
  ort.env.wasm.numThreads = crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency || 1) : 1;
  let session: ort.InferenceSession | undefined, provider = "wasm";
  if (await hasWebGpu()) {
    try {
      session = await ort.InferenceSession.create(model, { executionProviders: ["webgpu"] });
      provider = "webgpu";
    } catch (e) {
      console.warn("WebGPU session failed, using wasm", e);
    }
  }
  session ??= await ort.InferenceSession.create(model, { executionProviders: ["wasm"] });
  if (provider === "wasm") provider = `wasm x${ort.env.wasm.numThreads}`;
  const input = new Float32Array(FRAMES_IN * 3 * IN_H * IN_W);
  return {
    provider,
    async detect(frames, h, w) {
      // Repeat the last frame to fill a triplet, as Detector.detect does.
      for (let k = 0; k < FRAMES_IN; k++) prepInto(input, k, frames[Math.min(k, frames.length - 1)].data);
      const out = await session!.run({ frames: new ort.Tensor("float32", input, [1, 9, IN_H, IN_W]) });
      const logits = out.logits.data as Float32Array;
      return frames.map((_, k) => decode(logits, k * IN_H * IN_W, h, w));
    },
  };
}
