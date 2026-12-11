// The views of scenes 1, 2 and 9 (GS6; from 10 December scenes 1 and 2 share the live page "/",
// and scene 9 is on the trial page "/trial"): their figures checked against what the stand-ins
// send, and their loading, empty and error states. Then every page, with no text cut off at
// 1920x1080 or 1366x768. As in dashboard.spec.ts, a stand-in answers /live/stream with made-up
// recorded messages, and one answers /api/ for the read-only API; the full addresses in them are
// made up and belong to wallets the messages say Tether froze. No API, live service or key is
// needed.

import { expect, type Page, type Route, test } from "@playwright/test";

const FROZEN = "TFrostLineTestWa11etAAAAAAAAAAAAAA";
const RELEASED = "TFrostLineTestWa11etBBBBBBBBBBBBBB";
const BADGE = "Recorded on 2 December 2026, 13:13 UTC";
const AT = Date.UTC(2026, 11, 2, 13, 13);
const BANDS = { "under 10": 20, "10 to 1,000": 15, "1,000 to 100,000": 6, "100,000 and over": 1 };

type Message = Record<string, unknown>;

/** Transfers every 3 seconds of block time, one block apart, as the live service sends them. */
function transfers(n: number): Message[] {
  return Array.from({ length: n }, (_, i) => ({
    kind: "transfers",
    at: AT + i * 3_000,
    count: 42,
    bands: BANDS,
  }));
}

const EVENTS: Message[] = [
  {
    kind: "vote",
    at: AT,
    stage: "proposed",
    proposal: "901",
    action: "freeze",
    target: "T…AAAA",
    block: 80_000_001,
  },
  {
    kind: "freeze",
    at: AT + 60_000,
    wallet: FROZEN,
    tx: "ab".repeat(32),
    block: 80_000_021,
    lists: { status: "no lists yet" },
  },
  { kind: "release", at: AT + 120_000, wallet: RELEASED, tx: "cd".repeat(32), block: 80_000_041 },
];

/** One answer of the stand-in live service, after which the stream ends (and is not retried). */
function stream(messages: Message[]): string {
  const all = [
    { kind: "health", at: AT, mode: "recorded" },
    { kind: "block", at: AT, number: 80_000_001 },
    ...messages,
  ].map((m) => ({ ...m, recorded: true, badge: BADGE }));
  const events = all.map((m) => `event: ${m.kind}\ndata: ${JSON.stringify(m)}\n\n`).join("");
  return `retry: 600000\n\n${events}`;
}

const NOT_READY = { ready: false, source: null, data: null };

const GRAPH = {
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
  note: null,
};

interface Options {
  live?: string | null; // the stand-in stream's body; null: the live service does not answer
  evidence?: ((route: Route) => Promise<void>) | unknown; // a graph, or a handler of its own
}

async function open(page: Page, path: string, { live, evidence }: Options = {}) {
  await page.route("**/live/stream", (route) =>
    live === null
      ? route.abort()
      : route.fulfill({
          status: 200,
          headers: { "content-type": "text/event-stream", "cache-control": "no-cache" },
          body: live ?? stream([...transfers(20), ...EVENTS]),
        }),
  );
  await page.route(
    (url) => url.pathname.startsWith("/api/"),
    async (route) => {
      const name = new URL(route.request().url()).pathname;
      if (name === "/api/evidence" && typeof evidence === "function") return evidence(route);
      const body =
        name === "/api/evidence" && evidence
          ? { ready: true, source: "made up for the screen tests", data: evidence }
          : name === "/api/trial"
            ? {
                kind: "verdict pending",
                label: "so far",
                lists: [],
                daysWithoutList: [],
                funnel: null,
                reveals: [],
              }
            : name === "/api/health"
              ? {
                  lock: { recorded: false, sha256: null },
                  keptModel: null,
                  dataChecks: [],
                  lastBigQueryRun: null,
                  tronGridCallsToday: null,
                }
              : NOT_READY;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    },
  );
  await page.goto(path);
  await page.evaluate(() => document.fonts.ready);
}

/** Visible text that is cut off: outside the window, or outside a box that clips it. Text in a
 * box that scrolls is left out: it is meant to scroll. */
