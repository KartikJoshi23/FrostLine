// Server data for the scenes (plan 7.3.4: TanStack Query), from the read-only API (P9). Results
// exist only after the Test has run after the analysis lock; until the API says a result is ready,
// each hook answers with the sample data, marked sample: true, and the scene says "Sample data —
// not results". A scene never shows a mix without saying so. The page asks for every answer before
// its first frame (prefetchAnswers, main.tsx), so a scene opens on its result rather than on a
// sample that turns into the result a moment later.

import { type QueryClient, useQuery } from "@tanstack/react-query";
import * as api from "../lib/api";
import * as sample from "./sample";

export interface Answer<T> {
  sample: boolean;
  data: T;
}

const LATER = { staleTime: 5 * 60_000, retry: false, refetchOnWindowFocus: false } as const;

/** The API's result when it is ready, otherwise the sample. */
export function answerOrSample<T>(real: T | null, make: () => T): Answer<T> {
  return real == null ? { sample: true, data: make() } : { sample: false, data: real };
}

interface ResultQuery<T> {
  queryKey: readonly string[];
  queryFn: () => Promise<Answer<T>>;
  make: () => T;
}

function resultQuery<T>(key: string, load: () => Promise<T | null>, make: () => T): ResultQuery<T> {
  return {
    queryKey: ["results", key],
    queryFn: async () => answerOrSample(await load(), make),
    make,
  };
}

function useResult<T>({ queryKey, queryFn, make }: ResultQuery<T>): Answer<T> {
  const { data } = useQuery({
    queryKey,
    queryFn,
    initialData: () => ({ sample: true, data: make() }),
    initialDataUpdatedAt: 0, // ask the API at once; the sample shows until it answers
    ...LATER,
  });
  return data;
}

const LEAD_TIMES = resultQuery("lead-times", api.results.leadTimes, sample.leadTimes);
const HONEST_COUNTS = resultQuery<sample.HonestCounts>(
  "honest-counts",
  api.results.honestCounts,
  sample.honestCounts,
);
const SETS = resultQuery<api.Schemas["SetRow"][]>("sets", api.results.sets, () =>
  sample.SETS.map((s) => ({ key: s.key, name: s.name, auroc: s.auroc })),
);
const TYPE_GRID = resultQuery("type-grid", api.results.typeGrid, sample.typeGrid);
const STAR_MAP = resultQuery("star-map", api.results.starMap, sample.starMap);
const FRAMING = resultQuery<sample.FramingData>("framing", api.results.framing, sample.framing);
const REPLAY = resultQuery<sample.ReplayData>("replay", api.results.replay, sample.replayData);

export const useLeadTimes = () => useResult(LEAD_TIMES);
export const useHonestCounts = () => useResult(HONEST_COUNTS);
export const useSets = () => useResult(SETS);
export const useTypeGrid = () => useResult(TYPE_GRID);
export const useStarMap = () => useResult(STAR_MAP);
export const useFraming = () => useResult(FRAMING);
/** Scene 4's strip: the time machine of the Test replay, or the sample until it exists. */
export const useReplay = () => useResult(REPLAY);

const VERDICT = { queryKey: ["results", "verdict"], queryFn: api.results.verdict, ...LATER };

export function useVerdict() {
  const { data } = useQuery({ ...VERDICT, initialData: null, initialDataUpdatedAt: 0 });
  return data;
}

export const EMPTY_TRIAL: api.Schemas["Trial"] = {
  kind: "verdict pending",
  label: "so far",
  lists: [],
  daysWithoutList: [],
  funnel: null,
  reveals: [],
};

/** Scene 8's held-out check, with the Test months at the same line beside it (PK6), and where the
 * API stands: "asking" until its first answer arrives. It has no sample: until the check has run,
 * the scene says so. */
export interface HeldOutAnswer {
  data: api.Schemas["HeldOutData"] | null;
  standing: api.Standing | "asking";
}

const HELD_OUT = {
  queryKey: ["results", "held-out"],
  queryFn: (): Promise<HeldOutAnswer> => api.heldOut(),
  ...LATER,
};

