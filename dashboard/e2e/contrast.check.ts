// The backdrop never covers text (PK2; plan 7.3.3 and 7.3.6). Every story scene and the console,
// at 1920x1080 and 1366x768, with the WebGL backdrop on "high" (FROSTLINE_QUALITY=low or off for
// another preset), motion on, and a busy stand-in feed: 100 transfers and a new block every
// second, so the river is full and the block ring pulses. For each line of visible text the check
// makes all text transparent, takes frames over a few seconds, finds the brightest and the
// darkest point behind the line in any frame, and asks for WCAG 2.2's 4.5 to 1 against both.
// A point is the mean of 3x3 pixels, the background at the
// scale of a glyph stroke: the film grain's specks are single pixels and average away, while a
// particle of the river (4 px and more) or the block ring does not. A screenshot of each view,
// with its text and without, goes to test-results/contrast/ for a look. The data are stand-ins,
// as in the screen tests: no API, live service or key is needed.
//
//   pnpm contrast     builds the dashboard, then prints the worst line of each view and writes
//                     test-results/contrast/report.json

import { mkdirSync, writeFileSync } from "node:fs";
import { type Browser, expect, type Page, test } from "@playwright/test";
import { readPng } from "./png";

const NEED = 4.5;
const QUALITY = process.env.FROSTLINE_QUALITY ?? "high";
const SIZES: [number, number][] = [
  [1920, 1080],
  [1366, 768],
];
const VIEWS = [...Array.from({ length: 10 }, (_, i) => `scene ${i + 1}`), "console"];
const SETTLE_MS = 6_500; // scene 10's checks and verdict arrive over about 6 seconds
const FRAMES = 12;
const FRAME_GAP_MS = 250;
const OUT = "test-results/contrast";
const BADGE = "Recorded on 2 December 2026, 13:13 UTC";
const FROZEN = "TFrostLineTestWa11etAAAAAAAAAAAAAA";
const RELEASED = "TFrostLineTestWa11etBBBBBBBBBBBBBB";

type RGB = [number, number, number];
interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}
interface Line {
  text: string;
  box: Box;
  colour: [number, number, number, number]; // the text's paint, 0-255, with its opacity 0-1
}
interface Row {
  size: string;
  view: string;
  lines: number;
  worst: number | null;
  failing: { text: string; contrast: number; behind: RGB; box: Box }[];
}

/** One answer of the stand-in live service: the browser reconnects a second after each one. */
function streamPart(n: number): string {
  const at = Date.UTC(2026, 11, 2, 13, 13) + n * 1_000;
  const r = { recorded: true, badge: BADGE };
  const bands = { "under 10": 24, "10 to 1,000": 18, "1,000 to 100,000": 7, "100,000 and over": 1 };
  const messages: { kind: string }[] = [
    { kind: "health", at, mode: "recorded", ...r },
    { kind: "block", at, number: 80_000_001 + n, ...r },
    { kind: "transfers", at, count: 50, bands, ...r },
    { kind: "transfers", at: at + 500, count: 50, bands, ...r },
  ];
  if (n === 0) {
    messages.push(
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
      {
        kind: "freeze",
        at,
        wallet: FROZEN,
        tx: "ab".repeat(32),
        block: 80_000_021,
        lists: { status: "no lists yet" },
        ...r,
      },
      { kind: "release", at, wallet: RELEASED, tx: "cd".repeat(32), block: 80_000_041, ...r },
    );
  }
  const events = messages.map((m) => `event: ${m.kind}\ndata: ${JSON.stringify(m)}\n\n`);
  return `retry: 1000\n\n${events.join("")}`;
}

// The held-out check has no sample to show until it has run, so a made-up answer stands in for
// it here: scene 8's held-out table is measured too (PK6).
const band = (mid: number, lo: number, hi: number) => ({ mid, lo, hi });
const judged = (right: number, lo: number, hi: number, votes: number, early: number) => ({
  right: band(right, lo, hi),
  early: null,
  wrong: band(1000 - right, 1000 - hi, 1000 - lo),
  warningsJudged: 700,
  votes,
  caught: early * 2,
  caughtEarly: early,
});
const HELD_OUT = {
  first: "2026-11-01",
  last: "2026-12-04",
  days: 34,
  line: 0.9585,
  censusUtc: "2026-12-08T10:00:00+00:00",
  scoredUtc: "2026-12-08T12:00:00+00:00",
  heldOut: judged(40, 20, 60, 310, 7),
  test: judged(4.4, 2.48, 8.34, 3680, 17),
  openWarnings: 1100,
  rightSoFar: 9,
  pending: 1091,
};

