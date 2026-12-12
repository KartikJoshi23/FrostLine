// Scenes 8 and 10 (plan 7.3.2), from the read-only API (P9). Scene 8 shows the sealed daily lists
// as public facts only: dates, roots, Bitcoin blocks, sizes and counts, and each day that has no
// list (a day without a root is never filled in later, PK4). A list is never shown; a
// wallet appears only when its entry is revealed after Tether froze it (6.9, 10.1), from the trial
// store or as the live feed sends it. Beside the lists stands the held-out check, with the Test
// months at the same line (PK6). Scene 10 shows the four checks and the six verdicts fixed in
// advance; until the Test has run, nothing is lit.

import { CircleCheck, CircleDashed, CircleX, KeyRound, Lock, Snowflake } from "lucide-react";
import { motion } from "motion/react";
import { followCursor, Glass, NoValue, Num, Scene } from "../components/ui";
import { CHECKS, VERDICTS } from "../data/facts";
import { type HeldOutAnswer, trialDays, useHeldOut, useTrial, useVerdict } from "../data/results";
import type { Schemas } from "../lib/api";
import { fmt1, fmtDay, fmtDays, fmtInt, fmtTimeOn, fmtWhen, shortSha } from "../lib/format";
import { useReducedMotion } from "../lib/motion";
import { type RevealEvent, useLive } from "../store/live";
import type { SceneProps } from "./types";

const TRIAL_SOURCE = "Trial store: trial/YYYY-MM-DD/root.json and seal.json (plan 6.9)";
const HELD_OUT_SOURCE = "reports/p5_heldout.json: the held-out check (plan 6.9)";
const TEST_SOURCE = "reports/p5_test.json: the Test replay at the same line";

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
    <NoValue why="Not counted yet" />
  ) : (
    <Num value={n} text={fmtInt(n)} source={TRIAL_SOURCE} />
  );
}

/** What the held-out panel says until the check's answer is there; it has no sample. */
function heldOutWaiting(standing: HeldOutAnswer["standing"]): string {
  if (standing === "asking") return "Asking the read-only API…";
  if (standing === "no answer")
    return "No answer from the read-only API, so this page cannot tell whether the check has run.";
  return "Not run yet. The days from 1 November to the lock are scored once, after the lock, in the same daily rhythm.";
}

type Side = [name: string, judged: Schemas["Judged"] | null, source: string];

/** Why a side has no number: the Test months at another line, or no warning judged. */
const noRate = (j: Schemas["Judged"] | null) =>
  j ? "No warning had its 30 days end inside these days" : "No Test result at this line";

/** The held-out days beside the Test months at the same line: right per 1,000 judged warnings, as
 * scene 5 writes them, and the public votes caught early, as the report pack's held-out table gives
 * them. The warnings still open at the census date are right so far or pending, never wrong; on a
 * short screen (1366x768) that line is left to screen readers, so the list table above keeps rows
 * in view, as scene 10 does with its rules. */
