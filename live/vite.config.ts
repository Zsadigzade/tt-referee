import { defineConfig } from "vitest/config";

// COOP/COEP make the page cross-origin isolated, which onnxruntime-web needs for multi-threaded wasm.
const headers = { "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp" };

export default defineConfig({
  server: { headers },
  preview: { headers },
  optimizeDeps: { exclude: ["onnxruntime-web"] }, // keep its .wasm/.mjs next to the module
  // Its worker threads load the file that holds it; in one bundle with the page they would run the page's code and hang.
  build: { rolldownOptions: { output: { codeSplitting: { groups: [{ name: "ort", test: /onnxruntime-web/ }] } } } },
  test: { include: ["src/**/*.test.ts"] },
});
