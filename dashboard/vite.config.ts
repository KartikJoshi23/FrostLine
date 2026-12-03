import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // The read-only API (plan 7.1) and the live service (7.2) run locally; the browser never
    // calls TronGrid and never holds a key.
    proxy: { "/api": "http://127.0.0.1:8000", "/live": "http://127.0.0.1:8765" },
  },
  test: {
    environment: "node",
    // Vitest blanks CSS imports by default; the palette and wording checks read styles.css raw.
    css: { include: [/\?raw$/] },
    include: ["src/**/*.test.ts"],
  },
});