export function useHeldOut(): HeldOutAnswer {
  const { data } = useQuery({
    ...HELD_OUT,
    initialData: (): HeldOutAnswer => ({ data: null, standing: "asking" }),
    initialDataUpdatedAt: 0, // ask the API at once
  });
  return data;
}

export interface TrialDay {
  date: string;
  list: api.Schemas["TrialList"] | null;
}

/** Scene 8's rows: every day from the lock that is over, in date order, with its list or none.
 * A day without a root is a day without a list, and is never filled in later (plan 6.9, PK4). */
export function trialDays(trial: api.Schemas["Trial"]): TrialDay[] {
  return [
    ...trial.lists.map((list) => ({ date: list.listDate, list })),
    ...trial.daysWithoutList.map((date) => ({ date, list: null })),
  ].sort((a, b) => a.date.localeCompare(b.date));
}

const TRIAL = {
  queryKey: ["trial"],
  queryFn: async () => (await api.trial()) ?? EMPTY_TRIAL,
  staleTime: 60_000,
  retry: false,
};

export function useTrial(): api.Schemas["Trial"] {
  const { data } = useQuery({ ...TRIAL, initialData: EMPTY_TRIAL, initialDataUpdatedAt: 0 });
  return data;
}

const HEALTH = { queryKey: ["health"], queryFn: api.health, staleTime: 30_000, retry: false };

export function useHealth(): api.Schemas["Health"] | null {
  const { data } = useQuery({
    ...HEALTH,
    initialData: null,
    initialDataUpdatedAt: 0,
    refetchInterval: 60_000,
  });
  return data;
}

export type EvidenceData = sample.EvidenceGraph & {
  wallet?: string;
  note?: sample.EvidenceNote | null;
};

/** Scene 9's answer, with where the API stands: "asking" until its first answer arrives. */
export type EvidenceAnswer = Answer<EvidenceData> & { standing: api.Standing | "asking" };

// One query for scene 9's answer, so that the page's first ask (prefetchAnswers) and the scene
// read the same answer, standing included.
const EVIDENCE = {
  queryKey: ["results", "evidence"],
  queryFn: async (): Promise<EvidenceAnswer> => {
    const { data: real, standing } = await api.evidence();
    return { ...answerOrSample<EvidenceData>(real, sample.evidence), standing };
  },
  ...LATER,
};

/** Scene 9: the as-of graph around the frozen wallet the API picks, or the sample, and whether
 * the API is still being asked, has no graph yet or does not answer (GS6). */
export function useEvidence(): EvidenceAnswer {
  const { data } = useQuery({
    ...EVIDENCE,
    initialData: (): EvidenceAnswer => ({
      sample: true,
      data: sample.evidence(),
      standing: "asking",
    }),
    initialDataUpdatedAt: 0, // ask the API at once; the sample shows until it answers
  });
  return data;
}

const RESULTS: ResultQuery<unknown>[] = [
  LEAD_TIMES,
  HONEST_COUNTS,
  SETS,
  TYPE_GRID,
  STAR_MAP,
  FRAMING,
  REPLAY,
];

/** Asks the API for every answer the scenes read, and waits at most `ms` for them, so that the
 * page opens on results where they are ready, and on samples, labelled, where they are not. An
 * API that is slow or off costs at most `ms` before the page opens on the samples (PK5). */
export async function prefetchAnswers(client: QueryClient, ms = 1500): Promise<void> {
  const asked = [
    ...RESULTS.map(({ queryKey, queryFn }) =>
      client.prefetchQuery({ queryKey, queryFn, ...LATER }),
    ),
    client.prefetchQuery(EVIDENCE),
    client.prefetchQuery(HELD_OUT),
    client.prefetchQuery(VERDICT),
    client.prefetchQuery(TRIAL),
    client.prefetchQuery(HEALTH),
  ];
  await Promise.race([
    Promise.allSettled(asked),
    new Promise((done) => window.setTimeout(done, ms)),
  ]);
}
