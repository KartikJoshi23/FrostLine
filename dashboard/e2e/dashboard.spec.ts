// The dashboard's screen tests (plan 7.3.5, 7.3.6). A stand-in for the live service answers
// /live/stream with made-up recorded messages; the two full addresses in them are made up and
// belong to wallets the messages say Tether froze, so the page may show them and nothing else.
// A stand-in for the read-only API (P9) answers /api/ as it does before the Test has run (no
// result ready), or with made-up results that hold no address but the frozen one.

import { expect, type Page, test } from "@playwright/test";
import { VERDICTS } from "../src/data/facts";
import { bannedWords, neverFrozen } from "../src/lib/checks";

const FROZEN = "TFrostLineTestWa11etAAAAAAAAAAAAAA";
const RELEASED = "TFrostLineTestWa11etBBBBBBBBBBBBBB";
const BADGE = "Recorded on 2 December 2026, 13:13 UTC";
const STANDARD = "A freeze is an issuer decision.";
const SAMPLE = "Sample data — not results";
/** The pages with sample data until the Test has run: How early (on Timing), the honest count,
 * Fair and clear and Can it be tricked? (on Robustness), and the evidence view (on Trial). */
const SAMPLE_PAGES = [2, 3, 4, 5];

interface PageSpec {
  path: string;
  name: string; // in the nav bar
  title: string;
  views: string[]; // on a page of two views, each one's heading
}

/** The pages in the nav bar's order (PK8, 10 December). */
const PAGES: PageSpec[] = [
  { path: "/", name: "Live", title: "Live on TRON", views: ["TRON, right now", "Freeze watch"] },
  {
    path: "/timing",
    name: "Timing",
    title: "Before the vote",
    views: ["The vote window", "How early: the frost line"],
  },
  { path: "/accuracy", name: "Accuracy", title: "The honest count", views: [] },
  {
    path: "/robustness",
    name: "Robustness",
    title: "Does it hold up?",
    views: ["Fair and clear", "Can it be tricked?"],
  },
  {
    path: "/trial",
    name: "Trial",
    title: "The live trial",
    views: ["Sealed and live", "Evidence view"],
  },
  { path: "/verdict", name: "Verdict", title: "The verdict", views: [] },
];

/** Page n (1 to 6) of the nav bar. */
const pageOf = (n: number): PageSpec => PAGES[n - 1] ?? (PAGES[0] as PageSpec);

const title = (page: Page, n: number) =>
  page.getByRole("heading", { level: 1, name: pageOf(n).title, exact: true });

const view = (page: Page, name: string) =>
  page.getByRole("heading", { level: 2, name, exact: true });

const nav = (page: Page) => page.getByRole("navigation", { name: "Pages" });

function stream(): string {
  const at = Date.UTC(2026, 11, 2, 13, 13);
  const r = { recorded: true, badge: BADGE };
  const messages = [
    { kind: "health", at, mode: "recorded", ...r },
    { kind: "block", at, number: 80_000_001, ...r },
    {
      kind: "transfers",
      at,
      count: 42,
      bands: { "under 10": 20, "10 to 1,000": 15, "1,000 to 100,000": 6, "100,000 and over": 1 },
      ...r,
    },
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
      at: at + 60_000,
      wallet: FROZEN,
      tx: "ab".repeat(32),
      block: 80_000_021,
      lists: { status: "no lists yet" },
      ...r,
    },
    {
      kind: "release",
      at: at + 120_000,
      wallet: RELEASED,
      tx: "cd".repeat(32),
      block: 80_000_041,
      ...r,
    },
  ];
  const events = messages.map((m) => `event: ${m.kind}\ndata: ${JSON.stringify(m)}\n\n`).join("");
  return `retry: 600000\n\n${events}`;
}

type Results = Record<string, unknown>;

const NOT_READY = { ready: false, source: null, data: null };
const NO_TRIAL = {
  kind: "verdict pending",
  label: "so far",
  lists: [],
  daysWithoutList: [],
  funnel: null,
  reveals: [],
};
const NO_HEALTH = {
  lock: { recorded: false, sha256: null },
  keptModel: null,
  dataChecks: [],
  lastBigQueryRun: null,
  tronGridCallsToday: null,
};

