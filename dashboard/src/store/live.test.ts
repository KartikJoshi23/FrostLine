import { describe, expect, it } from "vitest";
import type { Message } from "../lib/messages";
import { bandsPerMinute, initial, KEEP_EVENTS, linkChange, perMinute, reduce } from "./live";

const A = "TFrostLineTestWa11etAAAAAAAAAAAAAA";
const B = "TFrostLineTestWa11etBBBBBBBBBBBBBB";

function run(messages: Message[]) {
  return messages.reduce(reduce, initial);
}

describe("the live store (plan 7.3.4)", () => {
  it("pulses once per new block and ignores older ones", () => {
    const s = run([
      { kind: "block", at: 1, number: 10 },
      { kind: "block", at: 2, number: 11 },
      { kind: "block", at: 3, number: 11 },
      { kind: "block", at: 4, number: 9 },
    ]);
    expect([s.lastBlock, s.blockPulses]).toEqual([11, 2]);
  });

  it("counts transfers over the last minute of block time, by band", () => {
    const s = run([
      { kind: "transfers", at: 0, count: 5, bands: { "under 10": 5 } },
      { kind: "transfers", at: 30_000, count: 3, bands: { "under 10": 1, "10 to 1,000": 2 } },
      { kind: "transfers", at: 61_000, count: 2, bands: { "1,000 to 100,000": 2 } },
    ]);
    expect(perMinute(s.perSecond)).toBe(5);
    expect(bandsPerMinute(s.perSecond)).toEqual({
      "under 10": 1,
      "10 to 1,000": 2,
      "1,000 to 100,000": 2,
    });
    expect(s.pending).toHaveLength(3);
  });

  it("lets only frozen wallets into the list of full addresses", () => {
    const s = run([
      {
        kind: "vote",
        at: 1,
        stage: "proposed",
        proposal: "1",
        action: "freeze",
        target: "T…AAAA",
        block: 1,
      },
      { kind: "freeze", at: 2, wallet: A, tx: "t", block: 2, lists: { status: "no lists yet" } },
      { kind: "release", at: 3, wallet: A, tx: "u", block: 3 },
      {
        kind: "trial_reveal",
        at: 4,
        wallet: B,
        listDate: "2026-12-05",
        root: "ff",
        frozenUtc: "2026-12-07T10:00:00Z",
      },
    ]);
    expect(s.frozen).toEqual([A, B]);
    expect(s.chill).toBe(1);
    expect(s.freezes.map((f) => f.kind)).toEqual(["release", "freeze"]);
    expect(s.reveals).toHaveLength(1);
  });

  it("keeps the latest events only", () => {
    const votes: Message[] = Array.from({ length: KEEP_EVENTS + 5 }, (_, i) => ({
      kind: "vote",
      at: i,
      stage: "signed",
      proposal: String(i),
      action: "freeze",
      target: "T…AAAA",
      block: i,
    }));
    expect(run(votes).votes).toHaveLength(KEEP_EVENTS);
  });

  it("shows the recorded badge for any recorded message, and clears it only when live", () => {
    const recorded = run([
      { kind: "health", at: 1, mode: "recorded", badge: "Recorded on 2 December 2026, 13:13 UTC" },
      { kind: "block", at: 2, number: 1, recorded: true },
    ]);
    expect(recorded.badge).toBe("Recorded on 2 December 2026, 13:13 UTC");
    expect(reduce(recorded, { kind: "block", at: 3, number: 2 }).badge).toBe(recorded.badge);
    expect(reduce(recorded, { kind: "health", at: 4, mode: "live" }).badge).toBeNull();
    expect(run([{ kind: "block", at: 1, number: 1, recorded: true }]).badge).toBe(
      "Recorded (date not given)",
    );
  });

  it("keeps the latest message's time, and marks a gap when an open link drops (GS6)", () => {
    const s = run([
      { kind: "block", at: 5_000, number: 1 },
      { kind: "health", at: 3_000, mode: "live" },
    ]);
    expect(s.lastAt).toBe(5_000);
    expect(linkChange(initial, false)).toEqual({ connected: false, gap: null }); // never open
    const open = { ...s, ...linkChange(s, true) };
    const dropped = { ...open, ...linkChange(open, false) };
    expect(dropped).toMatchObject({ connected: false, gap: { after: 5_000 } });
    // Failed retries keep the time of the drop; reopening keeps the gap on record.
    expect(linkChange(dropped, false).gap).toEqual({ after: 5_000 });
    expect(linkChange(dropped, true)).toEqual({ connected: true, gap: { after: 5_000 } });
  });
});
