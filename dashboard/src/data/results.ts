// Server data for the scenes (plan 7.3.4: TanStack Query), from the read-only API (P9). Results
// exist only after the Test has run after the analysis lock; until the API says a result is ready,
// each hook answers with the sample data, marked sample: true, and the scene says "Sample data —
// not results". A scene never shows a mix without saying so.

import { useQuery } from "@tanstack/react-query";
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

function useResult<T>(key: string, load: () => Promise<T | null>, make: () => T): Answer<T> {
  const { data } = useQuery({
    queryKey: ["results", key],
    queryFn: async () => answerOrSample(await load(), make),
    initialData: () => ({ sample: true, data: make() }),
    initialDataUpdatedAt: 0, // ask the API at once; the sample shows until it answers
    ...LATER,
  });
  return data;
}

export const useLeadTimes = () => useResult("lead-times", api.results.leadTimes, sample.leadTimes);
export const useHonestCounts = () =>
  useResult<sample.HonestCounts>("honest-counts", api.results.honestCounts, sample.honestCounts);
export const useSets = () =>
  useResult<api.Schemas["SetRow"][]>("sets", api.results.sets, () =>
    sample.SETS.map((s) => ({ key: s.key, name: s.name, auroc: s.auroc })),
  );
export const useTypeGrid = () => useResult("type-grid", api.results.typeGrid, sample.typeGrid);
export const useStarMap = () => useResult("star-map", api.results.starMap, sample.starMap);
export const useFraming = () =>
  useResult<sample.FramingData>("framing", api.results.framing, sample.framing);
/** Scene 4's strip: the time machine of the Test replay, or the sample until it exists. */
export const useReplay = () =>
  useResult<sample.ReplayData>("replay", api.results.replay, sample.replayData);

export function useVerdict() {
  const { data } = useQuery({
    queryKey: ["results", "verdict"],
    queryFn: api.results.verdict,
    initialData: null,
    initialDataUpdatedAt: 0,
    ...LATER,
  });
  return data;
}

export const EMPTY_TRIAL: api.Schemas["Trial"] = {
  kind: "verdict pending",
  label: "so far",
  lists: [],
  daysWithoutList: [],
  funnel: null,
  heldOut: null,
  reveals: [],
};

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

export function useTrial(): api.Schemas["Trial"] {
  const { data } = useQuery({
    queryKey: ["trial"],
    queryFn: async () => (await api.trial()) ?? EMPTY_TRIAL,
    initialData: EMPTY_TRIAL,
    initialDataUpdatedAt: 0,
    staleTime: 60_000,
    retry: false,
  });
  return data;
}

export function useHealth(): api.Schemas["Health"] | null {
  const { data } = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    initialData: null,
    initialDataUpdatedAt: 0,
    staleTime: 30_000,
    refetchInterval: 60_000,
    retry: false,
  });
  return data;
}

export type EvidenceData = sample.EvidenceGraph & {
  wallet?: string;
  note?: sample.EvidenceNote | null;
};

/** Scene 9's answer, with where the API stands: "asking" until its first answer arrives. */
export type EvidenceAnswer = Answer<EvidenceData> & { standing: api.Standing | "asking" };

/** Scene 9: the as-of graph around the frozen wallet the API picks, or the sample, and whether
 * the API is still being asked, has no graph yet or does not answer (GS6). */
export function useEvidence(): EvidenceAnswer {
  const { data } = useQuery({
    queryKey: ["results", "evidence"],
    queryFn: async (): Promise<EvidenceAnswer> => {
      const { data: real, standing } = await api.evidence();
      return { ...answerOrSample<EvidenceData>(real, sample.evidence), standing };
    },
    initialData: (): EvidenceAnswer => ({
      sample: true,
      data: sample.evidence(),
      standing: "asking",
    }),
    initialDataUpdatedAt: 0, // ask the API at once; the sample shows until it answers
    ...LATER,
  });
  return data;
}