const band = (mid: number, lo: number | null = null, hi: number | null = null) => ({ mid, lo, hi });
const MOMENTS = ["90d", "60d", "30d", "14d", "7d", "3d", "1d", "1h"];
const ORIGINS = ["OFAC", "other list", "none of the four lists"];
const ROOT = "ab".repeat(32);

const days91 = (f: (d: number) => number | null) => Array.from({ length: 91 }, (_, d) => f(d));

/** Made-up results in the API's shapes, with the gaps a real result may have. */
const MADE_UP: Results = {
  "lead-times": MOMENTS.map((moment, i) => ({
    moment,
    label: moment,
    model: band(0.6 + i * 0.03, 0.55 + i * 0.03, 0.65 + i * 0.03),
    single: band(0.58 + i * 0.01),
    checklist: i % 2 ? band(0.55 + i * 0.02) : null,
  })),
  replay: {
    line: 0.9,
    days: 90,
    points: [
      { id: "p0", later: true, x: 0.2, path: days91((d) => (d < 30 ? 0.95 : 0.4)) },
      { id: "p1", later: true, x: 0.5, path: days91((d) => (d < 10 ? 0.92 : null)) },
      { id: "p2", later: true, x: 0.8, path: days91(() => 0.3) },
      { id: "p3", later: false, x: 0.35, path: days91(() => 0.1) },
      { id: "p4", later: false, x: 0.65, path: days91((d) => (d % 2 ? 0.2 : null)) },
    ],
  },
  "honest-counts": { "1000": { right: band(37), early: null, wrong: band(963) } },
  sets: [
    { key: "A", name: "Set A: population", auroc: band(0.88) },
    { key: "B", name: "Set B: look-alike", auroc: band(0.7, 0.66, 0.74) },
  ],
  "type-grid": {
    types: ORIGINS,
    grid: [
      [0.8, 0.6, null],
      [0.6, 0.75, 0.6],
      [0.55, 0.6, 0.7],
    ],
  },
  "star-map": Array.from({ length: 32 }, (_, i) => ({
    id: `p${i}`,
    type: i % 4 === 3 ? null : (ORIGINS[i % 4] ?? null),
    x: (i % 8) / 7,
    y: Math.floor(i / 8) / 3,
  })),
  framing: {
    framed: {
      Full: [0.02, 0.1, 0.3, null, 0.8],
      Clean: [0, 0, 0.05, 0.2, 0.5],
      "Owner-only": [0, 0, 0, 0.01, 0.02],
    },
    medianCost: { Full: 150, Clean: 3000, "Owner-only": null },
    meter: {
      Full: [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.97],
      Clean: [0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2],
      "Owner-only": [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
    },
    lines: { Full: 0.95, Clean: 0.9, "Owner-only": 0.8 },
  },
  verdict: {
    checks: [
      { n: 1, name: "Real", passed: true },
      { n: 2, name: "Better", passed: false },
      { n: 3, name: "Useful", passed: null },
      { n: 4, name: "Strong", passed: null },
    ],
    sentence: VERDICTS[2].sentence,
    failed: ["Better"],
    note: null,
  },
  "held-out": {
    first: "2026-11-01",
    last: "2026-12-04",
    days: 34,
    line: 0.9585,
    censusUtc: "2026-12-08T10:00:00+00:00",
    scoredUtc: "2026-12-08T12:00:00+00:00",
    heldOut: {
      right: band(40, 20, 60),
      early: band(25, 10, 40),
      wrong: band(960, 940, 980),
      warningsJudged: 700,
      votes: 310,
      caught: 12,
      caughtEarly: 7,
    },
    test: {
      right: band(4.4, 2.48, 8.34),
      early: band(1.5, 0.61, 3.27),
      wrong: band(995.6, 991.66, 997.52),
      warningsJudged: 128,
      votes: 3680,
      caught: 50,
      caughtEarly: 17,
    },
    openWarnings: 1100,
    rightSoFar: 9,
    pending: 1091,
  },
  evidence: {
    wallet: FROZEN,
    start: -180,
    nodes: [
      { id: "n0", role: "centre", label: "Frozen wallet", frozenDay: 0, x: 0, y: 0 },
      { id: "n1", role: "frozen", label: "Frozen counterparty", frozenDay: -40, x: 0.5, y: 0 },
      { id: "n2", role: "counterparty", label: "Counterparty", frozenDay: null, x: -0.5, y: 0 },
    ],
    edges: [
      { id: "e1", source: "n0", target: "n1", firstDay: -120 },
      { id: "e2", source: "n0", target: "n2", firstDay: -30 },
    ],
    note: {
      text: "A public vote to freeze this wallet started on 2026-12-01, and Tether froze it the same day. The record here is thin.",
      asOf: "2026-12-04T08:00:00+00:00",
      model: "qwen3:4b",
      source: "model",
    },
  },
  trial: {
    kind: "verdict pending",
    label: "so far",
    lists: [
      {
        listDate: "2026-12-05",
        cutoff: "2026-12-05T00:00:00Z",
        sealUtc: "2026-12-05T08:00:00Z",
        root: ROOT,
        bitcoinBlock: 925_000,
        size: 1000,
        daysElapsed: 6,
        hitsSoFar: 1,
        earlyHitsSoFar: null,
      },
    ],
    daysWithoutList: ["2026-12-06"],
    funnel: { active: 9_000_000, screened: 3000, scored: 1200, aboveLine: null },
    reveals: [
      { wallet: FROZEN, listDate: "2026-12-05", root: ROOT, frozenUtc: "2026-12-07T10:00:00Z" },
    ],
  },
  health: {
    lock: { recorded: true, sha256: "cd".repeat(32) },
    keptModel: { name: "made-up model", sha256: "be".repeat(32) },
    dataChecks: [{ name: "Leakage checks L1 to L14 (P4)", passed: true, failed: [] }],
    lastBigQueryRun: { utc: "2026-11-20T10:00:00Z", purpose: "made-up run", bytesBilled: 12e9 },
    tronGridCallsToday: { used: 1200, cap: 90_000 },
  },
};

function answer(url: string, results: Results | null): unknown {
  const name = new URL(url).pathname.replace(/^\/api\/(results\/)?/, "");
  const data = results?.[name];
  if (name === "trial" || name === "health")
    return data ?? (name === "trial" ? NO_TRIAL : NO_HEALTH);
  return data === undefined
    ? NOT_READY
    : { ready: true, source: "made up for the screen tests", data };
}

async function open(page: Page, path: string, results: Results | null = null): Promise<string[]> {
  const errors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("**/live/stream", (route) =>
    route.fulfill({
      status: 200,
      headers: { "content-type": "text/event-stream", "cache-control": "no-cache" },
      body: stream(),
    }),
  );
  await page.route(
    (url) => url.pathname.startsWith("/api/"),
    (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(answer(route.request().url(), results)),
      }),
  );
  await page.goto(path);
  await page.evaluate(() => document.fonts.ready);
  return errors;
}

