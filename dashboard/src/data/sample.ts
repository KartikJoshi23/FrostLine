// Sample data for the results scenes, made up so the dashboard can be built and tested before
// there are results. It is not a result of any kind: results exist only after the analysis lock
// and the Test run (plan 6.6), and then come from the read-only API (7.1). Every scene that draws
// these numbers says "Sample data — not results".
//
// Nothing here stands for a real wallet: there are no addresses and no wallet identifiers, and
// comparison wallets are anonymous points (plan 10.1, rule 4). The numbers come from a seeded
// generator, so every run and every screenshot draws the same picture.

export const SAMPLE_LABEL = "Sample data — not results";
export const SOME_SAMPLE_LABEL = "Some panels: sample data — not results";

export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function gauss(r: () => number): number {
  const u = Math.max(r(), 1e-9);
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * r());
}

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));

export interface Interval {
  mid: number;
  lo: number | null; // null when the result has no interval
  hi: number | null;
}

const around = (mid: number, half: number): Interval => ({ mid, lo: mid - half, hi: mid + half });

// --- Scene 4: lead-time curves at the eight moments (plan 2.6), and the replay ------------------

export const MOMENTS = [
  { key: "90d", label: "90 days" },
  { key: "60d", label: "60 days" },
  { key: "30d", label: "30 days" },
  { key: "14d", label: "14 days" },
  { key: "7d", label: "7 days" },
  { key: "3d", label: "3 days" },
  { key: "1d", label: "1 day" },
  { key: "1h", label: "1 hour" },
] as const;

export interface LeadTimeRow {
  moment: string;
  label: string;
  model: Interval | null;
  single: Interval | null;
  checklist: Interval | null;
}

export function leadTimes(): LeadTimeRow[] {
  return MOMENTS.map((m, i) => {
    const f = i / (MOMENTS.length - 1);
    return {
      moment: m.key,
      label: m.label,
      model: around(0.62 + 0.24 * f ** 1.4, 0.035),
      single: around(0.56 + 0.13 * f ** 1.2, 0.03),
      checklist: around(0.54 + 0.1 * f, 0.03),
    };
  });
}

/** The warning line on the replay's resemblance axis (sample). */
export const LINE = 0.8;
export const REPLAY_DAYS = 90;

export interface ReplayPoint {
  id: string;
  later: boolean; // a later-frozen wallet, or an anonymous comparison wallet
  x: number; // place across the strip, 0 to 1
  path: (number | null)[]; // resemblance at 0, 1, … days before the vote; null: not scored
}

/** Scene 4's strip: the warning line, the days it covers, and the points. */
export interface ReplayData {
  line: number;
  days: number;
  points: ReplayPoint[];
}

export function replayData(): ReplayData {
  return { line: LINE, days: REPLAY_DAYS, points: replay() };
}

export function replay(): ReplayPoint[] {
  const r = rng(4);
  const points: ReplayPoint[] = [];
  for (let i = 0; i < 18; i++) {
    const onset = 4 + r() * 60;
    const base = 0.3 + r() * 0.25;
    const peak = i % 6 === 5 ? 0.62 + r() * 0.12 : 0.83 + r() * 0.14;
    const path = Array.from({ length: REPLAY_DAYS + 1 }, (_, d) => {
      const rise = 1 / (1 + Math.exp((d - onset) / 4));
      return clamp01(base + (peak - base) * rise + gauss(r) * 0.012);
    });
    points.push({ id: `f${i}`, later: true, x: 0.04 + 0.92 * r(), path });
  }
  for (let i = 0; i < 140; i++) {
    const level = clamp01(0.22 + gauss(r) * 0.11 + (i < 3 ? 0.5 : 0));
    let drift = 0;
    const path = Array.from({ length: REPLAY_DAYS + 1 }, () => {
      drift = drift * 0.9 + gauss(r) * 0.01;
      return clamp01(level + drift);
    });
    points.push({ id: `c${i}`, later: false, x: r(), path });
  }
  return points;
}

