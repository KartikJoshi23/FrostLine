// Two checks the dashboard must pass (plan 7.3.5, 7.3.6, 10.2):
// - the never-frozen check: no full address on the page unless Tether has frozen that wallet;
// - the wording check: none of the banned words of plan 10.2 in the dashboard's text.

const ADDRESS = /T[1-9A-HJ-NP-Za-km-z]{33}/g;

/** Full addresses in a text that are not among the frozen wallets. */
export function neverFrozen(text: string, frozen: Iterable<string>): string[] {
  const allowed = new Set(frozen);
  return [...new Set(text.match(ADDRESS) ?? [])].filter((a) => !allowed.has(a));
}

// Plan 10.2, "Do not say". "innocent" is allowed only for the simulated wallet of D3, so the
// check allows "simulated innocent wallet" and nothing else.
export const BANNED: [RegExp, string][] = [
  [/\blaunderers?\b/i, "launderer"],
  [/\bcriminals?\b/i, "criminal"],
  [/\billicit\b/i, "illicit"],
  [/\bsuspicious\b/i, "suspicious"],
  [/\bis laundering\b/i, "is laundering"],
  [/\bprobability of crime\b/i, "probability of crime"],
  [/\bguilt(y)?\b/i, "guilt"],
  [/\brisk of crime\b/i, "risk of crime"],
  [/\bclean wallets?\b/i, "clean wallet"],
  [/(?<!simulated )\binnocent\b/i, "innocent"],
  [/\blegitimate\b/i, "legitimate"],
  [/\bcleared\b/i, "cleared"],
  [/\bfalse positives?\b/i, "false positive"],
  [/\bwrongly frozen\b/i, "wrongly frozen"],
  [/\bcashed out\b/i, "cashed out"],
  [/\bwe knew\b/i, "we knew"],
  [/\bwe predicted\b/i, "we predicted"],
  [/\baccused\b/i, "accused"],
  [/\bcharged\b/i, "charged"],
  [/\bthe (first|only|best)\b/i, "first, only, best"],
  [/\bsafe\b/i, "safe"],
];

export function bannedWords(text: string): string[] {
  return BANNED.filter(([pattern]) => pattern.test(text)).map(([, name]) => name);
}
