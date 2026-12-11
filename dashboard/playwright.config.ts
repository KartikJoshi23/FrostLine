// Screen tests (plan 7.3.6): every page and the console, console errors, the wording and
// never-frozen checks, and screenshots compared with each laptop's own baselines (kept out of git,
// since fonts and GPUs differ between laptops; the first run on a laptop writes them).

import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  expect: { toHaveScreenshot: { maxDiffPixelRatio: 0.01 } },
  updateSnapshots: "missing",
  snapshotPathTemplate: "{testDir}/__screenshots__/{testFileName}/{arg}{ext}",
  reporter: [["list"]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:5174",
    viewport: { width: 1600, height: 900 },
    reducedMotion: "reduce",
    launchOptions: {
      // A Chromium already on the laptop can stand in for the build this Playwright version
      // downloads: FROSTLINE_CHROMIUM=path\to\chrome.exe (no download needed).
      executablePath: process.env.FROSTLINE_CHROMIUM || undefined,
      // Software WebGL, so the WebGL scenes run on any laptop and in CI.
      args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
    },
  },
  webServer: {
    command: "pnpm exec vite --host 127.0.0.1 --port 5174 --strictPort",
    url: "http://127.0.0.1:5174",
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
