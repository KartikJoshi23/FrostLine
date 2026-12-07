// The frame-rate check of plan 7.3 and 9.6: the built dashboard at the projector's resolution
// (1920x1080, or FROSTLINE_FPS_SIZE such as 1280x800), on the laptop's own GPU, through the talk:
// story scenes 1 to 10 moved with Page Down, then the console, at each graphics quality. The
// target is 60 frames a second on the team laptops (7.3); a view passes at 55 or more, the margin
// a 60 Hz screen's timing needs. The data are stand-ins like the screen tests' (no result ready,
// a short made-up recording), so the check needs no API, live service or key.
//
//   pnpm fps     builds the dashboard, then prints a table and writes test-results/fps.json

import { mkdirSync, writeFileSync } from "node:fs";
import { type Browser, expect, type Page, test } from "@playwright/test";
import { QUALITIES, type Quality } from "../src/store/view";

const TARGET = 55;
const SETTLE_MS = 2_000;
const MEASURE_MS = 4_000;
const [WIDTH = 1920, HEIGHT = 1080] = (process.env.FROSTLINE_FPS_SIZE ?? "1920x1080")
  .split("x")
  .map(Number);
const BADGE = "Recorded on 2 December 2026, 13:13 UTC";

interface Row {
  quality: Quality;
  view: string;
  fps: number;
  slowFrameMs: number; // the 95th percentile of frame times: the slowest 5% take this or longer
}

function stream(): string {
  const at = Date.UTC(2026, 11, 2, 13, 13);
  const r = { recorded: true, badge: BADGE };
  const bands = { "under 10": 20, "10 to 1,000": 15, "1,000 to 100,000": 6, "100,000 and over": 1 };
  const messages = [
    { kind: "health", at, mode: "recorded", ...r },
    { kind: "block", at, number: 80_000_001, ...r },
    ...Array.from({ length: 30 }, (_, i) => ({
      kind: "transfers",
      at: at + i * 1_000,
      count: 42,
      bands,
      ...r,
    })),
    {
      kind: "vote",
      at,
      stage: "proposed",
      proposal: "901",
      action: "freeze",
      target: "T…AAAA",
      block: 80_000_001,
      ...r,
    },
  ];
  const events = messages.map((m) => `event: ${m.kind}\ndata: ${JSON.stringify(m)}\n\n`).join("");
  return `retry: 600000\n\n${events}`;
}

function answer(url: string): unknown {
  const name = new URL(url).pathname.replace(/^\/api\/(results\/)?/, "");
  if (name === "trial")
    return {
      kind: "verdict pending",
      label: "so far",
      lists: [],
      daysWithoutList: [],
      funnel: null,
      heldOut: null,
      reveals: [],
    };
  if (name === "health")
    return {
      lock: { recorded: false, sha256: null },
      keptModel: null,
      dataChecks: [],
      lastBigQueryRun: null,
      tronGridCallsToday: null,
    };
  return { ready: false, source: null, data: null };
}

async function open(browser: Browser, quality: Quality): Promise<Page> {
  const context = await browser.newContext({
    baseURL: test.info().project.use.baseURL,
    viewport: { width: WIDTH, height: HEIGHT },
    deviceScaleFactor: 1,
    reducedMotion: "no-preference",
  });
  await context.addInitScript((q) => window.localStorage.setItem("frostline.quality", q), quality);
  await context.route("**/live/stream", (route) =>
    route.fulfill({
      status: 200,
      headers: { "content-type": "text/event-stream", "cache-control": "no-cache" },
      body: stream(),
    }),
  );
  await context.route(
    (url) => url.pathname.startsWith("/api/"),
    (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(answer(route.request().url())),
      }),
  );
  return context.newPage();
}

/** Frames drawn over MEASURE_MS, and the 95th percentile of their frame times. */
async function measure(page: Page): Promise<{ fps: number; slowFrameMs: number }> {
  return page.evaluate(
    (ms) =>
      new Promise<{ fps: number; slowFrameMs: number }>((resolve) => {
        const gaps: number[] = [];
        let start = 0;
        let last = 0;
        const tick = (now: number) => {
          if (start === 0) start = now;
          else gaps.push(now - last);
          last = now;
          if (now - start < ms) {
            requestAnimationFrame(tick);
            return;
          }
          gaps.sort((a, b) => a - b);
          resolve({
            fps: gaps.length / ((now - start) / 1_000),
            slowFrameMs: gaps[Math.floor(gaps.length * 0.95)] ?? 0,
          });
        };
        requestAnimationFrame(tick);
      }),
    MEASURE_MS,
  );
}

test("the dashboard holds the frame-rate target at the projector's resolution", async ({
  browser,
}) => {
  test.setTimeout(20 * 60_000);
  const rows: Row[] = [];
  let gpu = "unknown";
  let screen = 0;
  for (const quality of QUALITIES) {
    const page = await open(browser, quality);
    if (quality === QUALITIES[0]) {
      await page.goto("about:blank");
      screen = (await measure(page)).fps; // what the screen allows with nothing drawn
      gpu = await page.evaluate(() => {
        const gl = document.createElement("canvas").getContext("webgl");
        const info = gl?.getExtension("WEBGL_debug_renderer_info");
        return info ? String(gl?.getParameter(info.UNMASKED_RENDERER_WEBGL)) : "no WebGL";
      });
    }
    await page.goto("/?scene=1");
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(SETTLE_MS);
    rows.push({ quality, view: "scene 1", ...(await measure(page)) });
    for (let n = 2; n <= 10; n++) {
      await page.keyboard.press("PageDown");
      await expect(page).toHaveURL(new RegExp(String.raw`scene=${n}(?!\d)`));
      rows.push({ quality, view: `scene ${n}`, ...(await measure(page)) }); // the move included
    }
    await page.goto("/console");
    await page.waitForTimeout(SETTLE_MS);
    rows.push({ quality, view: "console", ...(await measure(page)) });
    await page.context().close();
  }

  const holds = QUALITIES.find((q) =>
    rows.filter((r) => r.quality === q).every((r) => r.fps >= TARGET),
  );
  const lines = [
    `Frame rate at ${WIDTH}x${HEIGHT}, ${MEASURE_MS / 1_000} s a view, target ${TARGET}`,
    `GPU: ${gpu}; the screen allows ${screen.toFixed(0)} frames a second`,
    ...rows.map(
      (r) =>
        `${r.quality.padEnd(5)} ${r.view.padEnd(9)} ${r.fps.toFixed(1).padStart(6)} a second, ` +
        `slowest 5%: ${r.slowFrameMs.toFixed(1)} ms`,
    ),
    holds
      ? `Use "${holds}": every view holds ${TARGET} frames a second or more`
      : "No quality setting holds the target in every view",
  ];
  console.log(`\n${lines.join("\n")}\n`);
  mkdirSync("test-results", { recursive: true });
  writeFileSync(
    "test-results/fps.json",
    `${JSON.stringify({ size: `${WIDTH}x${HEIGHT}`, gpu, screen, target: TARGET, holds, rows }, null, 1)}\n`,
  );
  expect(holds, "a quality setting that holds the target in every view").toBeDefined();
});
