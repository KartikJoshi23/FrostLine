import { describe, expect, it } from "vitest";
import { ready } from "../lib/api";
import { answerOrSample } from "./results";
import { type HonestCounts, honestCounts } from "./sample";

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