async function checkRules(page: Page) {
  // biome-ignore lint/performance/useDomNodeTextContent: the checks are about what a viewer sees
  const text = await page.locator("body").innerText();
  expect(bannedWords(text)).toEqual([]);
  expect(neverFrozen(text, [FROZEN, RELEASED])).toEqual([]);
  await expect(page.getByText(BADGE).first()).toBeVisible();
  return text;
}

for (const [i, { path, name, views }] of PAGES.entries()) {
  const n = i + 1;
  test(`page ${n}, ${name}, keeps the rules and matches its screenshot`, async ({ page }) => {
    const errors = await open(page, path);
    await expect(title(page, n)).toBeVisible();
    for (const v of views) await expect(view(page, v)).toBeVisible();
    const text = await checkRules(page);
    expect(text).toContain(STANDARD);
    expect(text.includes(SAMPLE)).toBe(SAMPLE_PAGES.includes(n));
    const file = path === "/" ? "live" : path.slice(1);
    // The test browser draws in software: a page's first screenshot takes up to 4 s and a page
    // settles about 4.5 s after it opens, so writing a laptop's first picture, which needs two
    // screenshots alike, did not fit in the default 5 s (14 December).
    await expect(page).toHaveScreenshot(`${file}.png`, { animations: "disabled", timeout: 15_000 });
    expect(errors).toEqual([]);
  });
}

