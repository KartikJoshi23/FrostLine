import { describe, expect, it } from "vitest";
import type { EvidenceEdge, EvidenceNode } from "../data/sample";
import {
  asOf,
  countText,
  dayText,
  edgeShown,
  inView,
  labelBox,
  labelOf,
  labelsThatFit,
  shownWallet,
} from "./evidence";

const FROZEN = "TFrostLineTestWa11etAAAAAAAAAAAAAA";
const OTHER = "TFrostLineTestWa11etBBBBBBBBBBBBBB";

// The graph the API serves (results.evidence): the centre, frozen at its vote (day 0), a
// neighbour frozen 40 days before it, a counterparty, and one wallet two steps out.
const node = (id: string, role: EvidenceNode["role"], frozenDay: number | null): EvidenceNode => ({
  id,
  role,
  label: role === "centre" ? "Frozen wallet" : "Counterparty",
  frozenDay,
  x: 0,
  y: 0,
});
const NODES = [
  node("n0", "centre", 0),
  node("n1", "frozen", -40),
  node("n2", "counterparty", null),
  node("n3", "counterparty", null),
];
const EDGES: EvidenceEdge[] = [
  { id: "e1", source: "n0", target: "n1", firstDay: -120 },
  { id: "e2", source: "n0", target: "n2", firstDay: -30 },
  { id: "e3", source: "n2", target: "n3", firstDay: -60 }, // public before n2 joins the view
];

describe("the as-of evidence graph of scene 9 (GS6)", () => {
  it("shows a wallet only once a public payment links it to the frozen wallet", () => {
    expect([...inView(NODES, EDGES, -180)]).toEqual(["n0"]);
    expect([...inView(NODES, EDGES, -120)].sort()).toEqual(["n0", "n1"]);
    expect([...inView(NODES, EDGES, -30)].sort()).toEqual(["n0", "n1", "n2", "n3"]);
    expect(inView([], EDGES, 0).size).toBe(0);
  });

  it("draws a payment once it is public and both its wallets are in view", () => {
    const view = inView(NODES, EDGES, -60);
    const e3 = EDGES[2] as EvidenceEdge;
    expect(edgeShown(e3, -60, view)).toBe(false); // n2 is not in view yet
    expect(edgeShown(e3, -30, inView(NODES, EDGES, -30))).toBe(true);
  });

  it("counts the wallets in view on the day, and those frozen by then", () => {
    const counts = (day: number) => {
      const { total, frozen } = asOf(NODES, EDGES, day);
      return [total, frozen];
    };
    expect(counts(-180)).toEqual([1, 0]);
    expect(counts(-100)).toEqual([2, 0]);
    expect(counts(-40)).toEqual([2, 1]);
    expect(counts(0)).toEqual([4, 2]);
  });

  it("says the day and the counts in words", () => {
    expect(dayText(0)).toBe("At the vote");
    expect(dayText(-1)).toBe("1 day before the vote");
    expect(dayText(-180)).toBe("180 days before the vote");
    expect(countText(1, 0)).toBe("1 wallet in view, 0 frozen by then.");
    expect(countText(4, 2)).toBe("4 wallets in view, 2 frozen by then.");
  });

  it("never draws an address as a label, and shows the centre's only when it is frozen", () => {
    const named = { ...node("n9", "counterparty", null), label: `Paid by ${OTHER}` };
    expect(labelOf(named)).toBe("Counterparty");
    expect(labelOf(NODES[1] as EvidenceNode)).toBe("Counterparty");
    expect(shownWallet(FROZEN, NODES)).toBe(FROZEN);
    expect(shownWallet(FROZEN, [node("n0", "centre", null)])).toBeNull();
    expect(shownWallet("not an address", NODES)).toBeNull();
    expect(shownWallet(undefined, NODES)).toBeNull();
  });
});

describe("the labels on the still drawing", () => {
  const at = (id: string, x: number, y: number, text = "Exchange-labelled service") => ({
    id,
    x,
    y,
    text,
  });

  it("keeps a label given earlier and drops a later one that would write over it", () => {
    const kept = labelsThatFit(
      [at("centre", 300, 200, "Frozen wallet (sample)"), at("a", 320, 210), at("b", 300, 120)],
      11,
    );
    expect(kept.map((l) => l.id)).toEqual(["centre", "b"]);
  });

  it("gives a label a box as wide as its text, with a little room around it", () => {
    const box = labelBox({ id: "a", x: 100, y: 50, text: "abcd" }, 10);
    expect(box.l).toBeCloseTo(84.4);
    expect(box.r).toBeCloseTo(115.6);
    expect([box.t, box.b]).toEqual([38, 54]);
  });

  it("keeps labels side by side when their boxes do not touch", () => {
    // "Exchange-labelled service" is 25 characters: about 160 pixels wide at 11 pixels.
    const kept = labelsThatFit([at("a", 100, 100), at("b", 270, 100), at("c", 100, 118)], 11);
    expect(kept.map((l) => l.id)).toEqual(["a", "b", "c"]);
  });

  it("drops a label whose box only grazes one kept before it", () => {
    const kept = labelsThatFit([at("a", 100, 100), at("b", 255, 100)], 11);
    expect(kept.map((l) => l.id)).toEqual(["a"]);
  });

  it("drops a label that would cover a wallet carrying a label", () => {
    const wallet = { l: 287, t: 213, r: 313, b: 239 }; // the frozen wallet, 13 pixels round
    const kept = labelsThatFit([at("a", 320, 225), at("b", 300, 120)], 11, [wallet]);
    expect(kept.map((l) => l.id)).toEqual(["b"]);
  });
});