function cutText(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const out: string[] = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = (node.textContent ?? "").replace(/\s+/g, " ").trim();
      const el = node.parentElement;
      if (!text || !el || el.closest("[aria-hidden='true'], title, desc, style, script")) continue;
      if (getComputedStyle(el).visibility !== "visible") continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const rects =
        el instanceof SVGElement
          ? [el.getBoundingClientRect()]
          : [...range.getClientRects()].filter((r) => r.width > 0 && r.height > 0);
      for (const r of rects) {
        let [left, top, right, bottom] = [0, 0, window.innerWidth, window.innerHeight];
        let scrolls = false;
        for (let a: Element | null = el; a && a !== document.body; a = a.parentElement) {
          const s = getComputedStyle(a);
          if (a !== el && (s.overflowX !== "visible" || s.overflowY !== "visible")) {
            if (/auto|scroll/.test(s.overflowX + s.overflowY)) {
              scrolls = true;
              break;
            }
            const box = a.getBoundingClientRect();
            [left, top] = [Math.max(left, box.left), Math.max(top, box.top)];
            [right, bottom] = [Math.min(right, box.right), Math.min(bottom, box.bottom)];
          }
          if (s.position === "fixed") break; // the window clips it, not its ancestors
        }
        const cut = r.left < left - 1 || r.right > right + 1 || r.top < top - 1;
        if (!scrolls && (cut || r.bottom > bottom + 1)) out.push(text.slice(0, 60));
      }
    }
    return out;
  });
}

/** A view on its page: the section its heading names. */
const region = (page: Page, name: string) => page.getByRole("region", { name, exact: true });

/** A line of a view's own state (role status) holding this text. */
const status = (page: Page, view: string, text: string) =>
  region(page, view).getByRole("status").filter({ hasText: text });

const TRON = "TRON, right now";
const WATCH = "Freeze watch";
const EVIDENCE = "Evidence view";

const band = (page: Page, label: string) =>
  region(page, TRON).getByRole("listitem").filter({ hasText: label }).first();

test.describe("the live page: TRON, right now (scene 1)", () => {
  test("shows the feed's figures over the last minute, and when the feed stopped", async ({
    page,
  }) => {
    await open(page, "/");
    const tron = region(page, TRON);
    // The still river's <title> holds the same words; the label is the visible one.
    await expect(
      tron.getByText("USDT transfers in the last minute").filter({ visible: true }),
    ).toBeVisible();
    await expect(tron.getByText("840", { exact: true })).toBeVisible(); // 20 batches of 42
    await expect(tron.getByText("80,000,001", { exact: true })).toBeVisible();
    await expect(band(page, "Under 10 USDT")).toContainText("400");
    await expect(band(page, "10 to 1,000 USDT")).toContainText("300");
    await expect(band(page, "1,000 to 100,000 USDT")).toContainText("120");
    await expect(band(page, "100,000 USDT and over")).toContainText("20");
    // The stand-in's stream ends after its messages, so the view must say the feed stopped
    // after the latest of them, the release at 13:15:00.
    await expect(
      status(
        page,
        TRON,
        "The live feed stopped after 13:15:00 UTC: what is shown is from before then.",
      ),
    ).toBeVisible();
    await expect(tron.getByText(/feed covers/)).toHaveCount(0); // 58 seconds: a full minute
  });

  test("says how much of the minute the feed has covered so far", async ({ page }) => {
    await open(page, "/", { live: stream(transfers(3)) });
    const tron = region(page, TRON);
    await expect(tron.getByText("126", { exact: true })).toBeVisible();
    await expect(tron.getByText("So far the feed covers 7 of the last 60 seconds.")).toBeVisible();
  });

  test("waits for a live service that does not answer", async ({ page }) => {
    await open(page, "/", { live: null });
    await expect(status(page, TRON, "Waiting for the live service on this laptop.")).toBeVisible();
  });
});

test.describe("the live page: freeze watch (scene 2)", () => {
  test("says the feed stopped above the events it received", async ({ page }) => {
    await open(page, "/");
    const watch = region(page, WATCH);
    await expect(watch.getByText("A public vote to freeze T…AAAA started")).toBeVisible();
    await expect(watch.getByText(FROZEN)).toBeVisible();
    await expect(status(page, WATCH, "The live feed stopped after 13:15:00 UTC")).toBeVisible();
  });

  test("waits, with nothing in either list, while the live service does not answer", async ({
    page,
  }) => {
    await open(page, "/", { live: null });
    await expect(status(page, WATCH, "Waiting for the live service on this laptop.")).toBeVisible();
    await expect(region(page, WATCH).getByText("Nothing yet.")).toHaveCount(2);
  });

  test("says how many events the choice of kinds hides", async ({ page }) => {
    await open(page, "/console");
    const watch = page.getByRole("region", { name: "Freeze watch" });
    await watch.getByRole("button", { name: "Votes" }).click();
    await expect(watch.getByText("1 hidden by the choice of events above.")).toBeVisible();
  });
});

