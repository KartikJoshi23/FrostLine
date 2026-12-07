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
const SAMPLE_SCENES = [4, 5, 6, 7, 9];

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

async function open(
  page: Page,
  path: string,
  quality = "off",
  results: Results | null = null,
): Promise<string[]> {
  const errors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("pageerror", (e) => errors.push(e.message));
  await page.addInitScript((q) => window.localStorage.setItem("frostline.quality", q), quality);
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

for (let n = 1; n <= 10; n++) {
  test(`scene ${n} keeps the rules and matches its screenshot`, async ({ page }) => {
    const errors = await open(page, `/?scene=${n}`);
    await expect(page.getByText(`Scene ${n} of 10`)).toBeVisible();
    const text = await checkRules(page);
    if (n > 1) expect(text).toContain(STANDARD);
    expect(text.includes(SAMPLE)).toBe(SAMPLE_SCENES.includes(n));
    await expect(page).toHaveScreenshot(`scene-${n}.png`, { animations: "disabled" });
    expect(errors).toEqual([]);
  });
}

test("the console shows every panel and the system health", async ({ page }) => {
  const errors = await open(page, "/console");
  await expect(page.getByRole("heading", { name: "System health" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Freeze watch" })).toBeVisible();
  await checkRules(page);
  await expect(page).toHaveScreenshot("console.png", { animations: "disabled", timeout: 20_000 });
  expect(errors).toEqual([]);
});

test.describe("with results ready", () => {
  // What each scene shows once the API's answers have arrived.
  const SHOWN: Record<number, string | RegExp> = {
    4: /of 3 later-frozen wallets/, // 7 days before the vote, three are scored
    5: "This result sets the line for 1,000 warnings a month only.",
    6: "Type not known",
    7: "above this version's warning line",
    8: "Trial status: verdict pending",
    9: /which\s+Tether froze/,
    10: VERDICTS[2].sentence,
  };
  for (const [n, shown] of Object.entries(SHOWN)) {
    test(`scene ${n} shows the results without the sample label`, async ({ page }) => {
      const errors = await open(page, `/?scene=${n}`, "off", MADE_UP);
      await expect(page.getByText(shown).first()).toBeVisible();
      const text = await checkRules(page);
      expect(text.includes(SAMPLE)).toBe(false);
      expect(errors).toEqual([]);
    });
  }

  test("scene 8 writes its dates one way and shows a day without a list", async ({ page }) => {
    const errors = await open(page, "/?scene=8", "off", MADE_UP);
    await expect(page.getByRole("row", { name: /^5 Dec 2026 00:00 UTC 08:00 UTC/ })).toBeVisible();
    await expect(page.getByRole("row", { name: "6 Dec 2026 No list" })).toBeVisible();
    await expect(page.getByText("On our sealed list since 5 Dec 2026")).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("scene 8 shows the held-out check beside the Test months at its line", async ({ page }) => {
    const errors = await open(page, "/?scene=8", "off", MADE_UP);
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
    const errors = await open(page, "/console", "off", MADE_UP);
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
  await open(page, "/?scene=8");
  await expect(page.getByText(/^Not run yet\. The days from 1 November to the lock/)).toBeVisible();
  await page.route("**/api/results/held-out", (route) => route.fulfill({ status: 503 }));
  await page.reload();
  await expect(page.getByText(/^No answer from the read-only API, so this page/)).toBeVisible();
});

test("a freeze shows its wallet; a vote shows only the short form", async ({ page }) => {
  await open(page, "/?scene=2");
  await expect(page.getByText(FROZEN)).toBeVisible();
  await expect(page.getByText("A public vote to freeze T…AAAA started")).toBeVisible();
  await expect(page.getByText("No sealed lists yet")).toBeVisible();
});

test("the arrow keys and a clicker's page keys move between scenes", async ({ page }) => {
  await open(page, "/?scene=1");
  await page.keyboard.press("ArrowRight");
  await expect(page).toHaveURL(/scene=2/);
  await page.keyboard.press("PageDown");
  await expect(page).toHaveURL(/scene=3/);
  await page.keyboard.press("End");
  await expect(page).toHaveURL(/scene=10/);
  await page.keyboard.press("Home");
  await expect(page).toHaveURL(/scene=1/);
});

test("a scene that cannot draw says so, and the others keep working", async ({ page }) => {
  // A trial answer in an older shape, without the days that have no list (PK4).
  const { daysWithoutList: _, ...older } = NO_TRIAL;
  const errors = await open(page, "/?scene=8", "off", { trial: older });
  await expect(page.getByRole("alert")).toContainText("This scene could not be drawn");
  await expect(page.getByText("Scene 8 of 10")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByText("Scene 9 of 10")).toBeVisible();
  expect(errors.some((e) => e.includes("Scene 8 could not be drawn"))).toBe(true);
});

test.describe("with WebGL and motion", () => {
  test.use({ reducedMotion: "no-preference" });

  for (const n of [1, 2, 9]) {
    test(`scene ${n} draws with WebGL without errors`, async ({ page }) => {
      const errors = await open(page, `/?scene=${n}`, "high");
      await expect(page.locator("canvas").first()).toBeVisible();
      await page.waitForTimeout(1500);
      await checkRules(page);
      expect(errors).toEqual([]);
    });
  }

  test("scene 9 draws a result's graph with WebGL without errors", async ({ page }) => {
    // The graph changes from the sample to the API's once the answer arrives; software WebGL
    // can make that slow while the river runs.
    const errors = await open(page, "/?scene=9", "high", MADE_UP);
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