function HeldOutTable({ h }: { h: Schemas["HeldOutData"] }) {
  const sides: Side[] = [
    ["Held-out days", h.heldOut, HELD_OUT_SOURCE],
    ["Test months", h.test, TEST_SOURCE],
  ];
  return (
    <>
      <p
        className="mt-1 text-xs text-mist"
        title={h.scoredUtc ? `Scored on ${fmtWhen(h.scoredUtc)}` : undefined}
      >
        {fmtDays(h.first, h.last)} ({fmtInt(h.days)} days), scored once after the lock
      </p>
      <table className="mt-2 w-full text-left text-sm">
        <thead>
          <tr className="text-xs text-mist">
            <th className="pb-1 font-normal">
              <span className="sr-only">Count</span>
            </th>
            {sides.map(([name]) => (
              <th
                key={name}
                className="whitespace-nowrap pb-1 pl-3 font-normal"
                title={name === "Test months" ? "The Test months, at the same line" : undefined}
              >
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr className="border-t border-white/5">
            <th
              scope="row"
              className="pt-1 font-normal text-mist"
              title="Per 1,000 judged warnings: those whose 30 days had ended"
            >
              Right per 1,000 warnings
            </th>
            {sides.map(([name, j, source]) => (
              <td key={name} className="whitespace-nowrap pt-1 pl-3 font-mono text-snow">
                {j?.right ? (
                  <Num value={j.right.mid} text={fmtInt(j.right.mid)} source={source} />
                ) : (
                  <NoValue why={noRate(j)} />
                )}
              </td>
            ))}
          </tr>
          <tr>
            <th scope="row" className="pb-1 text-xs font-normal text-mist">
              95% interval
            </th>
            {sides.map(([name, j]) => (
              <td key={name} className="whitespace-nowrap pb-1 pl-3 font-mono text-xs text-mist">
                {j?.right && j.right.lo !== null && j.right.hi !== null ? (
                  `${fmtInt(j.right.lo)} to ${fmtInt(j.right.hi)}`
                ) : (
                  <NoValue why={j?.right ? "No interval in this result" : noRate(j)} />
                )}
              </td>
            ))}
          </tr>
          <tr className="border-t border-white/5">
            <th scope="row" className="py-1 font-normal text-mist">
              Votes caught early
            </th>
            {sides.map(([name, j, source]) => (
              <td key={name} className="whitespace-nowrap py-1 pl-3 font-mono text-snow">
                {j && j.caughtEarly !== null && j.votes !== null ? (
                  <Num
                    value={j.caughtEarly}
                    text={`${fmtInt(j.caughtEarly)} of ${fmtInt(j.votes)}`}
                    source={source}
                  />
                ) : (
                  <NoValue why={j ? "Not in this result" : noRate(j)} />
                )}
              </td>
            ))}
          </tr>
        </tbody>
      </table>
      {h.rightSoFar !== null && h.pending !== null && (
        <p className="mt-2 text-xs text-mist short:sr-only">
          Warnings still open at the census date
          {h.censusUtc ? ` (${fmtDay(h.censusUtc)})` : ""}, network-wide: {fmtInt(h.rightSoFar)}{" "}
          right so far and {fmtInt(h.pending)} pending; none is counted wrong.
        </p>
      )}
    </>
  );
}

function HeldOutPanel() {
  const { data, standing } = useHeldOut();
  return (
    <Glass className="p-5 short:p-4" lift={false} delay={0.1}>
      <h3 className="flex items-center gap-2 font-display text-xl">
        <KeyRound aria-hidden="true" className="size-4 text-mist" /> The held-out check
      </h3>
      {data ? (
        <HeldOutTable h={data} />
      ) : (
        <p className="mt-2 text-sm text-mist">{heldOutWaiting(standing)}</p>
      )}
    </Glass>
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
          ? "Each daily list is sealed with a Merkle root and a Bitcoin time stamp. A list is never shown: only the entries of wallets Tether has since frozen are revealed, each with its proof."
          : undefined
      }
    >
      {/* min-w-0 on both columns: the list table scrolls inside its own panel when the scene is
          narrower than the table (console mode), instead of widening the grid past its panel.
          The reveals stand under the capsule, so the table keeps the height for its rows (ten
          days by 14 December) on a short screen; the capsule gives way to them first. */}
      <div className="grid h-full min-h-0 gap-5 @4xl:grid-cols-[0.8fr_2fr]">
        <div className="flex min-h-0 min-w-0 flex-col gap-5">
          <Glass
            className="flex min-h-48 flex-1 flex-col items-center justify-center gap-3 p-5"
            lift={false}
          >
            <Capsule sealed={Boolean(latest)} />
            <p className="flex items-center gap-2 text-sm text-mist">
              <Lock aria-hidden="true" className="size-4" />
              {latest ? `Latest list: ${fmtDay(latest.listDate)}` : "No lists yet"}
            </p>
            {latest && <p className="text-xs text-mist">Trial status: {trial.kind}</p>}
          </Glass>
          {reveals.length > 0 && (
            <Glass className="min-h-0 overflow-auto p-5" lift={false} delay={0.18}>
              <h3 className="flex items-center gap-2 font-display text-xl">
                <Snowflake aria-hidden="true" className="size-4 text-freeze" /> Revealed after a
                freeze
              </h3>
              <ul className="mt-2 grid gap-2">
                {reveals.map((r) => (
                  <li key={`${r.wallet}-${r.listDate}`} className="text-sm">
                    <span className="break-all font-mono text-snow">{r.wallet}</span>
                    <span className="block text-mist">
                      On our sealed list since {fmtDay(r.listDate)} · root {shortSha(r.root)}
                      {r.frozenUtc ? ` · frozen ${fmtDay(r.frozenUtc)}` : ""}
                    </span>
                  </li>
                ))}
              </ul>
            </Glass>
          )}
        </div>
        <div className="flex min-h-0 min-w-0 flex-col gap-5">
          {/* One row a day from the lock, so the table may outgrow a short screen: it shrinks
              and scrolls inside its panel, and the panels below keep their size. On a page it
              takes the height left, so both columns end on one line (PK8). */}
          <Glass className="min-h-0 overflow-auto p-5 @4xl:flex-1" lift={false} delay={0.06}>
            {/* Rows of roots and dates need the width (they scroll); the empty table does not. At
                1920x1080 the panel holds 42rem, so no column is cut off there: a list keeps to one
                line and the headings wrap. */}
            <table
              className={`w-full text-left text-sm ${trial.lists.length ? "min-w-[42rem]" : ""}`}
            >
              <thead>
                <tr className="text-xs text-mist">
                  {cols.map((c) => (
                    <th key={c} className="pr-3 pb-1 align-bottom font-normal last:pr-0">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {/* Times on the list's own date are written without the date. */}
                {days.map(({ date, list: l }) =>
                  l ? (
                    <tr key={date} className="whitespace-nowrap border-t border-white/5">
                      <td className="py-1 pr-3">{fmtDay(l.listDate)}</td>
                      <td className="pr-3 font-mono">{fmtTimeOn(l.listDate, l.cutoff)}</td>
                      <td className="pr-3 font-mono">
                        {l.sealUtc ? (
                          fmtTimeOn(l.listDate, l.sealUtc)
                        ) : (
                          <span className="font-sans text-mist">Waiting for Bitcoin</span>
                        )}
                      </td>
                      <td className="pr-3 font-mono">{shortSha(l.root)}</td>
                      <td className="pr-3 font-mono">
                        {l.bitcoinBlock === null ? (
                          <NoValue why="Waiting for Bitcoin" />
                        ) : (
                          fmtInt(l.bitcoinBlock)
                        )}
                      </td>
                      <td className="pr-3 font-mono">
                        {l.daysElapsed === null ? (
                          <NoValue why="Not counted yet" />
                        ) : (
                          fmt1(l.daysElapsed)
                        )}
                      </td>
                      <td className="pr-3 font-mono">
                        <Count n={l.hitsSoFar} />
                      </td>
                      <td className="font-mono">
                        <Count n={l.earlyHitsSoFar} />
                      </td>
                    </tr>
                  ) : (
                    <tr key={date} className="border-t border-white/5">
                      <td className="py-1 pr-3">{fmtDay(date)}</td>
                      <td colSpan={cols.length - 1} className="text-mist">
                        No list
                      </td>
                    </tr>
                  ),
                )}
                {days.length === 0 && (
                  <tr className="border-t border-white/5">
                    <td colSpan={cols.length} className="py-3 text-mist">
                      No lists yet. Each list is sealed on its own day, to 14 December. Totals stay
                      "so far" until each list's 30 days are over.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
            {trial.daysWithoutList.length > 0 && (
              <p className="mt-2 text-xs text-mist">
                No list: no root was sealed that day. A day without a list is never filled in later.
              </p>
            )}
          </Glass>
          <div className="grid shrink-0 gap-5 @2xl:grid-cols-2">
            <HeldOutPanel />
            <Glass className="p-5" lift={false} delay={0.14}>
              <h3 className="font-display text-xl">The latest run, as counts only</h3>
              {trial.funnel ? (
                // Each count as wide as it needs: a day's active wallets run to millions.
                <ol className="mt-2 flex justify-between gap-3 text-center text-sm">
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
                        <NoValue className="font-mono text-xl" why="Not counted in this run" />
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
                // The counts are in the private trial store, so only the laptop that makes the
                // lists has them; every other one knows the list by its published root.
                <p className="mt-2 text-sm text-mist">
                  {latest
                    ? "Active, screened, scored and above the line: these counts stay on the laptop that makes the lists."
                    : "No run yet: active, screened, scored and above the line appear here."}
                </p>
              )}
            </Glass>
          </div>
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
  // check's rule is left to screen readers, so the scene fits on the screen.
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
              className="glass flex flex-col gap-2 p-5"
              data-glass-delay={slow ? 0.25 + i * 0.4 : 0}
              onPointerMove={followCursor}
              initial={slow ? { opacity: 0, y: 10 } : false}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: slow ? 0.25 + i * 0.4 : 0, duration: slow ? 0.7 : 0 }}
            >
              <span className="font-mono text-xs text-mist">Check {c.n}</span>
              <span className="font-display text-2xl">{c.name}</span>
              <span className="text-sm text-snow">{c.question}</span>
              <span className={`text-xs text-mist ${story ? "short:sr-only" : ""}`}>{c.rule}</span>
              <CheckState passed={passed(c.n)} run={verdict !== null} />
            </motion.li>
          ))}
        </ol>
        <Glass className="p-5" lift={false} delay={slow ? 2 : 0}>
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
          {/* Each row has room inside its ring; the list's margin keeps the text in line with
              the paragraph above. */}
          <ol className="-mx-2 mt-3 grid gap-0.5">
            {VERDICTS.map((v) => {
              const lit = v.sentence === verdict?.sentence;
              return (
                <li
                  key={v.sentence}
                  className={`grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] gap-4 rounded-md px-2 py-1 text-sm ${lit ? "bg-freeze/10 ring-1 ring-freeze/40" : ""}`}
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
