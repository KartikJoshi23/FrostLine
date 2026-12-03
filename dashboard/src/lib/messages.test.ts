import { describe, expect, it } from "vitest";
import { parse } from "./messages";

// Made-up addresses, as in the live service's tests: valid in form only.
const FROZEN = "TFrostLineTestWa11etAAAAAAAAAAAAAA";

describe("live messages (plan 7.2, 7.3.4)", () => {
  it("accepts each kind the live service sends", () => {
    const ok = [
      { kind: "block", at: 1, number: 80_000_000 },
      { kind: "transfers", at: 1, count: 3, bands: { "under 10": 2, "100,000 and over": 1 } },
      {
        kind: "vote",
        at: 1,
        stage: "proposed",
        proposal: "77",
        action: "freeze",
        target: "T…9xQ2",
        block: 5,
      },
      {
        kind: "freeze",
        at: 1,
        wallet: FROZEN,
        tx: "ab",
        block: 5,
        lists: { status: "no lists yet" },
      },
      { kind: "release", at: 1, wallet: FROZEN, tx: "ab", block: 5 },
      { kind: "destroy", at: 1, wallet: FROZEN, tx: "ab", block: 5, usdt: 12.5 },
      {
        kind: "trial_reveal",
        at: 1,
        wallet: FROZEN,
        listDate: "2026-12-05",
        root: "ff",
        frozenUtc: "2026-12-07T10:00:00Z",
      },
      {
        kind: "freeze",
        at: 1,
        wallet: FROZEN,
        tx: "ab",
        block: 5,
        lists: { status: "on our list", since: "2026-12-05", daysBeforeVote: null },
      },
      { kind: "health", at: 1, mode: "recorded", badge: "Recorded on 2 December 2026, 13:13 UTC" },
      { kind: "block", at: 1, number: 9, recorded: true, badge: "Recorded on …" },
    ];
    for (const m of ok) expect(parse(JSON.stringify(m)), m.kind).not.toBeNull();
  });

  it("drops a message that could show what it must not", () => {
    const bad = [
      // a vote never shows a full address
      {
        kind: "vote",
        at: 1,
        stage: "signed",
        proposal: "1",
        action: "freeze",
        target: FROZEN,
        block: 1,
      },
      // a transfer batch never names a wallet
      { kind: "transfers", at: 1, count: 1, bands: { "under 10": 1 }, from: FROZEN },
      // no message carries a score
      {
        kind: "freeze",
        at: 1,
        wallet: FROZEN,
        tx: "a",
        block: 1,
        lists: { status: "no lists yet" },
        score: 0.97,
      },
      { kind: "health", at: 1, mode: "live", risk_score: 1 },
      // bands are the four of plan 7.2 only
      { kind: "transfers", at: 1, count: 1, bands: { "a lot": 1 } },
      { kind: "unknown", at: 1 },
    ];
    for (const m of bad) expect(parse(JSON.stringify(m)), JSON.stringify(m)).toBeNull();
    expect(parse("not json")).toBeNull();
  });
});
