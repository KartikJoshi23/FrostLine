// Scenes 8 and 10 (plan 7.3.2). Scene 8 shows the sealed daily lists as public facts only: dates,
// roots, Bitcoin blocks, sizes and counts. A list is never shown; a wallet appears only when its
// entry is revealed after Tether froze it (6.9, 10.1). Scene 10 shows the four checks and the six
// verdicts fixed in advance; until the Test has run, nothing is lit.

import { useQuery } from "@tanstack/react-query";
import { CircleDashed, KeyRound, Lock, Snowflake } from "lucide-react";
import { motion } from "motion/react";
import { Glass, Num, Scene } from "../components/ui";
import { CHECKS, VERDICTS } from "../data/facts";
import { fmtInt, utcDate } from "../lib/format";
import { useReducedMotion } from "../lib/motion";
import { useLive } from "../store/live";
import type { SceneProps } from "./types";

interface TrialList {
  listDate: string;
  cutoff: string;
  sealUtc: string | null;
  root: string;
  bitcoinBlock: number | null;
  size: number;
  daysElapsed: number;
  hitsSoFar: number;
  earlyHitsSoFar: number;
}

interface Trial {
  kind: "trial" | "demonstration" | "verdict pending";
  lists: TrialList[];
  funnel: { active: number; screened: number; scored: number; aboveLine: number } | null;
  heldOut: string | null;
}

// The trial store reaches the dashboard through the read-only API (plan 7.1, P9), which is not
// built yet. Until it is, the answer is the honest empty state: no lists have been sealed.
function useTrial(): Trial {
  const { data } = useQuery({
    queryKey: ["trial"],
    queryFn: async (): Promise<Trial> => ({
      kind: "verdict pending",
      lists: [],
      funnel: null,
      heldOut: null,
    }),
    initialData: { kind: "verdict pending", lists: [], funnel: null, heldOut: null } as Trial,
    staleTime: Number.POSITIVE_INFINITY,
  });
  return data;
}

const TRIAL_SOURCE = "Trial store: trial/YYYY-MM-DD/root.json and seal.json (plan 6.9)";

function Capsule({ sealed }: { sealed: boolean }) {
  return (
    <svg
      viewBox="0 0 220 300"
      className="h-full max-h-80 w-full"
      role="img"
      aria-label={sealed ? "A sealed list" : "An open capsule: no list sealed yet"}
    >
      <title>{sealed ? "A sealed list" : "No list sealed yet"}</title>
      <defs>
        <linearGradient id="capsule-glass" x1="0" x2="1">
          <stop offset="0" stopColor="rgb(255 255 255 / 0.16)" />
          <stop offset="0.5" stopColor="rgb(255 255 255 / 0.04)" />
          <stop offset="1" stopColor="rgb(255 255 255 / 0.12)" />
        </linearGradient>
      </defs>
      <g
        style={{
          transform: sealed ? "none" : "translate(18px, -26px) rotate(-14deg)",
          transformOrigin: "60px 110px",
          transition: "transform 1.2s",
        }}
      >
        <path
          d="M40 110 V80 a70 70 0 0 1 140 0 V110 Z"
          fill="url(#capsule-glass)"
          stroke="rgb(255 255 255 / 0.35)"
        />
      </g>
      <path
        d="M40 116 H180 V220 a70 70 0 0 1 -140 0 Z"
        fill="url(#capsule-glass)"
        stroke="rgb(255 255 255 / 0.35)"
      />
      {[0, 1, 2, 3].map((k) => (
        <circle key={k} cx={70 + k * 26} cy={230} r={5} fill="var(--color-steel)" />
      ))}
      <path
        d="M83 230 L96 200 L109 230 M135 230 L148 200 L161 230 M96 200 L122 172 L148 200"
        fill="none"
        stroke="var(--color-steel)"
      />
      <circle
        cx={122}
        cy={172}
        r={6}
        fill={sealed ? "var(--color-freeze)" : "var(--color-steel)"}
      />
      <text x={110} y={152} textAnchor="middle" className="fill-mist font-mono text-[11px]">
        root —
      </text>
    </svg>
  );
}

const COLUMNS = [
  "List date",
  "Data cut-off",
  "Seal time",
  "Root",
  "Bitcoin block",
  "Days of 30",
  "Hits so far",
  "Early hits so far",
];

