// The frame-rate check (e2e/fps.check.ts; plan 7.3 and 9.6): the built dashboard in a visible
// window on the laptop's own GPU. Unlike the screen tests, no software WebGL and no reduced motion.

import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  testMatch: "fps.check.ts",
  reporter: [["list"]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:5175",
    headless: false,
    launchOptions: {
      // As in the screen tests: FROSTLINE_CHROMIUM=path\to\chrome.exe uses a Chromium already
      // on the laptop.
      executablePath: process.env.FROSTLINE_CHROMIUM || undefined,
      args: ["--ignore-gpu-blocklist"],
    },
  },
  webServer: {
    command: "pnpm exec vite preview --host 127.0.0.1 --port 5175 --strictPort",
    url: "http://127.0.0.1:5175",
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
