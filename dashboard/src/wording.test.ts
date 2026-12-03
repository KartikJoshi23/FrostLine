// The banned-words check also scans the dashboard's own text (plan 7.3.5, 10.2), and no source
// file may hold a full address: the dashboard shows one only when a frozen wallet arrives from
// the live service (10.1). Code, comments and copy are all scanned; the word list itself and the
// tests that try banned words are left out.

import { describe, expect, it } from "vitest";
import { bannedWords } from "./lib/checks";

const FILES = import.meta.glob(["./**/*.{ts,tsx,css}", "!./**/*.test.ts", "!./lib/checks.ts"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

const ADDRESS = /T[1-9A-HJ-NP-Za-km-z]{33}/;

describe("the dashboard's own text", () => {
  it("is scanned at all", () => {
    expect(Object.keys(FILES).length).toBeGreaterThan(20);
  });

  it("uses none of the banned words", () => {
    for (const [file, text] of Object.entries(FILES)) expect(bannedWords(text), file).toEqual([]);
  });

  it("holds no full address", () => {
    for (const [file, text] of Object.entries(FILES)) expect(ADDRESS.test(text), file).toBe(false);
  });

  it("says that sample data are not results wherever sample data are drawn", () => {
    for (const [file, text] of Object.entries(FILES)) {
      if (
        file.startsWith("./scenes/") &&
        /use(LeadTimes|Replay|HonestCounts|StarMap|Evidence|Framing)\(/.test(text)
      ) {
        expect(text, file).toMatch(/sample=\{/);
      }
    }
  });
});
