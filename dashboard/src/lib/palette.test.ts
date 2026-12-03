import { describe, expect, it } from "vitest";
import css from "../styles.css?raw";
import {
  BACKGROUNDS,
  closestRoles,
  contrast,
  distance,
  MIN_SEPARATION,
  PALETTE,
  ROLES,
  TEXT,
  TEXT_CONTRAST,
  VISION,
} from "./palette";

describe("palette validator (plan 7.3.3)", () => {
  it("measures contrast as WCAG does", () => {
    expect(contrast("#ffffff", "#000000")).toBeCloseTo(21, 5);
    expect(contrast("#777777", "#ffffff")).toBeCloseTo(4.48, 2);
  });

  it("keeps text and role colours at WCAG AA on every night background", () => {
    for (const bg of BACKGROUNDS) {
      for (const colour of [...TEXT, ...ROLES]) {
        expect(contrast(PALETTE[colour], PALETTE[bg]), `${colour} on ${bg}`).toBeGreaterThanOrEqual(
          TEXT_CONTRAST,
        );
      }
    }
  });

  it("keeps every pair of roles apart under each kind of vision", () => {
    for (const vision of VISION) {
      const { pair, distance: d } = closestRoles(vision);
      expect(d, `${vision}: ${pair.join(" and ")}`).toBeGreaterThanOrEqual(MIN_SEPARATION);
    }
  });

  it("would have failed on the starting values it replaced", () => {
    expect(contrast("#5c6a85", PALETTE.night700)).toBeLessThan(TEXT_CONTRAST);
    expect(distance("#8be9ff", PALETTE.aurora, "tritanopia")).toBeLessThan(MIN_SEPARATION);
  });

  it("matches the colour tokens in styles.css", () => {
    const tokens: Record<string, keyof typeof PALETTE> = {
      "night-900": "night900",
      "night-800": "night800",
      "night-700": "night700",
      snow: "snow",
      mist: "mist",
      steel: "slate",
      freeze: "ice",
      flow: "aurora",
      warning: "amber",
      vote: "violet",
      block: "coral",
    };
    for (const [token, colour] of Object.entries(tokens)) {
      expect(css, token).toContain(`--color-${token}: ${PALETTE[colour]};`);
    }
  });
});
