import { describe, expect, it } from "vitest";
import { type Box, MAX_BOXES, mergeBoxes } from "./reading";

const box = (x: number, y: number, w: number, h: number): Box => ({ x, y, w, h });

function overlap(a: Box, b: Box): boolean {
  return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}

describe("the boxes the backdrop keeps clear (PK2)", () => {
  it("grows each box by the clear space on every side", () => {
    expect(mergeBoxes([box(100, 100, 50, 20)], 16)).toEqual([box(84, 84, 82, 52)]);
  });

  it("joins lines of one paragraph, and keeps text far apart separate", () => {
    const lines = [box(0, 0, 300, 20), box(0, 26, 280, 20), box(0, 52, 120, 20)];
    const far = box(900, 600, 100, 20);
    const merged = mergeBoxes([...lines, far], 16);
    expect(merged).toHaveLength(2);
    expect(merged).toContainEqual(box(-16, -16, 332, 104));
    expect(merged).toContainEqual(box(884, 584, 132, 52));
  });

  it("never returns boxes that overlap, whatever the order", () => {
    const boxes = Array.from({ length: 60 }, (_, i) =>
      box((i * 137) % 1700, (i * 89) % 900, 40 + (i % 7) * 30, 18),
    );
    for (const order of [boxes, [...boxes].reverse()]) {
      const merged = mergeBoxes(order, 16);
      for (const [i, a] of merged.entries()) {
        for (const b of merged.slice(i + 1)) expect(overlap(a, b)).toBe(false);
      }
    }
  });

  it("covers every input box", () => {
    const boxes = [box(10, 10, 30, 10), box(500, 40, 80, 14), box(520, 70, 10, 10)];
    const merged = mergeBoxes(boxes, 8);
    for (const b of boxes) {
      expect(
        merged.some(
          (m) => m.x <= b.x && m.y <= b.y && m.x + m.w >= b.x + b.w && m.y + m.h >= b.y + b.h,
        ),
      ).toBe(true);
    }
  });

  it("keeps to the shaders' limit by joining the boxes whose union adds the least", () => {
    const grid = Array.from({ length: 40 }, (_, i) =>
      box((i % 8) * 220, Math.floor(i / 8) * 180, 60, 20),
    );
    const merged = mergeBoxes(grid, 16, MAX_BOXES);
    expect(merged.length).toBeLessThanOrEqual(MAX_BOXES);
    expect(
      mergeBoxes([box(0, 0, 10, 10), box(100, 0, 10, 10), box(1000, 0, 10, 10)], 0, 2),
    ).toEqual([box(0, 0, 110, 10), box(1000, 0, 10, 10)]);
  });

  it("leaves out empty boxes", () => {
    expect(mergeBoxes([box(0, 0, 0, 20), box(5, 5, 10, Number.NaN)], 16)).toEqual([]);
  });
});