test.describe("the trial page: the evidence view (scene 9)", () => {
  test("counts only what was public on the slider's day", async ({ page }) => {
    await open(page, "/trial", { evidence: GRAPH });
    const graph = page.getByRole("img", { name: "The as-of graph around one frozen wallet" });
    await expect(page.getByText("At the vote: 3 wallets in view, 2 frozen by then.")).toBeVisible();
    await expect(graph.locator("circle")).toHaveCount(3);
    const slider = page.getByRole("slider", { name: "Days before the vote" });
    await slider.focus();
    await page.keyboard.press("Home");
    await expect(
      page.getByText("180 days before the vote: 1 wallet in view, 0 frozen by then."),
    ).toBeVisible();
    await expect(slider).toHaveAttribute(
      "aria-valuetext",
      "180 days before the vote: 1 wallet in view, 0 frozen by then.",
    );
    await expect(graph.locator("circle")).toHaveCount(1);
    for (let i = 0; i < 140; i++) await page.keyboard.press("ArrowRight"); // to day -40
    await expect(
      page.getByText("40 days before the vote: 2 wallets in view, 1 frozen by then."),
    ).toBeVisible();
    await expect(page.getByText(`Around ${FROZEN}, which Tether froze.`)).toBeVisible();
  });

  test("says it is asking the API, then shows the API's graph", async ({ page }) => {
    let answer: () => void = () => {};
    const answered = new Promise<void>((resolve) => {
      answer = resolve;
    });
    await open(page, "/trial", {
      evidence: async (route: Route) => {
        await answered;
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ ready: true, source: "made up", data: GRAPH }),
        });
      },
    });
    const evidence = region(page, EVIDENCE);
    await expect(
      evidence.getByText("Asking the read-only API for a frozen wallet's graph."),
    ).toBeVisible();
    await expect(evidence.getByText("Sample data — not results")).toBeVisible();
    answer();
    await expect(
      evidence.getByText("At the vote: 3 wallets in view, 2 frozen by then."),
    ).toBeVisible();
    await expect(evidence.getByText("Sample data — not results")).toHaveCount(0);
  });

  test("says why it shows the sample: the API has no graph yet", async ({ page }) => {
    await open(page, "/trial");
    await expect(
      status(page, EVIDENCE, "The read-only API has no evidence graph on this laptop yet"),
    ).toBeVisible();
    await expect(region(page, EVIDENCE).getByText("Sample data — not results")).toBeVisible();
  });

  test("says why it shows the sample: the API does not answer", async ({ page }) => {
    await open(page, "/trial", {
      evidence: (route: Route) => route.fulfill({ status: 500, body: "" }),
    });
    await expect(
      status(page, EVIDENCE, "The read-only API on this laptop is not answering"),
    ).toBeVisible();
    await expect(region(page, EVIDENCE).getByText("Sample data — not results")).toBeVisible();
  });

  test("says when the frozen wallet has no payment in view", async ({ page }) => {
    const alone = { ...GRAPH, nodes: GRAPH.nodes.slice(0, 1), edges: [] };
    await open(page, "/trial", { evidence: alone });
    await expect(
      page.getByText(
        "Our data hold no payment to or from this wallet in the 180 days before its vote",
      ),
    ).toBeVisible();
  });
});

// What each page shows once drawn: on a cold dev server, Vite reloads the page once after it
// optimises its dependencies, and a chart can appear seconds after the page first loads.
const DRAWN: [path: string, title: string, drawn: (string | RegExp)[]][] = [
  ["/", "Live on TRON", ["80,000,001", "A public vote to freeze T…AAAA started"]],
  ["/timing", "Before the vote", ["120 min", "Per 1,000 warnings"]],
  ["/accuracy", "The honest count", ["Voted on within 30 days of the warning."]],
  ["/robustness", "Does it hold up?", ["Set B: look-alike", "Cost to push one over the line"]],
  ["/trial", "The live trial", ["The held-out check", /which\s+Tether froze/]],
  ["/verdict", "The verdict", ["Is there any signal against comparable wallets?"]],
];

for (const [width, height] of [
  [1920, 1080],
  [1366, 768],
] as const) {
  test.describe(`at ${width}x${height}`, () => {
    test.use({ viewport: { width, height } });
    for (const [path, title, drawn] of DRAWN) {
      test(`the page "${title}" has no text cut off`, async ({ page }) => {
        await open(page, path, { evidence: GRAPH });
        await expect(
          page.getByRole("heading", { level: 1, name: title, exact: true }),
        ).toBeVisible();
        for (const d of drawn) {
          await expect(page.getByText(d).first()).toBeVisible({ timeout: 15_000 });
        }
        expect(await cutText(page)).toEqual([]);
      });
    }
  });
}
