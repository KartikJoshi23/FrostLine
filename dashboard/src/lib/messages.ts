// The live service's messages (plan 7.2, 7.3.4), checked with Zod before they reach the store.
// They never carry a score; transfers come only as counts and amount bands; a vote shows its
// target in short form; a full address appears only once a freeze has executed (10.1).
// The objects are strict: a message with any field the live service does not send (a score, an
// address in a transfer batch) fails the check and is dropped.

import { z } from "zod";

const base = {
  at: z.number().int(),
  recorded: z.boolean().optional(),
  badge: z.string().optional(),
};
const fullAddress = z.string().regex(/^T[1-9A-HJ-NP-Za-km-z]{33}$/);
const shortAddress = z.string().regex(/^(T…[1-9A-HJ-NP-Za-km-z]{4}|unknown)$/);

export const BANDS = ["under 10", "10 to 1,000", "1,000 to 100,000", "100,000 and over"] as const;

export const Block = z.strictObject({
  kind: z.literal("block"),
  ...base,
  number: z.number().int(),
});
export const Transfers = z.strictObject({
  kind: z.literal("transfers"),
  ...base,
  count: z.number().int().nonnegative(),
  bands: z.partialRecord(z.enum(BANDS), z.number().int().nonnegative()),
});
export const Vote = z.strictObject({
  kind: z.literal("vote"),
  ...base,
  stage: z.enum(["proposed", "signed", "executed"]),
  proposal: z.string(),
  action: z.string(),
  target: shortAddress,
  block: z.number().int(),
});
const Lists = z.union([
  z.strictObject({ status: z.literal("no lists yet") }),
  z.strictObject({ status: z.literal("not on our lists") }),
  z.strictObject({
    status: z.literal("on our list"),
    since: z.string(),
    daysBeforeVote: z.number().nullable(), // null when the vote's time is not known
  }),
]);
export const Freeze = z.strictObject({
  kind: z.literal("freeze"),
  ...base,
  wallet: fullAddress,
  tx: z.string(),
  block: z.number().int(),
  lists: Lists,
});
export const Release = z.strictObject({
  kind: z.literal("release"),
  ...base,
  wallet: fullAddress,
  tx: z.string(),
  block: z.number().int(),
});
export const Destroy = z.strictObject({
  kind: z.literal("destroy"),
  ...base,
  wallet: fullAddress,
  tx: z.string(),
  block: z.number().int(),
  usdt: z.number().optional(),
});
export const TrialReveal = z.strictObject({
  kind: z.literal("trial_reveal"),
  ...base,
  wallet: fullAddress,
  listDate: z.string(),
  root: z.string(),
  frozenUtc: z.string(),
});
export const Health = z.strictObject({
  kind: z.literal("health"),
  ...base,
  mode: z.enum(["live", "recorded", "starting"]),
  calls_today: z.number().int().optional(),
  calls_left_today: z.number().int().optional(),
  paused_for_quota: z.boolean().optional(),
  last_block: z.number().int().optional(),
  error: z.string().optional(),
});

export const Message = z.discriminatedUnion("kind", [
  Block,
  Transfers,
  Vote,
  Freeze,
  Release,
  Destroy,
  TrialReveal,
  Health,
]);
export type Message = z.infer<typeof Message>;
export type FreezeEvent =
  | z.infer<typeof Freeze>
  | z.infer<typeof Release>
  | z.infer<typeof Destroy>;
export type Band = (typeof BANDS)[number];
export type Bands = Partial<Record<Band, number>>;

/** A message as the stream sends it, or null when it does not pass the schema. */
export function parse(data: string): Message | null {
  try {
    const result = Message.safeParse(JSON.parse(data));
    return result.success ? result.data : null;
  } catch {
    return null;
  }
}
