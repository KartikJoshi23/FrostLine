// The contrast check (e2e/contrast.check.ts; PK2, plan 7.3.3 and 7.3.6): the built dashboard
// with the WebGL backdrop on, motion on, and a busy stand-in feed. Headless, on the laptop's own
// GPU (software WebGL only where there is none: it is too slow for bloom at 1920x1080).

import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  testMatch: "contrast.check.ts",
  reporter: [["list"]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:5176",
    launchOptions: {
      // As in the screen tests: FROSTLINE_CHROMIUM=path\to\chrome.exe uses a Chromium already
      // on the laptop.
      executablePath: process.env.FROSTLINE_CHROMIUM || undefined,
      args: ["--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"],
    },
  },
  webServer: {
    command: "pnpm exec vite preview --host 127.0.0.1 --port 5176 --strictPort",
    url: "http://127.0.0.1:5176",
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
