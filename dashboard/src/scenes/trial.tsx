// Scenes 8 and 10 (plan 7.3.2), from the read-only API (P9). Scene 8 shows the sealed daily lists
// as public facts only: dates, roots, Bitcoin blocks, sizes and counts, and each day that has no
// list (a day without a root is never filled in later, PK4). A list is never shown; a
// wallet appears only when its entry is revealed after Tether froze it (6.9, 10.1), from the trial
// store or as the live feed sends it. Scene 10 shows the four checks and the six verdicts fixed in
// advance; until the Test has run, nothing is lit.

import { CircleCheck, CircleDashed, CircleX, KeyRound, Lock, Snowflake } from "lucide-react";
import { motion } from "motion/react";
import { Glass, Num, Scene } from "../components/ui";
import { CHECKS, VERDICTS } from "../data/facts";
import { trialDays, useTrial, useVerdict } from "../data/results";
import type { Schemas } from "../lib/api";
import { fmtInt, utcDate } from "../lib/format";
import { useReducedMotion } from "../lib/motion";
import { type RevealEvent, useLive } from "../store/live";
import type { SceneProps } from "./types";

const TRIAL_SOURCE = "Trial store: trial/YYYY-MM-DD/root.json and seal.json (plan 6.9)";

function Capsule({ sealed }: { sealed: boolean }) {
  return (
    <svg
      viewBox="0 -36 220 336"
      className="max-h-80 min-h-0 w-full flex-1"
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

function columns(final: boolean): string[] {
  const so = final ? "" : " so far";
  return [
    "List date",
    "Data cut-off",
    "Seal time",
    "Root",
    "Bitcoin block",
    "Days of 30",
    `Hits${so}`,
    `Early hits${so}`,
  ];
}

interface Shown {
  wallet: string;
  listDate: string;
  root: string;
  frozenUtc?: string | null;
}

/** Reveals from the live feed and from the trial store, each once. */
function revealsOf(live: RevealEvent[], stored: Schemas["Reveal"][]): Shown[] {
  const seen = new Set<string>();
  return [...live, ...stored].filter((r) => {
    const key = `${r.wallet} ${r.listDate}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function Count({ n }: { n: number | null }) {
  return n === null ? (
    <span className="text-mist">–</span>
  ) : (
    <Num value={n} source={TRIAL_SOURCE} />
  );
}

export function S8Sealed({ def, variant }: SceneProps) {
  const trial = useTrial();
  const live = useLive((s) => s.reveals);
  const reveals = revealsOf(live, trial.reveals);
  const story = variant === "story";
  const latest = trial.lists.at(-1);
  const cols = columns(trial.label === "final");
  const days = trialDays(trial);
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
      {/* min-w-0 on both columns: the list table scrolls inside its own panel when the scene is
          narrower than the table (console mode), instead of widening the grid past its panel. */}
      <div className="grid h-full min-h-0 gap-5 @4xl:grid-cols-[0.8fr_2fr]">
        <Glass className="flex min-w-0 flex-col items-center justify-center gap-3 p-5" lift={false}>
          <Capsule sealed={Boolean(latest)} />
          <p className="flex items-center gap-2 text-sm text-mist">
            <Lock aria-hidden="true" className="size-4" />
            {latest ? `Latest list: ${latest.listDate}` : "No lists yet"}
          </p>
          {latest && <p className="text-xs text-mist">Trial status: {trial.kind}</p>}
        </Glass>
        <div className="flex min-h-0 min-w-0 flex-col gap-5">
          {/* One row a day from the lock, so the table may outgrow a short screen: it shrinks
              and scrolls inside its panel, and the panels below keep their size. */}
          <Glass className="min-h-0 overflow-auto p-4" lift={false} delay={0.06}>
            {/* Rows of roots and dates need the width (they scroll); the empty table does not. */}
            <table
              className={`w-full text-left text-sm ${trial.lists.length ? "min-w-[46rem]" : ""}`}
            >
              <thead>
                <tr className="text-xs text-mist">
                  {cols.map((c) => (
                    <th key={c} className="pb-2 font-normal">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {days.map(({ date, list: l }) =>
                  l ? (
                    <tr key={date} className="border-t border-white/5 font-mono">
                      <td className="py-1.5">{l.listDate}</td>
                      <td>{l.cutoff}</td>
                      <td>{l.sealUtc ?? "waiting for Bitcoin"}</td>
                      <td>{l.root.slice(0, 12)}…</td>
                      <td>{l.bitcoinBlock === null ? "–" : fmtInt(l.bitcoinBlock)}</td>
                      <td>{l.daysElapsed ?? "–"}</td>
                      <td>
                        <Count n={l.hitsSoFar} />
                      </td>
                      <td>
                        <Count n={l.earlyHitsSoFar} />
                      </td>
                    </tr>
                  ) : (
                    <tr key={date} className="border-t border-white/5">
                      <td className="py-1.5 font-mono">{date}</td>
                      <td colSpan={cols.length - 1} className="text-mist">
                        No list
                      </td>
                    </tr>
                  ),
                )}
                {days.length === 0 && (
                  <tr className="border-t border-white/5">
                    <td colSpan={cols.length} className="py-3 text-mist">
                      No lists yet. Lists begin at the analysis lock, one a day to 14 December.
                      Totals stay "so far" until each list's 30 days are over.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
            {trial.daysWithoutList.length > 0 && (
              <p className="mt-3 text-xs text-mist">
                No list: no root was sealed that day. A day without a list is never filled in later.
              </p>
            )}
          </Glass>
          <div className="grid shrink-0 gap-5 @2xl:grid-cols-2">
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
                      {n === null ? (
                        <span className="font-mono text-xl text-mist">–</span>
                      ) : (
                        <Num
                          value={n}
                          text={fmtInt(n)}
                          source={TRIAL_SOURCE}
                          className="font-mono text-xl"
                        />
                      )}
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
            <Glass className="shrink-0 p-4" lift={false}>
              <h3 className="flex items-center gap-2 font-display text-lg">
                <Snowflake aria-hidden="true" className="size-4 text-freeze" /> Revealed after a
                freeze
              </h3>
              <ul className="mt-2 grid gap-2">
                {reveals.map((r) => (
                  <li key={`${r.wallet}-${r.listDate}`} className="text-sm">
                    <span className="break-all font-mono text-snow">{r.wallet}</span>
                    <span className="block text-mist">
                      On our sealed list since {r.listDate} · root {r.root.slice(0, 12)}…
                      {r.frozenUtc ? ` · frozen ${utcDate(Date.parse(r.frozenUtc))}` : ""}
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

function CheckState({ passed, run }: { passed: boolean | null; run: boolean }) {
  if (passed === null) {
    return (
      <span className="mt-auto flex items-center gap-2 text-sm text-mist">
        <CircleDashed aria-hidden="true" className="size-4" />{" "}
        {run ? "Not in this result" : "Not run yet"}
      </span>
    );
  }
  return passed ? (
    <span className="mt-auto flex items-center gap-2 text-sm text-freeze">
      <CircleCheck aria-hidden="true" className="size-4" /> Passed
    </span>
  ) : (
    <span className="mt-auto flex items-center gap-2 text-sm text-mist">
      <CircleX aria-hidden="true" className="size-4" /> Not passed
    </span>
  );
}

export function S10Verdict({ def, variant }: SceneProps) {
  const still = useReducedMotion();
  const slow = variant === "story" && !still;
  const verdict = useVerdict();
  const passed = (n: number) => verdict?.checks.find((c) => c.n === n)?.passed ?? null;
  const story = variant === "story";
  // On a short screen (1366x768) the checks stand two by two beside the six sentences, and each
  // check's rule is left to screen readers, so the scene fits above the scene buttons.
  return (
    <Scene
      def={def}
      variant={variant}
      lead={
        story
          ? "The four checks run once, on the Test months, after the analysis lock. The verdict is one of six sentences fixed in advance."
          : undefined
      }
    >
      <div
        className={`flex h-full flex-col gap-5 ${story ? "short:grid short:grid-cols-[1fr_1.25fr] short:items-start" : ""}`}
      >
        <ol
          className={`grid gap-4 ${story ? "tall:@3xl:grid-cols-4 short:grid-cols-2" : "@3xl:grid-cols-4"}`}
        >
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
              <span className={`text-xs text-mist ${story ? "short:sr-only" : ""}`}>{c.rule}</span>
              <CheckState passed={passed(c.n)} run={verdict !== null} />
            </motion.li>
          ))}
        </ol>
        <Glass className="p-5" lift={false} delay={slow ? 5 : 0}>
          {verdict?.sentence ? (
            <>
              <h3 className="font-display text-xl">The verdict</h3>
              <p className="mt-1 font-display text-2xl text-snow">{verdict.sentence}</p>
              {verdict.note && <p className="mt-1 text-sm text-mist">{verdict.note}</p>}
            </>
          ) : (
            <h3 className="font-display text-xl">The verdict will be one of these six sentences</h3>
          )}
          <p className="mt-1 text-sm text-mist">
            Read from the top; the verdict is the earliest row that fits. Precision measured this
            way is a lower bound.
          </p>
          <ol className="mt-3 grid gap-1.5">
            {VERDICTS.map((v) => {
              const lit = v.sentence === verdict?.sentence;
              return (
                <li
                  key={v.sentence}
                  className={`grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] gap-4 rounded-md text-sm ${lit ? "bg-freeze/10 ring-1 ring-freeze/40" : ""}`}
                  aria-current={lit ? "true" : undefined}
                >
                  <span className="text-mist">{v.when}</span>
                  <span className={lit ? "text-snow" : "text-snow/80"}>{v.sentence}</span>
                </li>
              );
            })}
          </ol>
        </Glass>
      </div>
    </Scene>
  );
}
