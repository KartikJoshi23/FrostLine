// The live state the scenes read (plan 7.3.4: TanStack Query for server data, Zustand for view
// state). reduce() is pure, so the rules it keeps are tested without a browser.

import { create } from "zustand";
import type { Bands, FreezeEvent, Message } from "../lib/messages";

export type VoteEvent = Extract<Message, { kind: "vote" }>;
export type Health = Extract<Message, { kind: "health" }>;
export type RevealEvent = Extract<Message, { kind: "trial_reveal" }>;

export interface LiveState {
  connected: boolean;
  /** Set when an open link to the live service drops, with the time of the latest message before
   * the drop (0 if none came): the scenes say the feed stopped, or that it has a gap (GS6). */
  gap: { after: number } | null;
  lastAt: number; // the time of the latest message, whatever its kind
  health: Health | null;
  badge: string | null; // "Recorded on …": set by any recorded message, shown at all times
  lastBlock: number;
  blockPulses: number; // one more for each new block: the pulse ring listens to it
  perSecond: { at: number; count: number; bands: Bands }[]; // the last 60 seconds
  pending: { count: number; bands: Bands }[]; // batches the particle river has not drawn yet
  votes: VoteEvent[];
  freezes: FreezeEvent[];
  reveals: RevealEvent[];
  frozen: string[]; // wallets Tether has frozen: no other full address may appear on the page
  chill: number; // one more for each executed freeze: the river slows and frosts
}

export const initial: LiveState = {
  connected: false,
  gap: null,
  lastAt: 0,
  health: null,
  badge: null,
  lastBlock: 0,
  blockPulses: 0,
  perSecond: [],
  pending: [],
  votes: [],
  freezes: [],
  reveals: [],
  frozen: [],
  chill: 0,
};

export const WINDOW_MS = 60_000;
export const KEEP_EVENTS = 50;
export const KEEP_PENDING = 30;

function addOnce(list: string[], wallet: string): string[] {
  return list.includes(wallet) ? list : [...list, wallet];
}

function badgeAfter(state: LiveState, m: Message): string | null {
  if (m.recorded || (m.kind === "health" && m.mode === "recorded")) {
    return m.badge ?? state.badge ?? "Recorded (date not given)";
  }
  if (m.kind === "health" && m.mode === "live") return null;
  return state.badge;
}

export function reduce(state: LiveState, m: Message): LiveState {
  const badge = badgeAfter(state, m);
  const lastAt = Math.max(state.lastAt, m.at);
  const s = badge === state.badge && lastAt === state.lastAt ? state : { ...state, badge, lastAt };
  switch (m.kind) {
    case "health":
      return { ...s, health: m };
    case "block":
      return m.number > s.lastBlock
        ? { ...s, lastBlock: m.number, blockPulses: s.blockPulses + 1 }
        : s;
    case "transfers": {
      const latest = Math.max(m.at, s.perSecond.at(-1)?.at ?? 0);
      const perSecond = [...s.perSecond, { at: m.at, count: m.count, bands: m.bands }].filter(
        (x) => x.at > latest - WINDOW_MS,
      );
      const pending = [...s.pending, { count: m.count, bands: m.bands }].slice(-KEEP_PENDING);
      return { ...s, perSecond, pending };
    }
    case "vote":
      return { ...s, votes: [m, ...s.votes].slice(0, KEEP_EVENTS) };
    case "freeze":
    case "release":
    case "destroy":
      return {
        ...s,
        frozen: addOnce(s.frozen, m.wallet),
        freezes: [m, ...s.freezes].slice(0, KEEP_EVENTS),
        chill: m.kind === "freeze" ? s.chill + 1 : s.chill,
      };
    case "trial_reveal":
      return {
        ...s,
        frozen: addOnce(s.frozen, m.wallet),
        reveals: [m, ...s.reveals].slice(0, KEEP_EVENTS),
      };
  }
}

/** The link to the live service opening or dropping. A drop of an open link is a gap. */
export function linkChange(state: LiveState, on: boolean): Pick<LiveState, "connected" | "gap"> {
  if (on) return { connected: true, gap: state.gap };
  return { connected: false, gap: state.connected ? { after: state.lastAt } : state.gap };
}

/** USDT transfers in the last minute of block time. */
export function perMinute(perSecond: LiveState["perSecond"]): number {
  return perSecond.reduce((sum, x) => sum + x.count, 0);
}

/** The same minute, by amount band. */
export function bandsPerMinute(perSecond: LiveState["perSecond"]): Bands {
  const out: Bands = {};
  for (const x of perSecond) {
    for (const [band, n] of Object.entries(x.bands) as [keyof Bands, number][]) {
      out[band] = (out[band] ?? 0) + n;
    }
  }
  return out;
}

interface Store extends LiveState {
  receive: (m: Message) => void;
  setConnected: (on: boolean) => void;
  takePending: () => LiveState["pending"];
  reset: () => void;
}

export const useLive = create<Store>((set, get) => ({
  ...initial,
  receive: (m) => set((s) => reduce(s, m)),
  setConnected: (on) => set((s) => linkChange(s, on)),
  takePending: () => {
    const p = get().pending;
    if (p.length) set({ pending: [] });
    return p;
  },
  reset: () => set(initial),
}));
