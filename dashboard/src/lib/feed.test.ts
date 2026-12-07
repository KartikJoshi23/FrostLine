import { describe, expect, it } from "vitest";
import { initial, type LiveState } from "../store/live";
import { feedNote, secondsCovered } from "./feed";

const AT = Date.UTC(2026, 11, 2, 13, 13);
const feed = (over: Partial<LiveState>) => ({ ...initial, ...over });

describe("what scenes 1 and 2 say about the live feed (GS6)", () => {
  it("waits for a feed that has never opened, and says nothing while it runs", () => {
    expect(feedNote(feed({}))).toEqual({
      problem: false,
      text: "Waiting for the live service on this laptop.",
    });
    expect(feedNote(feed({ connected: true }))).toBeNull();
    expect(
      feedNote(feed({ connected: true, health: { kind: "health", at: AT, mode: "live" } })),
    ).toBeNull();
  });

  it("says when the feed stopped, and that the figures are from before then", () => {
    const note = feedNote(feed({ gap: { after: AT } }));
    expect(note?.problem).toBe(true);
    expect(note?.text).toContain("stopped after 13:13:00 UTC");
    expect(feedNote(feed({ gap: { after: 0 } }))?.text).toContain("before sending anything");
  });

  it("names the live service's own state: starting, paused for the quota, a failed call", () => {
    const health = (h: object) =>
      feedNote(feed({ connected: true, health: { kind: "health", at: AT, mode: "live", ...h } }));
    expect(health({ mode: "starting" })).toEqual({
      problem: false,
      text: "The live service is starting.",
    });
    expect(health({ paused_for_quota: true })?.text).toContain("starts again at 00:00 UTC");
    expect(health({ error: "ReadTimeout" })?.text).toContain("(ReadTimeout)");
  });

  it("names an earlier gap only under the lists of events", () => {
    const back = feed({ connected: true, gap: { after: AT } });
    expect(feedNote(back)).toBeNull();
    expect(feedNote(back, true)?.text).toBe(
      "The feed was interrupted after 13:13:00 UTC. Anything sent during the gap is missing here.",
    );
  });

  it("tells a full minute of transfers from the seconds received so far", () => {
    const every3s = (n: number) =>
      Array.from({ length: n }, (_, i) => ({ at: AT + i * 3_000, count: 1, bands: {} }));
    expect(secondsCovered([])).toBeNull();
    expect(secondsCovered(every3s(1))).toBe(1);
    expect(secondsCovered(every3s(8))).toBe(22);
    expect(secondsCovered(every3s(19))).toBe(55);
    expect(secondsCovered(every3s(20))).toBeNull(); // 58 seconds: a block short of the minute
  });
});