export function S8Sealed({ def, variant }: SceneProps) {
  const trial = useTrial();
  const reveals = useLive((s) => s.reveals);
  const story = variant === "story";
  const latest = trial.lists.at(-1);
  return (
    <Scene
      def={def}
      variant={variant}
      lead={
        story
          ? "One list a day from the analysis lock, sealed with a Merkle root and a Bitcoin time stamp. A list is never shown: only the entries of wallets Tether has since frozen are revealed, each with its proof."
          : undefined
      }
    >
      <div className="grid h-full min-h-0 gap-5 @4xl:grid-cols-[0.8fr_2fr]">
        <Glass className="flex flex-col items-center justify-center gap-3 p-5" lift={false}>
          <Capsule sealed={Boolean(latest)} />
          <p className="flex items-center gap-2 text-sm text-mist">
            <Lock aria-hidden="true" className="size-4" />
            {latest ? `Latest list: ${latest.listDate}` : "No lists yet"}
          </p>
        </Glass>
        <div className="flex min-h-0 flex-col gap-5">
          <Glass className="overflow-x-auto p-4" lift={false} delay={0.06}>
            <table className="w-full min-w-[46rem] text-left text-sm">
              <thead>
                <tr className="text-xs text-mist">
                  {COLUMNS.map((c) => (
                    <th key={c} className="pb-2 font-normal">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {trial.lists.map((l) => (
                  <tr key={l.listDate} className="border-t border-white/5 font-mono">
                    <td className="py-1.5">{l.listDate}</td>
                    <td>{l.cutoff}</td>
                    <td>{l.sealUtc ?? "waiting for Bitcoin"}</td>
                    <td>{l.root.slice(0, 12)}…</td>
                    <td>{l.bitcoinBlock === null ? "–" : fmtInt(l.bitcoinBlock)}</td>
                    <td>{l.daysElapsed}</td>
                    <td>
                      <Num value={l.hitsSoFar} source={TRIAL_SOURCE} />
                    </td>
                    <td>
                      <Num value={l.earlyHitsSoFar} source={TRIAL_SOURCE} />
                    </td>
                  </tr>
                ))}
                {trial.lists.length === 0 && (
                  <tr className="border-t border-white/5">
                    <td colSpan={COLUMNS.length} className="py-3 text-mist">
                      No lists yet. Lists begin at the analysis lock, one a day to 14 December.
                      Totals stay "so far" until each list's 30 days are over.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </Glass>
          <div className="grid gap-5 @2xl:grid-cols-2">
            <Glass className="p-4" lift={false} delay={0.1}>
              <h3 className="flex items-center gap-2 font-display text-lg">
                <KeyRound aria-hidden="true" className="size-4 text-mist" /> The held-out check
              </h3>
              <p className="mt-2 text-sm text-mist">
                {trial.heldOut ??
                  "Not run yet. The days from 1 November to the lock are scored once, after the lock, in the same daily rhythm."}
              </p>
            </Glass>
            <Glass className="p-4" lift={false} delay={0.14}>
              <h3 className="font-display text-lg">The latest run, as counts only</h3>
              {trial.funnel ? (
                <ol className="mt-2 grid grid-cols-4 gap-2 text-center text-sm">
                  {(
                    [
                      ["Active", trial.funnel.active],
                      ["Screened", trial.funnel.screened],
                      ["Scored", trial.funnel.scored],
                      ["Above the line", trial.funnel.aboveLine],
                    ] as const
                  ).map(([label, n]) => (
                    <li key={label}>
                      <Num
                        value={n}
                        text={fmtInt(n)}
                        source={TRIAL_SOURCE}
                        className="font-mono text-xl"
                      />
                      <span className="block text-xs text-mist">{label}</span>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="mt-2 text-sm text-mist">
                  No run yet: active, screened, scored and above the line appear here.
                </p>
              )}
            </Glass>
          </div>
          {reveals.length > 0 && (
            <Glass className="p-4" lift={false}>
              <h3 className="flex items-center gap-2 font-display text-lg">
                <Snowflake aria-hidden="true" className="size-4 text-freeze" /> Revealed after a
                freeze
              </h3>
              <ul className="mt-2 grid gap-2">
                {reveals.map((r) => (
                  <li key={`${r.wallet}-${r.listDate}`} className="text-sm">
                    <span className="break-all font-mono text-snow">{r.wallet}</span>
                    <span className="block text-mist">
                      On our sealed list since {r.listDate} · root {r.root.slice(0, 12)}… ·{" "}
                      {utcDate(r.at)}
                    </span>
                  </li>
                ))}
              </ul>
            </Glass>
          )}
        </div>
      </div>
    </Scene>
  );
}

// --- Scene 10 ----------------------------------------------------------------------------------

export function S10Verdict({ def, variant }: SceneProps) {
  const still = useReducedMotion();
  const slow = variant === "story" && !still;
  return (
    <Scene
      def={def}
      variant={variant}
      lead={
        variant === "story"
          ? "The four checks run once, on the Test months, after the analysis lock. The verdict is one of six sentences fixed in advance."
          : undefined
      }
    >
      <div className="flex h-full flex-col gap-5">
        <ol className="grid gap-4 @3xl:grid-cols-4">
          {CHECKS.map((c, i) => (
            <motion.li
              key={c.n}
              className="glass flex flex-col gap-2 p-4"
              initial={slow ? { opacity: 0, y: 10 } : false}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: slow ? 0.6 + i * 1.1 : 0, duration: slow ? 1.2 : 0 }}
            >
              <span className="font-mono text-xs text-mist">Check {c.n}</span>
              <span className="font-display text-2xl">{c.name}</span>
              <span className="text-sm text-snow">{c.question}</span>
              <span className="text-xs text-mist">{c.rule}</span>
              <span className="mt-auto flex items-center gap-2 text-sm text-mist">
                <CircleDashed aria-hidden="true" className="size-4" /> Not run yet
              </span>
            </motion.li>
          ))}
        </ol>
        <Glass className="p-5" lift={false} delay={slow ? 5 : 0}>
          <h3 className="font-display text-xl">The verdict will be one of these six sentences</h3>
          <p className="mt-1 text-sm text-mist">
            Read from the top; the verdict is the earliest row that fits. Precision measured this
            way is a lower bound.
          </p>
          <ol className="mt-3 grid gap-1.5">
            {VERDICTS.map((v) => (
              <li
                key={v.sentence}
                className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] gap-4 text-sm"
              >
                <span className="text-mist">{v.when}</span>
                <span className="text-snow/80">{v.sentence}</span>
              </li>
            ))}
          </ol>
        </Glass>
      </div>
    </Scene>
  );
}
