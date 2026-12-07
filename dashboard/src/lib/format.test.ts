import { describe, expect, it } from "vitest";
import {
  fmt1,
  fmt2,
  fmtDay,
  fmtDays,
  fmtInt,
  fmtInterval,
  fmtScore,
  fmtTimeOn,
  fmtWhen,
  shortSha,
} from "./format";

// Each kind of number is written one way in every scene (PK5).
describe("numbers", () => {
  it("writes counts with thousands separators", () => {
    expect(fmtInt(1000)).toBe("1,000");
    expect(fmtInt(925113)).toBe("925,113");
    expect(fmtInt(12.6)).toBe("13");
  });

  it("writes one and two decimals", () => {
    expect(fmt1(0.5)).toBe("0.5");
    expect(fmt1(12.345)).toBe("12.3");
    expect(fmt2(0.8)).toBe("0.80");
  });

  it("writes a small score with two significant figures, not as 0.00", () => {
    expect(fmtScore(0.96)).toBe("0.96");
    expect(fmtScore(0.0013)).toBe("0.0013");
    expect(fmtScore(0.004)).toBe("0.004");
    expect(fmtScore(0)).toBe("0.00");
  });

  it("writes an interval the same way everywhere", () => {
    expect(fmtInterval(2, 8, fmtInt)).toBe("95% interval 2 to 8");
    expect(fmtInterval(0.81, 0.875, fmt2)).toBe("95% interval 0.81 to 0.88");
  });
});

describe("dates and times", () => {
  it("writes the API's dates and times in UTC", () => {
    expect(fmtDay("2026-12-07")).toBe("7 Dec 2026");
    expect(fmtWhen("2026-12-07T19:40:12Z")).toBe("7 Dec 2026, 19:40 UTC");
  });

  it("writes a span of days with its year once when both days share it", () => {
    expect(fmtDays("2026-11-01", "2026-12-04")).toBe("1 Nov to 4 Dec 2026");
    expect(fmtDays("2026-12-28", "2027-01-04")).toBe("28 Dec 2026 to 4 Jan 2027");
    expect(fmtDays("not logged", "2026-12-04")).toBe("not logged to 4 Dec 2026");
  });

  it("writes a time on its own date without the date", () => {
    expect(fmtTimeOn("2026-12-07", "2026-12-07T23:00:00Z")).toBe("23:00 UTC");
    expect(fmtTimeOn("2026-12-07", "2026-12-08T01:10:00Z")).toBe("8 Dec 2026, 01:10 UTC");
  });

  it("shows a text that is not a date as it comes", () => {
    expect(fmtDay("not logged")).toBe("not logged");
    expect(fmtWhen("")).toBe("");
    expect(fmtTimeOn("2026-12-07", "soon")).toBe("soon");
  });

  it("shortens a hash to 12 hex digits", () => {
    expect(shortSha("e945710fecdce3abacd03f6e596d403e")).toBe("e945710fecdc…");
    expect(shortSha("e945")).toBe("e945");
  });
});