// --- Scene 5: per 1,000 warnings, at lines set for 100, 500 and 1,000 warnings a month ----------

export const VIEWS = [100, 500, 1000] as const;
export type WarningsAMonth = (typeof VIEWS)[number];

export interface HonestCount {
  right: Interval | null;
  early: Interval | null;
  wrong: Interval | null;
}

export type HonestCounts = Partial<Record<"100" | "500" | "1000", HonestCount>>;

export function honestCounts(): HonestCounts {
  return {
    100: {
      right: { mid: 96, lo: 62, hi: 131 },
      early: { mid: 70, lo: 41, hi: 99 },
      wrong: { mid: 904, lo: 869, hi: 938 },
    },
    500: {
      right: { mid: 58, lo: 43, hi: 74 },
      early: { mid: 41, lo: 29, hi: 54 },
      wrong: { mid: 942, lo: 926, hi: 957 },
    },
    1000: {
      right: { mid: 41, lo: 30, hi: 53 },
      early: { mid: 29, lo: 20, hi: 39 },
      wrong: { mid: 959, lo: 947, hi: 970 },
    },
  };
}

// --- Scene 6: Set A and Set B; the freeze-type grid; the map of frozen wallets ------------------

export const SETS = [
  { key: "A", name: "Set A: population", auroc: around(0.9, 0.03) },
  { key: "B", name: "Set B: look-alike", auroc: around(0.72, 0.05) },
] as const;

export const TYPES = ["Lists", "Scams", "Undone"] as const;
export type FreezeType = (typeof TYPES)[number];

/** AUROC when learning on the row's type and testing on the column's. */
export const TYPE_GRID: number[][] = [
  [0.81, 0.66, 0.6],
  [0.63, 0.78, 0.61],
  [0.58, 0.6, 0.7],
];

export interface StarPoint {
  id: string;
  type: string | null;
  x: number;
  y: number;
}

export interface TypeGridData {
  types: string[];
  grid: (number | null)[][];
}

export function typeGrid(): TypeGridData {
  return { types: [...TYPES], grid: TYPE_GRID };
}

export function starMap(): StarPoint[] {
  const r = rng(6);
  const centres: Record<FreezeType, [number, number]> = {
    Lists: [0.3, 0.38],
    Scams: [0.64, 0.34],
    Undone: [0.5, 0.7],
  };
  return Array.from({ length: 240 }, (_, i) => {
    const type = TYPES[i % 3] as FreezeType;
    const [cx, cy] = centres[type];
    return { id: `s${i}`, type, x: clamp01(cx + gauss(r) * 0.12), y: clamp01(cy + gauss(r) * 0.1) };
  });
}

// --- Scene 7: the cost-to-frame test (plan 5.3), aggregates only ------------------------------

export const VERSIONS = ["Full", "Clean", "Owner-only"] as const;
export type Version = (typeof VERSIONS)[number];
export const BUDGETS = ["Fees only", "10 USDT", "100 USDT", "1,000 USDT", "10,000 USDT"] as const;

/** Share of comparison wallets below the line pushed over it, per budget. */
export const FRAMED: Record<Version, number[]> = {
  Full: [0.03, 0.11, 0.34, 0.61, 0.83],
  Clean: [0, 0.01, 0.07, 0.26, 0.55],
  "Owner-only": [0, 0, 0.01, 0.02, 0.04],
};

/** Median cost to push one over the line, in USDT; null when 10,000 USDT is not enough. */
export const MEDIAN_COST: Record<Version, number | null> = {
  Full: 140,
  Clean: 2600,
  "Owner-only": null,
};

