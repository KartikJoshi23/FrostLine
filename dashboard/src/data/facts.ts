// Published facts the scenes quote, each with where it comes from. These are not Test results.

/** Plan, section 1, feature 1: freezes matched to their votes on Tether's TRON multisig. */
export const VOTE_WINDOW = {
  source: "Plan, section 1, feature 1: our match of TRON freezes to their multisig votes [chain]",
  matched: 9328,
  freezes: 9357,
  perBatch: [
    { years: "2024–25", minutes: 103 },
    { years: "2026", minutes: 23 },
  ],
  overallPerBatch: 68,
  overallPerFreeze: 64,
} as const;

/** Plan 10.2: every results scene carries this sentence. */
export const STANDARD_SENTENCE =
  "A freeze is an issuer decision. This score measures resemblance to wallets frozen in the past. It is not evidence of wrongdoing.";

/** Plan 6.7: the four checks. "Strongest single number" stands for the plan's wording. */
export const CHECKS = [
  {
    n: 1,
    name: "Real",
    question: "Is there any signal against comparable wallets?",
    rule: "AUROC against Set B beats the strongest single number: lower 95% bound of the paired difference above zero, and p below 0.01 in a test that shuffles labels by batch.",
  },
  {
    n: 2,
    name: "Better",
    question: "Does it beat what a supervisor could do today?",
    rule: "At the same workload of 1,000 warnings a month, network-wide, it catches more later-frozen wallets early than the checklist and the strongest single number.",
  },
  {
    n: 3,
    name: "Useful",
    question: "Would a reviewer accept it?",
    rule: "Positive net benefit at a 4% threshold, at true prevalence, with the lower 95% bound above zero; shown across 1% to 10%.",
  },
  {
    n: 4,
    name: "Strong",
    question: "Does it survive the known traps?",
    rule: "Checks 1 and 2 also hold without released wallets, without listed wallets, without the largest batches, without balance features, on the Clean version, and in at least three of the four Test quarters.",
  },
] as const;

/** Plan 6.7: six verdicts, fixed in advance. Read from the top; the earliest row that fits. */
export const VERDICTS = [
  { when: "Check 1 fails at every lead time", sentence: "No early warning found." },
  {
    when: "Check 1 passes only under seven days",
    sentence: "It only works in the last seven days before the vote.",
  },
  {
    when: "Check 1 passes at seven days, check 2 fails",
    sentence: "It is real, but no better than a checklist.",
  },
  {
    when: "Checks 1 and 2 pass, check 3 fails",
    sentence: "It is real and better, but not useful at this scale.",
  },
  {
    when: "Checks 1 to 3 pass, check 4 fails",
    sentence: "It is promising, and we name the check that failed.",
  },
  { when: "All four checks pass", sentence: "Useful early warning." },
] as const;
