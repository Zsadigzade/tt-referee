import { defineConfig } from "vitest/config";

// COOP/COEP make the page cross-origin isolated, which onnxruntime-web needs for multi-threaded wasm.
const headers = { "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp" };

export default defineConfig({
  server: { headers },
  preview: { headers },
  optimizeDeps: { exclude: ["onnxruntime-web"] }, // keep its .wasm/.mjs next to the module
  test: { include: ["src/**/*.test.ts"] },
});
