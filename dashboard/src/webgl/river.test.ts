import { describe, expect, it } from "vitest";
import { rng } from "../data/sample";
import { BAND_SIZE, CROSSING_S, River } from "./river";

describe("the particle river (plan 7.3.2, 7.3.6)", () => {
  it("places one particle per transfer, sized by its band", () => {
    const river = new River(100, rng(1));
    expect(river.spawn({ "under 10": 3, "100,000 and over": 1 })).toBe(4);
    expect(river.inUse()).toBe(4);
    const sizes = [...river.size.slice(0, 4)];
    expect(sizes.filter((s) => s === Math.fround(BAND_SIZE["under 10"]))).toHaveLength(3);
    expect(sizes).toContain(Math.fround(BAND_SIZE["100,000 and over"]));
  });

  it("never holds more than its cap; the oldest particles are reused", () => {
    const river = new River(20_000, rng(2));
    river.spawn({ "10 to 1,000": 25_000 });
    expect(river.inUse()).toBe(20_000);
  });

  it("lets particles cross and leave, slower while a freeze chills the river", () => {
    const fast = new River(10, rng(3));
    const slow = new River(10, rng(3));
    fast.spawn({ "under 10": 10 });
    slow.spawn({ "under 10": 10 });
    fast.step(CROSSING_S * 0.5);
    slow.step(CROSSING_S * 0.5, 0.2);
    expect(Math.max(...fast.progress)).toBeGreaterThan(Math.max(...slow.progress));
    fast.step(CROSSING_S * 3);
    expect(fast.inUse()).toBe(0);
  });

  it("turns the middle of the river to ice when a freeze executes", () => {
    const river = new River(50, rng(4));
    river.spawn({ "under 10": 50 });
    river.step(CROSSING_S * 0.6);
    river.chill();
    const iced = [...river.progress].filter((p, i) => p >= 0.25 && p <= 0.75 && river.ice[i] === 1);
    expect(iced.length).toBeGreaterThan(0);
    expect([...river.ice].every((v, i) => v === 0 || (river.progress[i] ?? 0) >= 0.25)).toBe(true);
  });
});