/** Median resemblance of the simulated wallets after 0 to 8 planted payments of 10 USDT. */
export const METER: Record<Version, number[]> = {
  Full: [0.18, 0.31, 0.45, 0.58, 0.69, 0.77, 0.83, 0.87, 0.9],
  Clean: [0.18, 0.19, 0.21, 0.24, 0.27, 0.31, 0.34, 0.37, 0.4],
  "Owner-only": [0.18, 0.18, 0.18, 0.19, 0.19, 0.19, 0.2, 0.2, 0.2],
};

// --- Scene 9: the as-of graph around one frozen wallet -----------------------------------------

export type NodeRole = "centre" | "frozen" | "exchange" | "counterparty";

export interface EvidenceNode {
  id: string;
  role: NodeRole;
  label: string;
  frozenDay: number | null; // days before the vote when Tether froze it (negative), or null
  x: number;
  y: number;
}

export interface EvidenceEdge {
  id: string;
  source: string;
  target: string;
  firstDay: number; // when the two first transacted, days before the vote (negative)
}

export const EVIDENCE_FROM = -180;

const ROLE_LABEL: Record<NodeRole, string> = {
  centre: "Frozen wallet (sample)",
  frozen: "Frozen counterparty",
  exchange: "Exchange-labelled service",
  counterparty: "Counterparty",
};

export interface EvidenceGraph {
  nodes: EvidenceNode[];
  edges: EvidenceEdge[];
  start: number;
}

/** A note by the AI helpers on the frozen wallet, served only once a person said yes (plan 3.8).
 * The sample has none: a made-up note would read as a real one. */
export interface EvidenceNote {
  text: string;
  asOf: string;
  model: string;
  source: "model" | "template";
}

export function evidence(): EvidenceGraph {
  const r = rng(9);
  const nodes: EvidenceNode[] = [
    { id: "n0", role: "centre", label: ROLE_LABEL.centre, frozenDay: 0, x: 0, y: 0 },
  ];
  const edges: EvidenceEdge[] = [];
  // Roles spread round the ring, so labels do not sit on top of one another.
  const frozenAt: Record<number, number> = { 2: -150, 6: -96, 10: -61, 15: -33, 19: -12 };
  const exchanges = new Set([4, 12, 21]);
  for (let i = 1; i <= 22; i++) {
    const role: NodeRole =
      i in frozenAt ? "frozen" : exchanges.has(i) ? "exchange" : "counterparty";
    const angle = (i / 22) * Math.PI * 2 + r() * 0.2;
    const radius = 0.42 + r() * 0.12;
    nodes.push({
      id: `n${i}`,
      role,
      label: ROLE_LABEL[role],
      frozenDay: frozenAt[i] ?? null,
      x: Math.cos(angle) * radius,
      y: Math.sin(angle) * radius,
    });
    edges.push({
      id: `e${i}`,
      source: "n0",
      target: `n${i}`,
      firstDay: Math.round(-175 + r() * 170),
    });
  }
  for (let j = 23; j <= 32; j++) {
    const parent = 1 + Math.floor(r() * 22);
    const p = nodes[parent] as EvidenceNode;
    const angle = Math.atan2(p.y, p.x) + (r() - 0.5) * 0.5;
    nodes.push({
      id: `n${j}`,
      role: "counterparty",
      label: ROLE_LABEL.counterparty,
      frozenDay: null,
      x: Math.cos(angle) * 0.9,
      y: Math.sin(angle) * 0.9,
    });
    edges.push({
      id: `e${j}`,
      source: p.id,
      target: `n${j}`,
      firstDay: Math.round(-170 + r() * 165),
    });
  }
  return { nodes, edges, start: EVIDENCE_FROM };
}

export interface FramingData {
  framed: Record<string, (number | null)[]>;
  medianCost: Record<string, number | null>;
  meter: Record<string, number[]> | null; // median score after 0 to 8 planted payments
  lines: Record<string, number> | null; // each version's own line; the sample uses LINE
}

export function framing(): FramingData {
  return { framed: FRAMED, medianCost: MEDIAN_COST, meter: METER, lines: null };
}
