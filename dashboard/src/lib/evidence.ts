// Scene 9's as-of reading of the evidence graph (plan 3.7; GS6). On each day of the slider only
// what was public by then is drawn and counted: the frozen wallet at the centre, the wallets a
// payment public by then links to it, and each freeze from its own day. Neighbours are named by
// role, never by address; the one full address shown is the centre's, a wallet Tether froze.

import type { EvidenceEdge, EvidenceNode, NodeRole } from "../data/sample";
import { isTronAddress } from "./address";

export function frozenBy(n: EvidenceNode, day: number): boolean {
  return n.frozenDay !== null && n.frozenDay <= day;
}

/** The ids of the wallets in view on a day: the centre, and every wallet that payments public
 * by then link to it, directly or through other wallets in view. */
export function inView(nodes: EvidenceNode[], edges: EvidenceEdge[], day: number): Set<string> {
  const centre = nodes.find((n) => n.role === "centre");
  const seen = new Set<string>(centre ? [centre.id] : []);
  const open = edges.filter((e) => e.firstDay <= day);
  for (let grew = seen.size > 0; grew; ) {
    grew = false;
    for (const e of open) {
      const a = seen.has(e.source);
      if (a !== seen.has(e.target)) {
        seen.add(a ? e.target : e.source);
        grew = true;
      }
    }
  }
  return seen;
}

/** A payment is drawn once it is public and both its wallets are in view. */
export function edgeShown(e: EvidenceEdge, day: number, view: Set<string>): boolean {
  return e.firstDay <= day && view.has(e.source) && view.has(e.target);
}

/** The figures under the slider: wallets in view on the day, and how many of them were frozen. */
export function asOf(
  nodes: EvidenceNode[],
  edges: EvidenceEdge[],
  day: number,
): { view: Set<string>; total: number; frozen: number } {
  const view = inView(nodes, edges, day);
  const shown = nodes.filter((n) => view.has(n.id));
  return { view, total: shown.length, frozen: shown.filter((n) => frozenBy(n, day)).length };
}

/** The slider's day in words; day 0 is the vote on the centre wallet. */
export function dayText(day: number): string {
  const n = Math.round(-day);
  if (n <= 0) return "At the vote";
  return n === 1 ? "1 day before the vote" : `${n} days before the vote`;
}

export function countText(total: number, frozen: number): string {
  return `${total} ${total === 1 ? "wallet" : "wallets"} in view, ${frozen} frozen by then.`;
}

const ROLE_WORD: Record<NodeRole, string> = {
  centre: "Frozen wallet",
  frozen: "Frozen counterparty",
  exchange: "Exchange-labelled service",
  counterparty: "Counterparty",
};

const ADDRESS_IN = /T[1-9A-HJ-NP-Za-km-z]{33}/;

/** A wallet's label on the graph, which never holds an address: a label that does is replaced
 * by the wallet's role. The graph draws its labels on a canvas, out of reach of the page's
 * text checks, so the rule is kept here. */
export function labelOf(n: EvidenceNode): string {
  return ADDRESS_IN.test(n.label) ? ROLE_WORD[n.role] : n.label;
}

/** The centre's address, shown only when it is a TRON address and the centre is frozen. */
export function shownWallet(wallet: string | undefined, nodes: EvidenceNode[]): string | null {
  const centre = nodes.find((n) => n.role === "centre");
  return wallet && isTronAddress(wallet) && centre && centre.frozenDay !== null ? wallet : null;
}
