import { describe, expect, it } from "vitest";
import { appear, clipPane, FADE_S, MAX_PANES, type Pane, pickPanes } from "./panes";

const pane = (x: number, y: number, w: number, h: number, a = 1): Pane => ({
  x,
  y,
  w,
  h,
  r: 20,
  a,
});

describe("a pane's frost comes in", () => {
  it("not at all before its start, fully after FADE_S, and smoothly between", () => {
    expect(appear(9, 10)).toBe(0);
    expect(appear(10, 10)).toBe(0);
    expect(appear(10 + FADE_S / 2, 10)).toBeCloseTo(0.5);
    expect(appear(10 + FADE_S, 10)).toBe(1);
    expect(appear(99, 10)).toBe(1);
    const steps = [0.1, 0.2, 0.3, 0.4].map((t) => appear(10 + t, 10));
    expect([...steps].sort((a, b) => a - b)).toEqual(steps);
  });
});

describe("the panes sent to the shaders", () => {
  it("leave out panes off screen, too small to see, or not come in yet", () => {
    const shown = pickPanes(
      [
        pane(100, 100, 300, 200),
        pane(-400, 100, 300, 200), // left of the screen
        pane(100, 1100, 300, 200), // below it
        pane(100, 100, 1, 200), // a line, not a pane
        pane(500, 100, 300, 200, 0), // waiting for its delay
      ],
      1920,
      1080,
    );
    expect(shown).toEqual([pane(100, 100, 300, 200)]);
  });

  it("keep the largest first and no more than the shaders hold", () => {
    const many = Array.from({ length: MAX_PANES + 4 }, (_, i) => pane(i * 10, 0, 50 + i, 50));
    const shown = pickPanes(many, 1920, 1080);
    expect(shown).toHaveLength(MAX_PANES);
    expect(shown[0]?.w).toBe(50 + MAX_PANES + 3);
    const areas = shown.map((p) => p.w * p.h);
    expect([...areas].sort((a, b) => b - a)).toEqual(areas);
  });
});

describe("a pane in a page that scrolls", () => {
  const page = { x: 0, y: 80, w: 1366, h: 688 };

  it("keeps its frost inside the page's box, its corners no rounder than it is high", () => {
    expect(clipPane(pane(24, 300, 400, 200), page)).toEqual(pane(24, 300, 400, 200));
    expect(clipPane(pane(24, 60, 400, 200), page)).toEqual(pane(24, 80, 400, 180));
    expect(clipPane(pane(24, 50, 400, 40), page)).toEqual({ ...pane(24, 80, 400, 10), r: 5 });
  });

  it("has none once it has scrolled out of the box", () => {
    expect(clipPane(pane(24, -300, 400, 200), page)).toBeNull();
    expect(clipPane(pane(24, 768, 400, 200), page)).toBeNull();
  });
});
