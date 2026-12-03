import { describe, expect, it } from "vitest";
import { CHECKS, STANDARD_SENTENCE, VERDICTS } from "../data/facts";
import { bannedWords, neverFrozen } from "./checks";

const FROZEN = "TFrostLineTestWa11etAAAAAAAAAAAAAA";
const OTHER = "TFrostLineTestWa11etBBBBBBBBBBBBBB";

describe("the never-frozen check (plan 7.3.5, 7.3.6)", () => {
  it("finds a full address that is not a frozen wallet", () => {
    expect(neverFrozen(`frozen ${FROZEN}, other ${OTHER} and T…BBBB`, [FROZEN])).toEqual([OTHER]);
    expect(neverFrozen(`only ${FROZEN}`, [FROZEN])).toEqual([]);
  });
});

describe("the wording check (plan 10.2)", () => {
  it("catches each word the plan bans", () => {
    const said = [
      "a known launderer",
      "criminals",
      "an illicit wallet",
      "is suspicious",
      "it is laundering",
      "the probability of crime",
      "guilty",
      "a risk of crime",
      "a clean wallet",
      "an innocent wallet",
      "legitimate",
      "cleared by the issuer",
      "a false positive",
      "wrongly frozen",
      "cashed out",
      "we knew",
      "we predicted it",
      "accused",
      "charged",
      "the first tool",
      "the only one",
      "the best model",
      "this wallet is safe",
    ];
    for (const text of said) expect(bannedWords(text), text).not.toEqual([]);
  });

  it("allows the plan's own wording", () => {
    const allowed = [
      STANDARD_SENTENCE,
      "A simulated innocent wallet receives planted payments.",
      "released by the issuer",
      "resembles wallets that were later frozen",
      "not enough history to score",
      "on our sealed list since 5 December 2026",
      "a public vote to freeze started",
      "the Clean version",
      ...CHECKS.flatMap((c) => [c.name, c.question, c.rule]),
      ...VERDICTS.flatMap((v) => [v.when, v.sentence]),
    ];
    for (const text of allowed) expect(bannedWords(text), text).toEqual([]);
  });
});
