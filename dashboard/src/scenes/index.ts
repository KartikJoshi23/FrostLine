// The ten views of plan 7.3.2, and the six pages of the nav bar that show them (Prem, 10 December:
// ten pages were too many for a short talk). A page holds one view, or two that answer one
// question side by side; the views keep the plan's order from page to page, so a clicker walks
// them as before. results: the view carries the standard sentence (10.2).

import {
  Activity,
  ClipboardCheck,
  Hourglass,
  ListChecks,
  Lock,
  Network,
  Scale,
  Shield,
  ShieldCheck,
  Snowflake,
  Timer,
  Vote,
} from "lucide-react";
import { S9Evidence } from "./evidence";
import { S1Now, S2FreezeWatch } from "./live";
import { S3VoteWindow, S4FrostLine, S5HonestCount, S6FairClear, S7Tricked } from "./results";
import { S8Sealed, S10Verdict } from "./trial";
import type { PageDef, SceneDef } from "./types";

export const SCENES: SceneDef[] = [
  {
    id: 1,
    title: "TRON, right now",
    icon: Activity,
    source: "Live service",
    group: "live",
    results: false,
    Component: S1Now,
  },
  {
    id: 2,
    title: "Freeze watch",
    icon: Snowflake,
    source: "Live service and trial store",
    group: "live",
    results: true,
    Component: S2FreezeWatch,
  },
  {
    id: 3,
    title: "The vote window",
    icon: Vote,
    source: "Result store",
    group: "results",
    results: true,
    Component: S3VoteWindow,
  },
  {
    id: 4,
    title: "How early: the frost line",
    icon: Hourglass,
    source: "Result store",
    group: "results",
    results: true,
    Component: S4FrostLine,
  },
  {
    id: 5,
    title: "The honest count",
    icon: ListChecks,
    source: "Result store",
    group: "results",
    results: true,
    Component: S5HonestCount,
  },
  {
    id: 6,
    title: "Fair and clear",
    icon: Scale,
    source: "Result store",
    group: "results",
    results: true,
    Component: S6FairClear,
  },
  {
    id: 7,
    title: "Can it be tricked?",
    icon: Shield,
    source: "Result store",
    group: "results",
    results: true,
    Component: S7Tricked,
  },
  {
    id: 8,
    title: "Sealed and live",
    icon: Lock,
    source: "Trial store and result store",
    group: "trial",
    results: true,
    Component: S8Sealed,
  },
  {
    id: 9,
    title: "Evidence view",
    icon: Network,
    source: "Evidence graph",
    group: "evidence",
    results: true,
    Component: S9Evidence,
  },
  {
    id: 10,
    title: "The verdict",
    icon: ClipboardCheck,
    source: "Result store",
    group: "results",
    results: true,
    Component: S10Verdict,
  },
];

const view = (id: number) => SCENES[id - 1] as SceneDef;

export const PAGES: PageDef[] = [
  {
    n: 1,
    path: "/",
    name: "Live",
    title: "Live on TRON",
    lead: "USDT moving on TRON this minute, and the votes and freezes on Tether's multisig as they happen.",
    icon: Activity,
    scenes: [view(1), view(2)],
    layout: "page-live",
  },
  {
    n: 2,
    path: "/timing",
    name: "Timing",
    title: "Before the vote",
    lead: "Why FrostLine stops before the public vote, and how far ahead of it the warnings come.",
    icon: Timer,
    scenes: [view(3), view(4)],
    layout: "page-timing",
  },
  {
    n: 3,
    path: "/accuracy",
    name: "Accuracy",
    title: "The honest count",
    icon: ListChecks,
    scenes: [view(5)],
    layout: "page-one",
  },
  {
    n: 4,
    path: "/robustness",
    name: "Robustness",
    title: "Does it hold up?",
    lead: "Against look-alike wallets and across freeze types, and against payments planted to move a score.",
    icon: ShieldCheck,
    scenes: [view(6), view(7)],
    layout: "page-robustness",
  },
  {
    n: 5,
    path: "/trial",
    name: "Trial",
    title: "The live trial",
    lead: "One sealed list a day since the analysis lock, and what was public around a wallet Tether froze.",
    icon: Lock,
    scenes: [view(8), view(9)],
    layout: "page-trial",
  },
  {
    n: 6,
    path: "/verdict",
    name: "Verdict",
    title: "The verdict",
    icon: ClipboardCheck,
    scenes: [view(10)],
    layout: "page-one",
  },
];

/** The page at an address, if there is one. */
export function pageAt(path: string): PageDef | undefined {
  return PAGES.find((p) => p.path === path);
}

/** The page that shows view N, for an old link from story mode (?scene=N, until 10 December);
 * the live page if N is not one of 1 to 10. */
export function pageOfScene(value: unknown): PageDef {
  const n = Number(value);
  return PAGES.find((p) => p.scenes.some((s) => s.id === n)) ?? (PAGES[0] as PageDef);
}