test("the console shows every panel and the system health", async ({ page }) => {
  const errors = await open(page, "/console");
  await expect(page.getByRole("heading", { name: "System health" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Freeze watch" })).toBeVisible();
  // The nav bar is on every page; here it marks the console.
  await expect(nav(page).getByRole("link", { name: "Console" })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(nav(page).locator("[aria-current]")).toHaveCount(1);
  await expect(page).toHaveTitle("Console · FrostLine");
  await checkRules(page);
  await expect(page).toHaveScreenshot("console.png", { animations: "disabled", timeout: 20_000 });
  expect(errors).toEqual([]);
});

test.describe("with results ready", () => {
  // What each page shows once the API's answers have arrived, view by view.
  const SHOWN: [n: number, shown: (string | RegExp)[]][] = [
    [2, [/of 3 later-frozen wallets/]], // 7 days before the vote, three are scored
    [3, ["This result sets the line for 1,000 warnings a month only."]],
    [4, ["Type not known", "above this version's warning line"]],
    [5, ["Trial status: verdict pending", /which\s+Tether froze/]],
    [6, [VERDICTS[2].sentence]],
  ];
  for (const [n, shown] of SHOWN) {
    const { path, name } = pageOf(n);
    test(`page ${n}, ${name}, shows the results without the sample label`, async ({ page }) => {
      const errors = await open(page, path, MADE_UP);
      for (const s of shown) await expect(page.getByText(s).first()).toBeVisible();
      const text = await checkRules(page);
      expect(text.includes(SAMPLE)).toBe(false);
      expect(errors).toEqual([]);
    });
  }

  test("the honest count draws a result as 1,000 dots on a tall screen", async ({ page }) => {
    await page.setViewportSize({ width: 1920, height: 1080 });
    const errors = await open(page, "/accuracy", MADE_UP);
    // The made-up result has 37 right and no early count: 37 lit dots, none ringed, 963 quiet.
    const dots = page.getByRole("img", { name: /^1,000 warnings as dots/ });
    await expect(dots).toHaveAccessibleName(
      "1,000 warnings as dots: 37 right, 0 of them early, and 963 wrong",
    );
    await expect(dots.locator(".thousand-lit")).toHaveCount(37);
    await expect(dots.locator(".thousand-ring")).toHaveCount(0);
    await expect(dots.locator(".thousand-dot")).toHaveCount(963);
    await checkRules(page);
    expect(errors).toEqual([]);
  });

  test("the sealed lists write their dates one way and show a day without a list", async ({
    page,
  }) => {
    const errors = await open(page, "/trial", MADE_UP);
    await expect(page.getByRole("row", { name: /^5 Dec 2026 00:00 UTC 08:00 UTC/ })).toBeVisible();
    await expect(page.getByRole("row", { name: "6 Dec 2026 No list" })).toBeVisible();
    await expect(page.getByText("On our sealed list since 5 Dec 2026")).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("on the demo laptop the lists show every column, and the run says where its counts are", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1920, height: 1080 });
    // The day of the talk: no list on 5 to 10 December, one a day from 11 to 14 December with the
    // last one still waiting for Bitcoin, and no private trial store on this laptop.
    const day = (d: number) => `2026-12-${String(d).padStart(2, "0")}`;
    const trial = {
      kind: "demonstration",
      label: "so far",
      lists: [11, 12, 13, 14].map((d) => ({
        listDate: day(d),
        cutoff: `${day(d)}T00:00:00Z`,
        sealUtc: d < 14 ? `${day(d + 1)}T01:20:00Z` : null,
        root: ROOT,
        bitcoinBlock: d < 14 ? 979_912 : null,
        size: 18,
        daysElapsed: d < 14 ? 14 - d : null,
        hitsSoFar: d < 14 ? 0 : null,
        earlyHitsSoFar: d < 14 ? 0 : null,
      })),
      daysWithoutList: [5, 6, 7, 8, 9, 10].map(day),
      funnel: null,
      reveals: [],
    };
    const errors = await open(page, "/trial", { ...MADE_UP, trial });
    await expect(page.getByRole("row", { name: "10 Dec 2026 No list" })).toBeVisible();
    const last = page.getByRole("row", { name: /^14 Dec 2026 00:00 UTC Waiting for Bitcoin/ });
    await expect(last).toBeAttached();
    await expect(page.getByText(/these counts stay on the laptop that makes the/)).toBeVisible();
    await expect(page.getByText(/^No run yet/)).toHaveCount(0);
    const table = page.getByRole("table").first();
    const cutOff = await table.evaluate((t) => {
      const panel = t.closest(".overflow-auto");
      return panel ? panel.scrollWidth - panel.clientWidth : null;
    });
    expect(cutOff).toBe(0);
    await checkRules(page);
    expect(errors).toEqual([]);
  });

  test("the sealed lists show the held-out check beside the Test months at its line", async ({
    page,
  }) => {
    const errors = await open(page, "/trial", MADE_UP);
    const span = "1 Nov to 4 Dec 2026 (34 days), scored once after the lock";
    await expect(page.getByText(span, { exact: true })).toBeVisible();
    const row = (name: string) => page.getByRole("row", { name, exact: true });
    await expect(row("Count Held-out days Test months")).toBeVisible();
    await expect(row("Right per 1,000 warnings 40 4")).toBeVisible();
    await expect(row("95% interval 20 to 60 2 to 8")).toBeVisible();
    await expect(row("Votes caught early 7 of 310 17 of 3,680")).toBeVisible();
    const stillOpen = /network-wide: 9 right so far and 1,091 pending; none is counted wrong\./;
    await expect(page.getByText(stillOpen)).toBeVisible();
    await checkRules(page);
    expect(errors).toEqual([]);
  });

  test("the system health reads the lock, the model, the checks and the last run", async ({
    page,
  }) => {
    const errors = await open(page, "/console", MADE_UP);
    await expect(page.getByText("made-up model")).toBeVisible();
    await expect(page.getByText("Leakage checks L1 to L14 (P4): passed")).toBeVisible();
    await expect(page.getByText(/made-up run · 12\.0 GB billed/)).toBeVisible();
    await checkRules(page);
    expect(errors).toEqual([]);
  });
});

test("the held-out panel says the check has not run, or that the API does not answer", async ({
  page,
}) => {
  await open(page, "/trial");
  await expect(page.getByText(/^Not run yet\. The days from 1 November to the lock/)).toBeVisible();
  await page.route("**/api/results/held-out", (route) => route.fulfill({ status: 503 }));
  await page.reload();
  await expect(page.getByText(/^No answer from the read-only API, so this page/)).toBeVisible();
});

test("a freeze shows its wallet; a vote shows only the short form", async ({ page }) => {
  await open(page, "/");
  await expect(page.getByText(FROZEN)).toBeVisible();
  await expect(page.getByText("A public vote to freeze T…AAAA started")).toBeVisible();
  await expect(page.getByText("No sealed lists yet")).toBeVisible();
});

/** That the browser's address is this path, with no search left over. */
const at = (page: Page, path: string) =>
  expect
    .poll(() => {
      const url = new URL(page.url());
      return url.pathname + url.search;
    })
    .toBe(path);

test("the arrow keys and a clicker's page keys move between pages", async ({ page }) => {
  await open(page, "/");
  await expect(title(page, 1)).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(title(page, 2)).toBeVisible();
  await at(page, "/timing");
  await page.keyboard.press("PageDown");
  await expect(title(page, 3)).toBeVisible();
  await at(page, "/accuracy");
  await page.keyboard.press("End");
  await expect(title(page, 6)).toBeVisible();
  await at(page, "/verdict");
  await page.keyboard.press("PageUp");
  await expect(title(page, 5)).toBeVisible();
  await page.keyboard.press("ArrowLeft");
  await expect(title(page, 4)).toBeVisible();
  await page.keyboard.press("Home");
  await expect(title(page, 1)).toBeVisible();
  await at(page, "/");
});

test("the nav bar opens any page in one click and marks the one on screen", async ({ page }) => {
  await open(page, "/");
  const link = (name: string) => nav(page).getByRole("link", { name, exact: true });
  await expect(nav(page).getByRole("link")).toHaveCount(7); // the six pages and the console
  await expect(link("Live")).toHaveAttribute("aria-current", "page");
  await expect(page).toHaveTitle("Live · FrostLine");
  await link("Accuracy").click();
  await expect(title(page, 3)).toBeVisible();
  await at(page, "/accuracy");
  await expect(link("Accuracy")).toHaveAttribute("aria-current", "page");
  // The browser's tab names the page on screen.
  await expect(page).toHaveTitle("Accuracy · FrostLine");
  await expect(nav(page).locator("[aria-current]")).toHaveCount(1);
  await link("Robustness").click();
  await expect(title(page, 4)).toBeVisible();
  await page.keyboard.press("6");
  await expect(title(page, 6)).toBeVisible();
  await expect(link("Verdict")).toHaveAttribute("aria-current", "page");
  await page.goBack();
  await expect(title(page, 4)).toBeVisible();
  await expect(link("Robustness")).toHaveAttribute("aria-current", "page");
  // The name in the header goes back to page 1.
  await page.getByRole("link", { name: /^FrostLine/ }).click();
  await expect(title(page, 1)).toBeVisible();
  await checkRules(page);
});

test("an address from before the pages opens the page that holds its view", async ({ page }) => {
  // Links and notes from before 10 December name a view with ?scene=N.
  await open(page, "/?scene=5");
  await expect(title(page, 3)).toBeVisible();
  await at(page, "/accuracy");
  await page.goto("/?scene=9");
  await expect(title(page, 5)).toBeVisible();
  await at(page, "/trial");
  await page.goto("/?scene=1");
  await expect(title(page, 1)).toBeVisible();
  await at(page, "/");
  await page.goto("/?scene=99");
  await expect(title(page, 1)).toBeVisible();
  await at(page, "/");
  await page.goto("/no-such-page");
  await expect(title(page, 1)).toBeVisible();
  await at(page, "/");
});

/** Boxes whose content spills out of them: a panel, or a view in its place on the page, named by
 * its first heading. A box that scrolls is left out: it is meant to scroll. */
function spills(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>(".glass, .view-section, .page-one > section")]
      .filter((el) => {
        const s = getComputedStyle(el);
        if (/auto|scroll/.test(s.overflowX + s.overflowY)) return false;
        return el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2;
      })
      .map((el) => (el.querySelector("h1, h2, h3")?.textContent ?? el.textContent ?? "").trim())
      .map((name) => name.slice(0, 60)),
  );
}

for (const [width, height] of [
  [1366, 768],
  [1920, 1080],
] as const) {
  test(`the nav bar fits on one line, and every page under it holds its views, at ${width}x${height}`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height });
    await open(page, "/");
    const bar = nav(page);
    expect(await bar.locator("ul").evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true);
    const box = await bar.boundingBox();
    expect(box).not.toBeNull();
    const bottom = (box?.y ?? 0) + (box?.height ?? 0);
    for (const [i, { name }] of PAGES.entries()) {
      const n = i + 1;
      await bar.getByRole("link", { name, exact: true }).click();
      await expect(title(page, n)).toBeVisible();
      // The page's header: its title, under the nav bar.
      const head = title(page, n).locator("..");
      expect((await head.boundingBox())?.y ?? 0).toBeGreaterThan(bottom);
      // On a screen too short for a page, the page scrolls; no panel overflows (PK8).
      await expect.poll(() => spills(page), { message: `page ${n}, ${name}` }).toEqual([]);
    }
  });
}

