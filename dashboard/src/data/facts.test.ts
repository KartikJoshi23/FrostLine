import { describe, expect, it } from "vitest";
import plan from "../../../implementation-plan.md?raw";
import { fmtInt } from "../lib/format";
import { VOTE_WINDOW } from "./facts";

// Scene 3's figures, checked against their source (GS6): feature 1 in section 1 of the plan.
const feature1 = plan.split("\n").find((line) => line.startsWith("- **Feature 1.**")) ?? "";

describe("the vote window of scene 3", () => {
  it("gives the figures of feature 1 in the plan", () => {
    const [early, late] = VOTE_WINDOW.perBatch;
    const { matched, freezes, overallPerBatch, overallPerFreeze } = VOTE_WINDOW;
    expect(feature1).toContain(`matched ${fmtInt(matched)} of ${fmtInt(freezes)} freezes`);
    expect(feature1).toContain(`per freeze batch is ${overallPerBatch} minutes`);
    expect(feature1).toContain(`${early.minutes} minutes for ${early.years} batches`);
    expect(feature1).toContain(`${late.minutes} minutes for ${late.years}`);
    expect(feature1).toContain(`${overallPerFreeze} minutes overall`);
  });
});
