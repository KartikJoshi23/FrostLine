// Server data for the results scenes (plan 7.3.4: TanStack Query). Results come from the read-only
// API (7.1, P9) once the Test has run after the analysis lock. Until then every hook answers with
// the sample data, marked sample: true, and each scene says "Sample data — not results".

import { useQuery } from "@tanstack/react-query";
import * as sample from "./sample";

export interface Answer<T> {
  sample: boolean;
  data: T;
}

function useSampled<T>(key: string, make: () => T): Answer<T> {
  const { data } = useQuery({
    queryKey: ["results", key],
    queryFn: async (): Promise<Answer<T>> => ({ sample: true, data: make() }),
    initialData: () => ({ sample: true, data: make() }),
    staleTime: Number.POSITIVE_INFINITY,
  });
  return data;
}

export const useLeadTimes = () => useSampled("lead-times", sample.leadTimes);
export const useReplay = () => useSampled("replay", sample.replay);
export const useHonestCounts = () => useSampled("honest-counts", sample.honestCounts);
export const useStarMap = () => useSampled("star-map", sample.starMap);
export const useEvidence = () => useSampled("evidence", sample.evidence);
export const useFraming = () => useSampled("framing", sample.framing);