test("a view that cannot draw says so, and the rest of its page and the others keep working", async ({
  page,
}) => {
  // A trial answer in an older shape, without the days that have no list (PK4).
  const { daysWithoutList: _, ...older } = NO_TRIAL;
  const errors = await open(page, "/trial", { trial: older });
  await expect(page.getByRole("alert")).toContainText("This view could not be drawn");
  await expect(title(page, 5)).toBeVisible();
  await expect(view(page, "Evidence view")).toBeVisible();
  await expect(nav(page).getByRole("link", { name: "Trial", exact: true })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await page.keyboard.press("ArrowRight");
  await expect(title(page, 6)).toBeVisible();
  expect(errors.some((e) => e.includes('"Sealed and live" could not be drawn'))).toBe(true);
});

/** The browser's blur on the first panel of glass, if any. */
const blurOf = (page: Page) =>
  page
    .locator(".glass")
    .first()
    .evaluate((el) => getComputedStyle(el).backdropFilter);

test("with reduced motion the backdrop is a still picture, and the browser frosts the glass", async ({
  page,
}) => {
  const errors = await open(page, "/timing");
  await expect(title(page, 2)).toBeVisible();
  await expect(page.locator(".backdrop-still")).toHaveCount(1);
  await expect(page.locator("html")).not.toHaveAttribute("data-backdrop", /.*/);
  expect(await blurOf(page)).toContain("blur(20px)");
  expect(errors).toEqual([]);
});

test.describe("with WebGL and motion", () => {
  test.use({ reducedMotion: "no-preference" });

  for (const [i, { path, name }] of PAGES.entries()) {
    const n = i + 1;
    test(`page ${n}, ${name}, draws with WebGL, which frosts the glass itself`, async ({
      page,
    }) => {
      const errors = await open(page, path);
      await expect(page.locator("canvas").first()).toBeVisible();
      // The backdrop draws the frost under each panel, so the browser blurs nothing (PK2).
      await expect(page.locator("html")).toHaveAttribute("data-backdrop", "webgl");
      expect(await blurOf(page)).toBe("none");
      await page.waitForTimeout(1500);
      await checkRules(page);
      expect(errors).toEqual([]);
    });
  }

  test("the opening fills the screen under the header from its start, and a click skips it", async ({
    page,
  }) => {
    const errors = await open(page, "/");
    const opening = page.getByRole("button", { name: "Skip the opening" });
    await expect(opening).toBeVisible();
    // A page's parts rise into place, each moved by a transform, and a fixed layer inside a moving
    // part is drawn in that part's box only: the opening was a dark box in the left view for its
    // first half-second (14 December).
    for (let i = 0; i < 6; i += 1) {
      expect(await opening.boundingBox()).toEqual({ x: 0, y: 0, width: 1600, height: 900 });
      await page.waitForTimeout(100);
    }
    // The header stays over it: the feed's state shows, and the nav bar opens any page.
    await page.getByRole("link", { name: "Timing", exact: true }).click({
      trial: true,
      timeout: 2_000,
    });
    await opening.click();
    await expect(opening).toBeHidden();
    await expect(title(page, 1)).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("the evidence view draws a result's graph with WebGL without errors", async ({ page }) => {
    // The graph changes from the sample to the API's once the answer arrives; software WebGL
    // can make that slow while the backdrop draws.
    const errors = await open(page, "/trial", MADE_UP);
    await expect(page.getByText(/which\s+Tether froze/)).toBeVisible({ timeout: 20_000 });
    await expect(page.locator("canvas").first()).toBeVisible();
    // The approved note shows with the frozen wallet, marked as the AI helpers' (plan 3.8).
    await expect(page.getByRole("region", { name: "Note on this wallet" })).toContainText(
      "The record here is thin.",
    );
    await page.waitForTimeout(1500);
    await checkRules(page);
    expect(errors).toEqual([]);
  });
});
