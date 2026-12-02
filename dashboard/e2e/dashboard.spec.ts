// The dashboard's screen tests (plan 7.3.5, 7.3.6). A stand-in for the live service answers
// /live/stream with made-up recorded messages; the two full addresses in them are made up and
// belong to wallets the messages say Tether froze, so the page may show them and nothing else.

import { expect, type Page, test } from "@playwright/test";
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

async function open(page: Page, path: string, quality = "off"): Promise<string[]> {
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
});