function answer(url: string): unknown {
  const name = new URL(url).pathname.replace(/^\/api\/(results\/)?/, "");
  if (name === "held-out") return { ready: true, source: "made up", data: HELD_OUT };
  if (name === "trial")
    return {
      kind: "verdict pending",
      label: "so far",
      lists: [],
      daysWithoutList: [],
      funnel: null,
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

interface Viewer {
  page: Page;
  /** The stand-in feed's next answer is its first again, with the vote, freeze and release. */
  restart: () => void;
}

async function open(browser: Browser, [width, height]: [number, number]): Promise<Viewer> {
  const context = await browser.newContext({
    baseURL: test.info().project.use.baseURL,
    viewport: { width, height },
    deviceScaleFactor: 1,
    reducedMotion: "no-preference",
  });
  await context.addInitScript((quality) => {
    if (location.protocol === "http:") window.localStorage.setItem("frostline.quality", quality);
  }, QUALITY);
  let n = 0;
  await context.route("**/live/stream", (route) =>
    route.fulfill({
      status: 200,
      headers: { "content-type": "text/event-stream", "cache-control": "no-cache" },
      body: streamPart(n++),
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
  return {
    page: await context.newPage(),
    restart: () => {
      n = 0;
    },
  };
}

/** Every line of visible text: its paint, and its box in the viewport cut to the boxes that clip
 * it. As in the browser, an overflow box clips only what lies in its containing-block chain (a
 * fixed or an absolutely placed box escapes ancestors that are not its containing block), and the
 * body's and the root's overflow belong to the viewport. Story mode's layers are all fixed, so the
 * body around them is 0 px high: cutting to it would lose every line. */
function readLines(page: Page): Promise<Line[]> {
  return page.evaluate(() => {
    // What an ancestor must be to hold the box below it in its containing-block chain.
    type Need = "any" | "placed" | "fixed";
    const holdsFixed = (s: CSSStyleDeclaration) =>
      s.transform !== "none" ||
      s.perspective !== "none" ||
      s.filter !== "none" ||
      s.getPropertyValue("backdrop-filter") !== "none" ||
      /paint|layout|strict|content/.test(s.contain) ||
      /transform|perspective|filter/.test(s.willChange) ||
      s.getPropertyValue("container-type") !== "normal";
    const holds = (need: Need, s: CSSStyleDeclaration) =>
      need === "any" || holdsFixed(s) || (need === "placed" && s.position !== "static");
    const needOf = (s: CSSStyleDeclaration): Need =>
      s.position === "fixed" ? "fixed" : s.position === "absolute" ? "placed" : "any";
    const roots = new Set<Element>([document.body, document.documentElement]);
    const probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
    if (!probe) throw new Error("no 2D canvas");
    const paint = (css: string): [number, number, number, number] => {
      probe.clearRect(0, 0, 1, 1);
      probe.fillStyle = "rgb(0 0 0 / 0)";
      probe.fillStyle = css;
      probe.fillRect(0, 0, 1, 1);
      const [r = 0, g = 0, b = 0, a = 0] = probe.getImageData(0, 0, 1, 1).data;
      return [r, g, b, a / 255];
    };
    const cut = (a: Box, b: Box): Box | null => {
      const x = Math.max(a.x, b.x);
      const y = Math.max(a.y, b.y);
      const w = Math.min(a.x + a.w, b.x + b.w) - x;
      const h = Math.min(a.y + a.h, b.y + b.h) - y;
      return w > 0 && h > 0 ? { x, y, w, h } : null;
    };
    const boxOf = (r: DOMRect): Box => ({ x: r.left, y: r.top, w: r.width, h: r.height });
    const out: Line[] = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = (node.textContent ?? "").replace(/\s+/g, " ").trim();
      const el = node.parentElement;
      if (!text || !el || el.closest("[aria-hidden='true'], title, desc, style, script")) continue;
      const style = getComputedStyle(el);
      if (style.visibility !== "visible") continue;
      let opacity = 1;
      let view: Box | null = { x: 0, y: 0, w: window.innerWidth, h: window.innerHeight };
      let need: Need = "any"; // a text node lies in the flow of its parent
      for (let a: Element | null = el; a && view; a = a.parentElement) {
        const s = getComputedStyle(a);
        opacity *= Number(s.opacity); // opacity reaches every descendant, placed or not
        if (!holds(need, s)) continue;
        if (!roots.has(a) && (s.overflowX !== "visible" || s.overflowY !== "visible")) {
          view = cut(view, boxOf(a.getBoundingClientRect()));
        }
        need = needOf(s);
      }
      const svg = el instanceof SVGElement;
      const css = svg ? style.fill : style.color;
      if (!view || !css || css === "none" || css.startsWith("url(")) continue;
      const [r, g, b, a] = paint(css);
      const alpha = a * opacity * (svg ? Number(style.fillOpacity || 1) : 1);
      if (alpha < 0.05) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const rects = svg ? [el.getBoundingClientRect()] : [...range.getClientRects()];
      for (const rect of rects) {
        const box = cut(boxOf(rect), view);
        if (box && box.w >= 3 && box.h >= 3) {
          out.push({ text: text.slice(0, 70), box, colour: [r, g, b, alpha] });
        }
      }
    }
    return out;
  });
}

const LINEAR = Array.from({ length: 256 }, (_, i) => {
  const s = i / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
});
const lum = ([r, g, b]: RGB) =>
  0.2126 * (LINEAR[r] ?? 0) + 0.7152 * (LINEAR[g] ?? 0) + 0.0722 * (LINEAR[b] ?? 0);

/** The text's colour as drawn over this background pixel, then the WCAG ratio between them. */
function contrast([r, g, b, a]: Line["colour"], behind: RGB): number {
  const over = (c: number, d: number) => Math.round(a * c + (1 - a) * d);
  const text: RGB = [over(r, behind[0]), over(g, behind[1]), over(b, behind[2])];
  const [hi, lo] = [lum(text), lum(behind)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

/** Each channel of a frame averaged over the 3x3 pixels around each pixel (fewer at the edges),
 * rounded: the background at the scale of a glyph stroke. */
function smooth(file: Buffer): { width: number; height: number; rgb: Uint8Array } {
  const { width, height, channels, data } = readPng(file);
  const rgb = new Uint8Array(width * height * 3);
  const w1 = width + 1;
  const sums = new Float64Array(w1 * (height + 1)); // summed-area table of one channel
  for (let c = 0; c < 3; c++) {
    for (let y = 0; y < height; y++) {
      let row = 0;
      for (let x = 0; x < width; x++) {
        row += data[(y * width + x) * channels + c] ?? 0;
        sums[(y + 1) * w1 + x + 1] = (sums[y * w1 + x + 1] ?? 0) + row;
      }
    }
    for (let y = 0; y < height; y++) {
      const y0 = Math.max(0, y - 1);
      const y1 = Math.min(height, y + 2);
      for (let x = 0; x < width; x++) {
        const x0 = Math.max(0, x - 1);
        const x1 = Math.min(width, x + 2);
        const total =
          (sums[y1 * w1 + x1] ?? 0) -
          (sums[y0 * w1 + x1] ?? 0) -
          (sums[y1 * w1 + x0] ?? 0) +
          (sums[y0 * w1 + x0] ?? 0);
        rgb[(y * width + x) * 3 + c] = Math.round(total / ((x1 - x0) * (y1 - y0)));
      }
    }
  }
  return { width, height, rgb };
}

/** The brightest and the darkest point behind each line, over all frames (1 px in from the edge,
 * so a neighbour's edge does not count). */
function extremes(frames: Buffer[], lines: Line[]): { hi: RGB; lo: RGB }[] {
  const found = lines.map(() => ({ hi: [0, 0, 0] as RGB, hiL: -1, lo: [0, 0, 0] as RGB, loL: 2 }));
  for (const file of frames) {
    const { width, height, rgb } = smooth(file);
    for (const [i, { box }] of lines.entries()) {
      const f = found[i];
      if (!f) continue;
      const x0 = Math.max(0, Math.ceil(box.x + 1));
      const x1 = Math.min(width, Math.floor(box.x + box.w - 1));
      const y0 = Math.max(0, Math.ceil(box.y + 1));
      const y1 = Math.min(height, Math.floor(box.y + box.h - 1));
      for (let y = y0; y < y1; y++) {
        for (let x = x0; x < x1; x++) {
          const at = (y * width + x) * 3;
          const px: RGB = [rgb[at] ?? 0, rgb[at + 1] ?? 0, rgb[at + 2] ?? 0];
          const l = lum(px);
          if (l > f.hiL) Object.assign(f, { hi: px, hiL: l });
          if (l < f.loL) Object.assign(f, { lo: px, loL: l });
        }
      }
    }
  }
  return found.map(({ hi, lo }) => ({ hi, lo }));
}

const HIDE_TEXT = `*, *::before, *::after {
  color: transparent !important;
  -webkit-text-fill-color: transparent !important;
  caret-color: transparent !important;
}
svg text, svg tspan { fill: transparent !important; stroke: transparent !important; }`;

async function measure(viewer: Viewer, size: string, view: string): Promise<Row> {
  const { page } = viewer;
  await page.goto("about:blank"); // the last view's feed stops before the next one starts
  viewer.restart();
  await page.goto(view === "console" ? "/console" : `/?scene=${view.split(" ")[1]}`);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(SETTLE_MS);
  const name = `${size}-${view.replace(" ", "-")}`;
  await page.screenshot({ path: `${OUT}/${name}.png` });
  const lines = await readLines(page);
  await page.addStyleTag({ content: HIDE_TEXT });
  const frames: Buffer[] = [];
  for (let k = 0; k < FRAMES; k++) {
    frames.push(await page.screenshot());
    await page.waitForTimeout(FRAME_GAP_MS);
  }
  if (frames[0]) writeFileSync(`${OUT}/${name}-backdrop.png`, frames[0]); // what lies behind the text
  const behind = extremes(frames, lines);
  const scored = lines.map((line, i) => {
    const e = behind[i] ?? { hi: [0, 0, 0] as RGB, lo: [0, 0, 0] as RGB };
    const vsHi = contrast(line.colour, e.hi);
    const vsLo = contrast(line.colour, e.lo);
    return vsHi <= vsLo
      ? { text: line.text, contrast: vsHi, behind: e.hi, box: line.box }
      : { text: line.text, contrast: vsLo, behind: e.lo, box: line.box };
  });
  const round = (b: Box): Box => ({
    x: Math.round(b.x),
    y: Math.round(b.y),
    w: Math.round(b.w),
    h: Math.round(b.h),
  });
  return {
    size,
    view,
    lines: lines.length,
    worst: scored.length ? Math.min(...scored.map((s) => s.contrast)) : null,
    failing: scored
      .filter((s) => s.contrast < NEED)
      .sort((a, b) => a.contrast - b.contrast)
      .map((s) => ({ ...s, contrast: Math.round(s.contrast * 100) / 100, box: round(s.box) })),
  };
}

test("text keeps 4.5 to 1 over the brightest frames of the backdrop", async ({ browser }) => {
  test.setTimeout(30 * 60_000);
  expect(["high", "low", "off"], "FROSTLINE_QUALITY").toContain(QUALITY);
  mkdirSync(OUT, { recursive: true });
  const rows: Row[] = [];
  let gpu = "unknown";
  const line = (r: Row) =>
    `${r.size.padEnd(9)} ${r.view.padEnd(9)} ${String(r.lines).padStart(4)} lines, ` +
    `worst ${r.worst === null ? "-" : r.worst.toFixed(2)}, ${r.failing.length} below` +
    (r.failing[0] ? `: "${r.failing[0].text}" ${r.failing[0].contrast}` : "");
  for (const [width, height] of SIZES) {
    const size = `${width}x${height}`;
    const viewer = await open(browser, [width, height]);
    gpu = await viewer.page.evaluate(() => {
      const gl = document.createElement("canvas").getContext("webgl");
      const info = gl?.getExtension("WEBGL_debug_renderer_info");
      return info ? String(gl?.getParameter(info.UNMASKED_RENDERER_WEBGL)) : "no WebGL";
    });
    for (const view of VIEWS) {
      const row = await measure(viewer, size, view);
      rows.push(row);
      console.log(line(row));
    }
    await viewer.page.context().close();
  }
  const lines = [
    `Text contrast over the backdrop's brightest frames (${FRAMES} frames a view, quality ` +
      `"${QUALITY}"), need ${NEED} to 1`,
    `GPU: ${gpu}`,
    ...rows.map(line),
  ];
  console.log(`\n${lines.join("\n")}\n`);
  writeFileSync(
    `${OUT}/report.json`,
    `${JSON.stringify({ need: NEED, quality: QUALITY, gpu, rows }, null, 1)}\n`,
  );
  expect(rows.flatMap((r) => r.failing.map((f) => `${r.size} ${r.view}: ${f.text}`))).toEqual([]);
});
