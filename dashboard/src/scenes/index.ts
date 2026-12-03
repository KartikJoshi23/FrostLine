// The ten scenes of plan 7.3.2, in story order. results: carries the standard sentence (10.2).

import { S9Evidence } from "./evidence";
import { S1Now, S2FreezeWatch } from "./live";
import { S3VoteWindow, S4FrostLine, S5HonestCount, S6FairClear, S7Tricked } from "./results";
import { S8Sealed, S10Verdict } from "./trial";
import type { SceneDef } from "./types";

export const SCENES: SceneDef[] = [
  {
    id: 1,
    title: "TRON, right now",
    source: "Live service",
    group: "live",
    results: false,
    Component: S1Now,
  },
  {
    id: 2,
    title: "Freeze watch",
    source: "Live service and trial store",
    group: "live",
    results: true,
    Component: S2FreezeWatch,
  },
  {
    id: 3,
    title: "The vote window",
    source: "Result store",
    group: "results",
    results: true,
    Component: S3VoteWindow,
  },
  {
    id: 4,
    title: "How early: the frost line",
    source: "Result store",
    group: "results",
    results: true,
    Component: S4FrostLine,
  },
  {
    id: 5,
    title: "The honest count",
    source: "Result store",
    group: "results",
    results: true,
    Component: S5HonestCount,
  },
  {
    id: 6,
    title: "Fair and clear",
    source: "Result store",
    group: "results",
    results: true,
    Component: S6FairClear,
  },
  {
    id: 7,
    title: "Can it be tricked?",
    source: "Result store",
    group: "results",
    results: true,
    Component: S7Tricked,
  },
  {
    id: 8,
    title: "Sealed and live",
    source: "Trial store and result store",
    group: "trial",
    results: true,
    Component: S8Sealed,
  },
  {
    id: 9,
    title: "Evidence view",
    source: "Evidence graph",
    group: "evidence",
    results: true,
    Component: S9Evidence,
  },
  {
    id: 10,
    title: "The verdict",
    source: "Result store",
    group: "results",
    results: true,
    Component: S10Verdict,
  },
];

export function toScene(value: unknown): number {
  const n = Number(value);
  return Number.isInteger(n) && n >= 1 && n <= SCENES.length ? n : 1;
}
