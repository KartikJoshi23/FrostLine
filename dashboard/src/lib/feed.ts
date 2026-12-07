// What scenes 1 and 2 say about the live feed (GS6): waiting for it, starting, paused for the
// quota, failing, stopped or interrupted, so no figure is shown as current when it is not. Pure,
// so each state is tested without a browser.

import { type LiveState, WINDOW_MS } from "../store/live";
import { utcTime } from "./format";

const ONE_BLOCK_MS = 3_000; // TRON makes a block every 3 seconds

export interface FeedNote {
  problem: boolean; // the figures may be out of date or incomplete
  text: string;
}

type Feed = Pick<LiveState, "connected" | "gap" | "health">;

/** One line on the state of the feed, or null when it is running normally. With history (scene
 * 2's lists of events), an earlier interruption is named too: what came during it is missing. */
export function feedNote({ connected, gap, health }: Feed, history = false): FeedNote | null {
  if (!connected) {
    if (!gap) return { problem: false, text: "Waiting for the live service on this laptop." };
    return {
      problem: true,
      text: gap.after
        ? `The live feed stopped after ${utcTime(gap.after)}: what is shown is from before then. The dashboard keeps trying to reconnect.`
        : "The live feed stopped before sending anything. The dashboard keeps trying to reconnect.",
    };
  }
  if (health?.mode === "starting") return { problem: false, text: "The live service is starting." };
  if (health?.paused_for_quota) {
    return {
      problem: true,
      text: "Paused: the live service has used today's TronGrid calls. It starts again at 00:00 UTC.",
    };
  }
  if (health?.error) {
    return {
      problem: true,
      text: `The live service's last call to TronGrid failed (${health.error}). It tries again by itself.`,
    };
  }
  if (history && gap) {
    return {
      problem: true,
      text: gap.after
        ? `The feed was interrupted after ${utcTime(gap.after)}. Anything sent during the gap is missing here.`
        : "The feed was interrupted once. Anything sent during the gap is missing here.",
    };
  }
  return null;
}

/** How many seconds of the last minute the counts cover, or null when they cover all of it. Each
 * message counts one second of block time, and a block comes every 3 seconds, so a full minute
 * spans at least 57 seconds from the oldest message kept to the latest. */
export function secondsCovered(perSecond: LiveState["perSecond"]): number | null {
  if (perSecond.length === 0) return null;
  const times = perSecond.map((x) => x.at);
  const span = Math.max(...times) - Math.min(...times) + 1_000;
  return span >= WINDOW_MS - ONE_BLOCK_MS ? null : Math.round(span / 1_000);
}
