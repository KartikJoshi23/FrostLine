import { describe, expect, it } from "vitest";
import { ready, type Schemas } from "../lib/api";
import { answerOrSample, EMPTY_TRIAL, trialDays } from "./results";
import { type HonestCounts, honestCounts } from "./sample";

describe("scene 8's days (PK4)", () => {
  const list = (listDate: string): Schemas["TrialList"] => ({
    listDate,
    cutoff: `${listDate}T00:00:00Z`,
    sealUtc: null,
    root: "ab".repeat(32),
    bitcoinBlock: null,
    size: 1,
    daysElapsed: null,
    hitsSoFar: null,
    earlyHitsSoFar: null,
  });

  it("shows every day in date order, each with its list or none", () => {
    const trial = {
      ...EMPTY_TRIAL,
      lists: [list("2026-12-09"), list("2026-12-07")],
      daysWithoutList: ["2026-12-08", "2026-12-05", "2026-12-06"],
    };
    expect(trialDays(trial).map((d) => [d.date, d.list?.listDate ?? "No list"])).toEqual([
      ["2026-12-05", "No list"],
      ["2026-12-06", "No list"],
      ["2026-12-07", "2026-12-07"],
      ["2026-12-08", "No list"],
      ["2026-12-09", "2026-12-09"],
    ]);
  });

  it("has no rows until a day since the lock is over", () => {
    expect(trialDays(EMPTY_TRIAL)).toEqual([]);
  });
});

describe("results from the read-only API, or sample data (P9)", () => {
  it("shows the sample, marked as sample, until the API has a result", () => {
    expect(answerOrSample(null, honestCounts)).toEqual({ sample: true, data: honestCounts() });
  });

  it("shows the API's result, not marked as sample, once it is ready", () => {
    const real: HonestCounts = {
      "1000": { right: { mid: 40, lo: null, hi: null }, early: null, wrong: null },
    };
    expect(answerOrSample(real, honestCounts)).toEqual({ sample: false, data: real });
  });

  it("treats an answer that is not ready, or no answer at all, as no result", async () => {
    expect(await ready(async () => ({ data: { ready: false, data: null } }))).toBeNull();
    expect(await ready(async () => ({ data: { ready: true, data: null } }))).toBeNull();
    expect(await ready(async () => ({}))).toBeNull();
    expect(
      await ready(async () => {
        throw new Error("the API is not running");
      }),
    ).toBeNull();
    expect(await ready(async () => ({ data: { ready: true, data: 7 } }))).toBe(7);
  });
});
