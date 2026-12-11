// Scenes 3 to 7 (plan 7.3.2). Scene 3 quotes published facts from the plan; scenes 4 to 7 read
// the Test months' reports through the read-only API (P9) and show sample data until a result is
// ready, saying so on screen, panel by panel when a scene mixes the two. Every one
// carries the standard sentence (10.2). Comparison wallets are anonymous points; no address and no
// wallet identifier appears (10.1, rule 4). Charts draw at their panel's measured size.

import { useGSAP } from "@gsap/react";
import { area, curveMonotoneX, line, scaleLinear, scalePoint } from "d3";
import gsap from "gsap";
import { CircleCheck, CircleX, Pause, Play, Snowflake, Vote } from "lucide-react";
import { Slider, ToggleGroup } from "radix-ui";
import { useEffect, useId, useRef, useState } from "react";
import { Glass, NoValue, Num, SampleBadge, Scene, useRolling, useSize } from "../components/ui";
import { VOTE_WINDOW } from "../data/facts";
import {
  useFraming,
  useHonestCounts,
  useLeadTimes,
  useReplay,
  useSets,
  useStarMap,
  useTypeGrid,
} from "../data/results";
import {
  BUDGETS,
  type Interval,
  type LeadTimeRow,
  LINE,
  type ReplayData,
  type ReplayPoint,
  type StarPoint,
  VERSIONS,
  type Version,
  VIEWS,
  type WarningsAMonth,
} from "../data/sample";
import { fmt1, fmt2, fmtInt, fmtInterval, fmtPct, fmtScore } from "../lib/format";
import { useReducedMotion } from "../lib/motion";
import type { SceneProps } from "./types";

const SAMPLE_SOURCE = "Sample data made up for the dashboard (src/data/sample.ts); not a result";
const RESULT_SOURCE = "The read-only API: reports of the Test months (P5 to P8)";
const sourceOf = (sample: boolean) => (sample ? SAMPLE_SOURCE : RESULT_SOURCE);

/** A scene is sample data when every panel is, and "some" when it mixes results and sample data:
 * then each panel of sample data carries its own badge. */
function mix(...samples: boolean[]): boolean | "some" {
  if (samples.every(Boolean)) return true;
  return samples.some(Boolean) ? "some" : false;
}

function PanelBadge({ scene, sample }: { scene: boolean | "some"; sample: boolean }) {
  return scene === "some" && sample ? (
    <div className="mb-2">
      <SampleBadge small />
    </div>
  ) : null;
}

// --- Scene 3: the vote window ------------------------------------------------------------------

function VoteTimeline({ moving }: { moving: boolean }) {
  const [box, { w, h }] = useSize<HTMLDivElement>();
  const svg = useRef<SVGSVGElement>(null);
  const [early, late] = VOTE_WINDOW.perBatch;
  const left = Math.max(120, w * 0.13);
  const right = w - 40;
  const x = (minutes: number) => left + ((right - left) * minutes) / 120;
  const rows = [
    { ...early, y: h * 0.3, closing: false },
    { ...late, y: h * 0.66, closing: true },
  ];
  const ready = w > 0 && h > 0;
  useGSAP(
    () => {
      if (!moving || !ready) return;
      gsap
        .timeline({ delay: 0.3 })
        .from(".vw-track", { x: -70, duration: 2.6, ease: "power2.out" }, 0)
        .fromTo(
          ".vw-close",
          { attr: { cx: x(early.minutes) } },
          { attr: { cx: x(late.minutes) }, duration: 2.2, ease: "power3.inOut" },
          0.9,
        )
        .fromTo(
          ".vw-close-gap",
          { attr: { x2: x(early.minutes) } },
          { attr: { x2: x(late.minutes) }, duration: 2.2, ease: "power3.inOut" },
          0.9,
        )
        .from(".vw-close-label", { autoAlpha: 0, duration: 0.6 }, 3);
    },
    { scope: svg, dependencies: [moving, ready] },
  );
  return (
    <div ref={box} className="min-h-48 flex-1">
      {ready && (
        <svg
          ref={svg}
          width={w}
          height={h}
          role="img"
          aria-label={`Median gap from vote to freeze per batch: ${early.minutes} minutes in ${early.years}, ${late.minutes} minutes in ${late.years}`}
        >
          <title>The vote window by year</title>
          <defs>
            <linearGradient
              id="vw-gap"
              gradientUnits="userSpaceOnUse"
              x1={x(0)}
              x2={x(120)}
              y1={0}
              y2={0}
            >
              <stop offset="0" stopColor="var(--color-vote)" />
              <stop offset="1" stopColor="var(--color-freeze)" />
            </linearGradient>
          </defs>
          <g className="vw-track">
            {[0, 30, 60, 90, 120].map((m) => (
              <g key={m}>
                <line
                  x1={x(m)}
                  x2={x(m)}
                  y1={h * 0.12}
                  y2={h - 34}
                  stroke="var(--color-steel)"
                  strokeOpacity="0.35"
                  strokeDasharray="2 6"
                />
                <text
                  x={x(m)}
                  y={h - 10}
                  textAnchor="middle"
                  className="fill-mist font-mono text-[12px]"
                >
                  {m} min
                </text>
              </g>
            ))}
            {rows.map((r) => (
              <g key={r.years}>
                <text x={12} y={r.y + 7} className="fill-snow font-display text-[22px]">
                  {r.years}
                </text>
                <line
                  className={r.closing ? "vw-close-gap" : undefined}
                  x1={x(0)}
                  x2={x(r.minutes)}
                  y1={r.y}
                  y2={r.y}
                  stroke="url(#vw-gap)"
                  strokeWidth="6"
                  strokeLinecap="round"
                />
                <circle cx={x(0)} cy={r.y} r={10} fill="var(--color-vote)" />
                <circle
                  className={r.closing ? "vw-close" : undefined}
                  cx={x(r.minutes)}
                  cy={r.y}
                  r={10}
                  fill="var(--color-freeze)"
                />
                <text
                  className={`fill-snow text-[15px] ${r.closing ? "vw-close-label" : ""}`}
                  x={(x(0) + x(r.minutes)) / 2}
                  y={r.y - 20}
                  textAnchor="middle"
                >
                  median {r.minutes} minutes
                </text>
              </g>
            ))}
          </g>
        </svg>
      )}
    </div>
  );
}

export function S3VoteWindow({ def, variant }: SceneProps) {
  const still = useReducedMotion();
  const [early, late] = VOTE_WINDOW.perBatch;
  return (
    <Scene
      def={def}
      variant={variant}
      lead={
        variant === "story"
          ? "Why FrostLine stops before the vote: once a vote starts, the target is public. The gap from vote to freeze has closed year by year."
          : undefined
      }
    >
      <div className="flex h-full flex-col gap-5">
        <Glass className="flex min-h-0 flex-1 flex-col p-5" lift={false}>
          <p className="text-sm text-mist">
            Median gap from the public vote to the executed freeze, per freeze batch
          </p>
          <VoteTimeline moving={variant === "story" && !still} />
          <p className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-sm text-mist">
            <span className="flex items-center gap-2">
              <Vote aria-hidden="true" className="size-4 text-vote" /> The vote is made public
            </span>
            <span className="flex items-center gap-2">
              <Snowflake aria-hidden="true" className="size-4 text-freeze" /> The freeze executes
            </span>
          </p>
        </Glass>
        <div className="grid gap-5 @3xl:grid-cols-2">
          <Glass className="p-5" lift={false} delay={0.1}>
            <h3 className="font-display text-xl">Why we stop before the vote</h3>
            <p className="mt-2 text-mist">
              A model that cuts at the freeze has seen activity from after the target was public,
              and by a different amount in its learning and test years. FrostLine observes every
              wallet at S minus 1 hour at the latest (leakage check L1).
            </p>
          </Glass>
          <Glass className="p-5" lift={false} delay={0.15}>
            <h3 className="font-display text-xl">What the chain shows</h3>
            <p className="mt-2 text-mist">
              <Num
                value={VOTE_WINDOW.matched}
                text={fmtInt(VOTE_WINDOW.matched)}
                source={VOTE_WINDOW.source}
                className="text-snow"
              />{" "}
              of{" "}
              <Num
                value={VOTE_WINDOW.freezes}
                text={fmtInt(VOTE_WINDOW.freezes)}
                source={VOTE_WINDOW.source}
                className="text-snow"
              />{" "}
              freezes matched to their votes. Median gap per freeze batch:{" "}
              <Num
                value={VOTE_WINDOW.overallPerBatch}
                text={`${VOTE_WINDOW.overallPerBatch} minutes`}
                source={VOTE_WINDOW.source}
                className="text-snow"
              />{" "}
              overall,{" "}
              <Num value={early.minutes} source={VOTE_WINDOW.source} className="text-snow" /> in{" "}
              <span className="whitespace-nowrap">{early.years}</span> and{" "}
              <Num value={late.minutes} source={VOTE_WINDOW.source} className="text-snow" /> in{" "}
              <span className="whitespace-nowrap">{late.years}</span>. Per freeze it is{" "}
              <Num
                value={VOTE_WINDOW.overallPerFreeze}
                text={`${VOTE_WINDOW.overallPerFreeze} minutes`}
                source={VOTE_WINDOW.source}
                className="text-snow"
              />
              , because one 779-wallet batch distorts the per-freeze figure.
            </p>
          </Glass>
        </div>
      </div>
    </Scene>
  );
}

// --- Scene 4: how early, the frost line ----------------------------------------------------------

const SERIES = [
  { key: "model", label: "Our model", stroke: "var(--color-warning)", dash: undefined },
  { key: "single", label: "Strongest single number", stroke: "var(--color-mist)", dash: undefined },
  { key: "checklist", label: "Checklist", stroke: "var(--color-steel)", dash: "6 5" },
] as const;

function LeadTimeChart({ rows }: { rows: LeadTimeRow[] }) {
  const [box, { w, h }] = useSize<HTMLDivElement>();
  const m = { l: 52, r: 18, t: 14, b: 44 };
  const x = scalePoint<string>()
    .domain(rows.map((r) => r.moment))
    .range([m.l, Math.max(m.l + 1, w - m.r)])
    .padding(0.3);
  const y = scaleLinear()
    .domain([0.5, 1])
    .range([Math.max(m.t + 1, h - m.b), m.t]);
  const at = (r: LeadTimeRow) => x(r.moment) ?? 0;
  // A series is drawn where it has values; its band only where every point has an interval.
  const paths = SERIES.flatMap((s) => {
    const points = rows.filter((r) => r[s.key] !== null);
    if (!points.length) return [];
    const pick = (r: LeadTimeRow) => r[s.key] as Interval;
    const banded = points.every((r) => pick(r).lo !== null && pick(r).hi !== null);
    return [
      {
        ...s,
        line:
          line<LeadTimeRow>()
            .x(at)
            .y((r) => y(pick(r).mid))
            .curve(curveMonotoneX)(points) ?? "",
        band: banded
          ? (area<LeadTimeRow>()
              .x(at)
              .y0((r) => y(pick(r).lo ?? pick(r).mid))
              .y1((r) => y(pick(r).hi ?? pick(r).mid))
              .curve(curveMonotoneX)(points) ?? "")
          : "",
      },
    ];
  });
  const seven = rows.find((r) => r.moment === "7d");
  return (
    <figure className="flex h-full min-h-0 flex-col">
      <div ref={box} className="min-h-32 flex-1">
        {w > 0 && h > 0 && (
          <svg
            width={w}
            height={h}
            role="img"
            aria-label="AUROC at each of the eight moments before the vote"
          >
            <title>Lead-time curves at the eight moments</title>
            {[0.5, 0.6, 0.7, 0.8, 0.9, 1].map((v) => (
              <g key={v}>
                <line
                  x1={m.l}
                  x2={w - m.r}
                  y1={y(v)}
                  y2={y(v)}
                  stroke="var(--color-steel)"
                  strokeOpacity="0.25"
                />
                <text
                  x={m.l - 8}
                  y={y(v) + 4}
                  textAnchor="end"
                  className="fill-mist font-mono text-[11px]"
                >
                  {fmt1(v)}
                </text>
              </g>
            ))}
            {seven && (
              <g>
                <line
                  x1={at(seven)}
                  x2={at(seven)}
                  y1={m.t}
                  y2={h - m.b}
                  stroke="var(--color-freeze)"
                  strokeOpacity="0.5"
                  strokeDasharray="3 5"
                />
                <text x={at(seven) + 6} y={m.t + 12} className="fill-freeze text-[11px]">
                  the four checks are made here
                </text>
              </g>
            )}
            {paths.map((p) => (
              <path
                key={`${p.key}-band`}
                d={p.band}
                fill={p.stroke}
                fillOpacity={p.key === "model" ? 0.16 : 0.08}
              />
            ))}
            {paths.map((p) => (
              <path
                key={p.key}
                d={p.line}
                fill="none"
                stroke={p.stroke}
                strokeWidth={p.key === "model" ? 2.6 : 1.6}
                strokeDasharray={p.dash}
              />
            ))}
            {rows.map((r) => (
              <text
                key={r.moment}
                x={at(r)}
                y={h - m.b + 20}
                textAnchor="middle"
                className="fill-mist text-[11px]"
              >
                {r.label}
              </text>
            ))}
            <text
              x={(m.l + w - m.r) / 2}
              y={h - 4}
              textAnchor="middle"
              className="fill-mist text-[11px]"
            >
              time before the public vote
            </text>
            <text
              transform={`translate(13 ${(m.t + h - m.b) / 2}) rotate(-90)`}
              textAnchor="middle"
              className="fill-mist text-[11px]"
            >
              AUROC
            </text>
          </svg>
        )}
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-mist">
        {paths.map((s) => (
          <span key={s.key} className="flex items-center gap-2">
            <svg width="22" height="6" aria-hidden="true">
              <line
                x1="0"
                x2="22"
                y1="3"
                y2="3"
                stroke={s.stroke}
                strokeWidth="2.5"
                strokeDasharray={s.dash}
              />
            </svg>
            {s.label}
          </span>
        ))}
        {paths.some((p) => p.band) && (
          <span>Bands: 95% intervals from resampling freeze batches.</span>
        )}
      </figcaption>
    </figure>
  );
}

const SHARD = "M0,-7 L4,0 L0,7 L-4,0 Z";

function Replay({ data, autoplay }: { data: ReplayData; autoplay: boolean }) {
  const { line, days, points } = data;
  const [box, { w, h }] = useSize<HTMLDivElement>();
  const [day, setDay] = useState(autoplay ? days : Math.min(7, days));
  const [playing, setPlaying] = useState(autoplay);
  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => setDay((d) => (d <= 0 ? days : d - 1)), 110);
    return () => window.clearInterval(id);
  }, [playing, days]);
  const pad = 16;
  const y = scaleLinear()
    .domain([0, 1])
    .range([Math.max(pad + 1, h - pad), pad]);
  const px = (p: ReplayPoint) => pad + p.x * Math.max(0, w - 2 * pad);
  // A wallet is drawn and counted only on the days it was scored.
  const score = (p: ReplayPoint) => p.path[day] ?? null;
  const seen = points.filter((p) => score(p) !== null);
  const later = seen.filter((p) => p.later);
  const others = seen.filter((p) => !p.later);
  const above = (p: ReplayPoint) => (score(p) ?? 0) >= line;
  const laterAbove = later.filter(above).length;
  const othersAbove = others.filter(above).length;
  return (
    <div className="flex h-full flex-col gap-3">
      {/* Its own layer (styles.css), so its nine steps a second repaint only the replay. */}
      <div ref={box} className="replay-layer min-h-24 flex-1">
        {w > 0 && h > 0 && (
          <svg
            width={w}
            height={h}
            role="img"
            aria-label="Later-frozen wallets and anonymous comparison wallets against the warning line"
          >
            <title>The replay</title>
            {/* A soft halo drawn as a gradient: an SVG blur filter on each shard was painted again
                at every step, and held the timing page under 80 frames a second (11 December). */}
            <defs>
              <radialGradient id="shard-halo">
                <stop offset="0%" style={{ stopColor: "var(--color-freeze)", stopOpacity: 0.5 }} />
                <stop offset="100%" style={{ stopColor: "var(--color-freeze)", stopOpacity: 0 }} />
              </radialGradient>
            </defs>
            {others.map((p) => (
              <circle
                key={p.id}
                cx={px(p)}
                cy={y(score(p) ?? 0)}
                r={2.6}
                fill="var(--color-steel)"
                fillOpacity="0.8"
              />
            ))}
            <line
              className="warning-line"
              x1={0}
              x2={w}
              y1={y(line)}
              y2={y(line)}
              stroke="var(--color-warning)"
              strokeWidth="2"
            />
            <text x={w - 6} y={y(line) - 8} textAnchor="end" className="fill-warning text-[12px]">
              warning line
            </text>
            {later.map((p) => (
              <g key={p.id} transform={`translate(${px(p)} ${y(score(p) ?? 0)})`}>
                {above(p) && <circle r={11} fill="url(#shard-halo)" />}
                <path d={SHARD} fill="var(--color-freeze)" fillOpacity={above(p) ? 1 : 0.55} />
              </g>
            ))}
          </svg>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-4" data-own-keys="">
        <button
          type="button"
          className="chip"
          onClick={() => setPlaying((on) => !on)}
          aria-label={playing ? "Pause the replay" : "Play the replay"}
        >
          {playing ? (
            <Pause aria-hidden="true" className="size-4" />
          ) : (
            <Play aria-hidden="true" className="size-4" />
          )}
        </button>
        <Slider.Root
          className="slider w-72"
          min={0}
          max={days}
          step={1}
          inverted
          value={[day]}
          onValueChange={([v]) => {
            setPlaying(false);
            if (v !== undefined) setDay(v);
          }}
          aria-label="Days before the vote"
        >
          <Slider.Track className="slider-track">
            <Slider.Range className="slider-range" />
          </Slider.Track>
          <Slider.Thumb className="slider-thumb" aria-label="Days before the vote" />
        </Slider.Root>
        <p className="text-sm text-mist">
          <span className="font-mono text-snow">{day}</span> days before the vote:{" "}
          <span className="text-freeze">{laterAbove}</span> of {later.length} later-frozen wallets
          and <span className="text-snow">{othersAbove}</span> of {others.length} comparison wallets
          above the line.
        </p>
      </div>
    </div>
  );
}

export function S4FrostLine({ def, variant }: SceneProps) {
  const leads = useLeadTimes();
  const replay = useReplay();
  const counts = useHonestCounts();
  const still = useReducedMotion();
  const story = variant === "story";
  const scene = mix(leads.sample, counts.sample, replay.sample);
  const c = counts.data["1000"];
  return (
    <Scene
      def={def}
      variant={variant}
      sample={scene}
      lead={
        story
          ? "How far ahead of the public vote the warnings come. Later-frozen wallets, as they looked on past dates, beside anonymous comparison wallets."
          : undefined
      }
    >
      <div className={`grid h-full min-h-0 gap-5 ${story ? "grid-rows-[1.1fr_1fr]" : ""}`}>
        <div className="grid min-h-0 gap-5 @4xl:grid-cols-[1.6fr_1fr]">
          <Glass className="flex min-h-0 flex-col p-5" lift={false}>
            <PanelBadge scene={scene} sample={leads.sample} />
            <LeadTimeChart rows={leads.data} />
          </Glass>
          <Glass className="flex min-h-0 flex-col gap-3 p-5" lift={false} delay={0.08}>
            <PanelBadge scene={scene} sample={counts.sample} />
            <div>
              <h3 className="font-display text-xl">Per 1,000 warnings</h3>
              <p className="text-xs text-mist">With the line set for 1,000 warnings a month</p>
            </div>
            {/* The three counts stand in the middle of the panel, larger on a tall screen. */}
            <dl className="flex flex-1 flex-col justify-center gap-3 tall:gap-5">
              {[
                { label: "Right", v: c?.right ?? null, tone: "text-freeze", icon: CircleCheck },
                { label: "Early", v: c?.early ?? null, tone: "text-freeze", icon: Snowflake },
                { label: "Wrong", v: c?.wrong ?? null, tone: "text-mist", icon: CircleX },
              ].map(({ label, v, tone, icon: Icon }) => (
                <div key={label} className="flex items-baseline justify-between gap-3">
                  <dt className="flex items-center gap-2 text-snow">
                    <Icon aria-hidden="true" className={`size-4 ${tone}`} /> {label}
                  </dt>
                  <dd>
                    {v ? (
                      <Num
                        value={v.mid}
                        text={fmtInt(v.mid)}
                        source={sourceOf(counts.sample)}
                        className={`font-mono text-3xl ${story ? "tall:text-5xl" : ""} ${tone}`}
                      />
                    ) : (
                      <NoValue className={`font-mono text-3xl ${story ? "tall:text-5xl" : ""}`} />
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          </Glass>
        </div>
        <Glass className="flex min-h-0 flex-col p-5" lift={false} delay={0.12}>
          <PanelBadge scene={scene} sample={replay.sample} />
          <Replay data={replay.data} autoplay={story && !still} />
        </Glass>
      </div>
    </Scene>
  );
}

// --- Scene 5: the honest count -----------------------------------------------------------------

const REACH = [10, 20, 50, 100, 200, 500, 1000];

/** The ribbons' scale: the smallest of these reaches that holds every value, so an interval of a
 * few per 1,000 is drawn wide enough to see. Right and Early share it, from 0; Wrong mirrors it,
 * up to 1,000. Each ribbon writes its scale's two ends. */
function reachOf(n: number): number {
  return REACH.find((r) => n <= r) ?? 1000;
}

/** A count's 95% interval in words, or why there is none. */
function intervalText(v: Interval, write: (n: number) => string): string {
  return v.lo !== null && v.hi !== null
    ? fmtInterval(v.lo, v.hi, write)
    : "No interval in this result";
}

function Ribbon({ v, domain, tone }: { v: Interval; domain: [number, number]; tone: string }) {
  const x = scaleLinear().domain(domain).range([8, 292]).clamp(true);
  const id = useId();
  const band = v.lo !== null && v.hi !== null ? { lo: x(v.lo), hi: x(v.hi) } : null;
  return (
    <svg
      viewBox="0 0 300 40"
      className="w-full"
      role="img"
      aria-label={`${fmtInt(v.mid)}: ${intervalText(v, fmtInt)}, on a scale from ${fmtInt(domain[0])} to ${fmtInt(domain[1])}`}
    >
      <title>{intervalText(v, fmtInt)}</title>
      <defs>
        <filter id={id} x="-20%" y="-200%" width="140%" height="500%">
          <feGaussianBlur stdDeviation="4" />
        </filter>
      </defs>
      <line x1={8} x2={292} y1={20} y2={20} stroke="var(--color-steel)" strokeOpacity="0.4" />
      {band && (
        <>
          <rect
            x={band.lo}
            y={13}
            width={band.hi - band.lo}
            height={14}
            rx={7}
            fill={tone}
            fillOpacity="0.45"
            filter={`url(#${id})`}
          />
          <rect
            x={band.lo}
            y={16}
            width={band.hi - band.lo}
            height={8}
            rx={4}
            fill={tone}
            fillOpacity="0.55"
          />
        </>
      )}
      <line x1={x(v.mid)} x2={x(v.mid)} y1={9} y2={31} stroke="var(--color-snow)" strokeWidth="2" />
      <text x={8} y={39} className="fill-mist font-mono text-[9px]">
        {fmtInt(domain[0])}
      </text>
      <text x={292} y={39} textAnchor="end" className="fill-mist font-mono text-[9px]">
        {fmtInt(domain[1])}
      </text>
    </svg>
  );
}

function CountCard({
  title,
  note,
  v,
  domain,
  tone,
  colour,
  icon: Icon,
  delay,
  source,
}: {
  title: string;
  note: string;
  v: Interval | null;
  domain: [number, number];
  tone: string;
  colour: string;
  icon: typeof CircleCheck;
  delay: number;
  source: string;
}) {
  const shown = useRolling(v?.mid ?? 0);
  return (
    <Glass className="flex flex-col gap-3 p-5" delay={delay}>
      <span className={`flex items-center gap-2 ${tone}`}>
        <Icon aria-hidden="true" className="size-5" />
        <span className="font-display text-2xl">{title}</span>
      </span>
      {v ? (
        <>
          <Num
            value={v.mid}
            text={fmtInt(Math.round(shown))}
            source={source}
            className={`self-start font-mono text-6xl ${tone}`}
          />
          <Ribbon v={v} domain={domain} tone={colour} />
          <p className="text-sm text-mist">
            {intervalText(v, fmtInt)}. {note}
          </p>
        </>
      ) : (
        <>
          <NoValue className="self-start font-mono text-6xl" />
          <p className="text-sm text-mist">Not in this result. {note}</p>
        </>
      )}
    </Glass>
  );
}

/** The 1,000 dots' numbers, 0 to 999: each dot's place in reading order, and its key. */
const DOTS = Array.from({ length: 1000 }, (_, i) => i);

/** Every one of 1,000 warnings at this line as one dot, row by row: the right ones lit, and the
 * early ones among them ringed (PK8). The dots are the cards' middle values rounded to whole
 * warnings, so they say what the cards say, without the intervals. The grid takes the shape that
 * gives the largest dots in its panel. */
function Thousand({ right, early }: { right: Interval; early: Interval | null }) {
  const [box, { w, h }] = useSize<HTMLDivElement>();
  const lit = Math.min(1000, Math.max(0, Math.round(right.mid)));
  const ringed = early ? Math.min(lit, Math.max(0, Math.round(early.mid))) : 0;
  const shapes = [25, 40, 50, 100].map((cols) => ({
    cols,
    cell: Math.floor(Math.min(w / cols, (h * cols) / 1000)),
  }));
  const { cols, cell } = shapes.reduce((a, b) => (b.cell > a.cell ? b : a));
  const label = `1,000 warnings as dots: ${fmtInt(lit)} right, ${fmtInt(ringed)} of them early, and ${fmtInt(1000 - lit)} wrong`;
  return (
    <div ref={box} className="flex min-h-0 flex-1 items-center justify-center">
      {cell >= 6 && (
        <svg width={cols * cell} height={(1000 / cols) * cell} role="img" aria-label={label}>
          <title>{label}</title>
          {DOTS.map((i) => {
            const cx = (i % cols) * cell + cell / 2;
            const cy = Math.floor(i / cols) * cell + cell / 2;
            if (i >= lit) {
              return <circle key={i} cx={cx} cy={cy} r={cell * 0.26} className="thousand-dot" />;
            }
            return (
              <g key={i} className="thousand-lit">
                <circle cx={cx} cy={cy} r={cell * 0.34} />
                {i < ringed && <circle cx={cx} cy={cy} r={cell * 0.48} className="thousand-ring" />}
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}

const viewKey = (v: WarningsAMonth) => String(v) as `${WarningsAMonth}`;

export function S5HonestCount({ def, variant }: SceneProps) {
  const { data, sample } = useHonestCounts();
  const views = VIEWS.filter((v) => data[viewKey(v)]);
  const [picked, setView] = useState<WarningsAMonth>(1000);
  const view = views.includes(picked) ? picked : (views.at(-1) ?? 1000);
  const c = data[viewKey(view)];
  const source = sourceOf(sample);
  const top = (v: Interval | null | undefined) => (v ? (v.hi ?? v.mid) : 0);
  const reach = reachOf(Math.max(top(c?.right), top(c?.early)));
  const wrongReach = reachOf(c?.wrong ? 1000 - (c.wrong.lo ?? c.wrong.mid) : 0);
  return (
    <Scene
      def={def}
      variant={variant}
      sample={sample}
      lead={
        variant === "story"
          ? "Per 1,000 warnings: how many were right, how many came early, and how many were wrong."
          : undefined
      }
    >
      <div className="flex h-full flex-col gap-5">
        <ToggleGroup.Root
          type="single"
          value={String(view)}
          onValueChange={(v) => {
            if (v) setView(Number(v) as WarningsAMonth);
          }}
          aria-label="Warning line set for this many warnings a month"
          className="flex flex-wrap gap-1.5"
          data-own-keys=""
        >
          {views.map((v) => (
            <ToggleGroup.Item key={v} value={String(v)} className="chip">
              Line for {fmtInt(v)} warnings a month
            </ToggleGroup.Item>
          ))}
        </ToggleGroup.Root>
        <div className="grid gap-5 @3xl:grid-cols-3">
          <CountCard
            key={`r${view}`}
            title="Right"
            icon={CircleCheck}
            tone="text-freeze"
            colour="var(--color-freeze)"
            v={c?.right ?? null}
            domain={[0, reach]}
            delay={0}
            source={source}
            note="Voted on within 30 days of the warning."
          />
          <CountCard
            key={`e${view}`}
            title="Early"
            icon={Snowflake}
            tone="text-freeze"
            colour="var(--color-freeze)"
            v={c?.early ?? null}
            domain={[0, reach]}
            delay={0.08}
            source={source}
            note="Right, and at least 7 days before the vote."
          />
          <CountCard
            key={`w${view}`}
            title="Wrong"
            icon={CircleX}
            tone="text-mist"
            colour="var(--color-mist)"
            v={c?.wrong ?? null}
            domain={[1000 - wrongReach, 1000]}
            delay={0.16}
            source={source}
            note="No vote within 30 days."
          />
        </div>
        {/* On a page with the height for it, the same count as 1,000 dots (PK8). */}
        {variant === "story" && c?.right && (
          <Glass
            key={`t${view}`}
            className="hidden min-h-40 flex-1 flex-col gap-3 p-5 tall:flex"
            lift={false}
            delay={0.24}
          >
            <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
              <h3 className="font-display text-xl">1,000 warnings, one dot each</h3>
              <p className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-mist">
                <span className="flex items-center gap-2">
                  <span aria-hidden="true" className="thousand-key thousand-key-lit" /> Right
                </span>
                <span className="flex items-center gap-2">
                  <span aria-hidden="true" className="thousand-key thousand-key-ring" /> Early,
                  among the right
                </span>
                <span className="flex items-center gap-2">
                  <span aria-hidden="true" className="thousand-key" /> Wrong
                </span>
                <span>Rounded to whole warnings</span>
              </p>
            </div>
            <Thousand right={c.right} early={c.early ?? null} />
          </Glass>
        )}
        {views.length < VIEWS.length && (
          <p className="max-w-4xl text-sm text-mist">
            This result sets the line for {views.map((v) => fmtInt(v)).join(" and ")} warnings a
            month only.
          </p>
        )}
        {view === 100 && (
          <p className="max-w-4xl text-sm text-mist">
            About this line: in the replay each sampled comparison wallet stands for 600 wallets, so
            on the three Tune months, where the line was set, the count moves in steps of 200 a
            month. 100 a month is finer than the replay can measure: this line gave about one
            warning a month on Tune.
          </p>
        )}
        <p className="max-w-4xl text-sm text-mist">
          Counted in a calendar replay that scores every active wallet each day without knowing who
          will be frozen. Precision measured this way is a lower bound: some wallets not frozen at
          the time may be frozen later, or may be cases nobody has found.
        </p>
      </div>
    </Scene>
  );
}

// --- Scene 6: fair and clear -------------------------------------------------------------------

interface Shape {
  d: string;
  fill: string;
}

// One shape and colour per freeze type, in the order of the type names; a point whose type is not
// known is a small grey dot.
const SHAPES: Shape[] = [
  { d: "M0,-4.5 A4.5,4.5 0 1 1 0,4.5 A4.5,4.5 0 1 1 0,-4.5 Z", fill: "var(--color-freeze)" },
  { d: "M0,-5.5 L5,0 L0,5.5 L-5,0 Z", fill: "var(--color-snow)" },
  { d: "M0,-5.5 L5,4 L-5,4 Z", fill: "var(--color-mist)" },
  { d: "M-4,-4 H4 V4 H-4 Z", fill: "var(--color-flow)" },
];
const NO_TYPE: Shape = {
  d: "M0,-2.5 A2.5,2.5 0 1 1 0,2.5 A2.5,2.5 0 1 1 0,-2.5 Z",
  fill: "var(--color-steel)",
};

/** What the sample's made-up type names stand for. */
const TYPE_WORD: Record<string, string> = {
  Lists: "On a sanctions list",
  Scams: "Scam reports",
  Undone: "Released by the issuer",
};

/** The freeze origins in P6's report, written as plan 5.2 words them: "on none of the four lists"
 * is not "no public reason" (audit log, item 3). Other type names are shown as they come. */
const ORIGIN_NAME: Record<string, string> = {
  OFAC: "OFAC list",
  "other list": "UK, EU or NBCTF list",
  "none of the four lists": "On none of the four lists",
};
const typeName = (t: string) => ORIGIN_NAME[t] ?? t;

function typesOf(points: StarPoint[]): string[] {
  return [...new Set(points.flatMap((p) => (p.type === null ? [] : [p.type])))].sort();
}

function shapeOf(type: string | null, types: string[]): Shape {
  const i = type === null ? -1 : types.indexOf(type);
  return i < 0 ? NO_TYPE : (SHAPES[i % SHAPES.length] ?? NO_TYPE);
}

function StarMap({ points, types, type }: { points: StarPoint[]; types: string[]; type: string }) {
  const [box, { w, h }] = useSize<HTMLDivElement>();
  const pad = 18;
  return (
    <div ref={box} className="h-full min-h-64">
      {w > 0 && h > 0 && (
        <svg
          width={w}
          height={h}
          role="img"
          aria-label="Frozen wallets placed by their features, shaped by freeze type"
        >
          <title>Map of frozen wallets by type</title>
          {points.map((p) => {
            const chosen = type === "All" || p.type === type;
            let px = p.x;
            let py = p.y;
            if (type !== "All") {
              if (chosen) {
                px = 0.5 + (p.x - 0.5) * 0.55;
                py = 0.5 + (p.y - 0.5) * 0.55;
              } else {
                const a = Math.atan2(p.y - 0.5, p.x - 0.5);
                px = 0.5 + Math.cos(a) * 0.47;
                py = 0.5 + Math.sin(a) * 0.45;
              }
            }
            const shape = shapeOf(p.type, types);
            return (
              <g
                key={p.id}
                className="star"
                style={{
                  transform: `translate(${pad + px * (w - 2 * pad)}px, ${pad + py * (h - 2 * pad)}px)`,
                  opacity: chosen ? 0.95 : 0.15,
                }}
              >
                <path d={shape.d} fill={shape.fill} />
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}

function Legend({ shape, label }: { shape: Shape; label: string }) {
  return (
    <span className="flex items-center gap-2">
      <svg width="12" height="12" viewBox="-6 -6 12 12" aria-hidden="true">
        <path d={shape.d} fill={shape.fill} />
      </svg>
      {label}
    </span>
  );
}

export function S6FairClear({ def, variant }: SceneProps) {
  const sets = useSets();
  const grid = useTypeGrid();
  const map = useStarMap();
  const types = typesOf(map.data);
  const [picked, setType] = useState("All");
  const type = types.includes(picked) ? picked : "All";
  const scene = mix(sets.sample, grid.sample, map.sample);
  const x = scaleLinear().domain([0.5, 1]).range([0, 100]).clamp(true);
  return (
    <Scene
      def={def}
      variant={variant}
      sample={scene}
      lead={
        variant === "story"
          ? "Against look-alike wallets, by freeze type, and learning on one type while testing on another."
          : undefined
      }
    >
      <div className="grid h-full min-h-0 gap-5 @4xl:grid-cols-[1fr_1.15fr]">
        <div className="flex min-h-0 flex-col gap-5">
          <Glass className="p-5" lift={false}>
            <PanelBadge scene={scene} sample={sets.sample} />
            <h3 className="font-display text-xl">Set A and Set B</h3>
            <ul className="mt-3 grid gap-3">
              {sets.data.map((s) => {
                const a = s.auroc;
                return (
                  <li
                    key={s.key}
                    className="grid grid-cols-[10rem_1fr_3.5rem] items-center gap-x-3 gap-y-0.5"
                  >
                    <span className="text-sm text-snow">{s.name}</span>
                    <span className="relative h-2 rounded-full bg-white/5">
                      {a && a.lo !== null && a.hi !== null && (
                        <span
                          className="absolute inset-y-0 rounded-full bg-freeze/60"
                          style={{ left: `${x(a.lo)}%`, width: `${x(a.hi) - x(a.lo)}%` }}
                        />
                      )}
                      {a && (
                        <span
                          className="absolute -inset-y-1 w-0.5 bg-snow"
                          style={{ left: `${x(a.mid)}%` }}
                        />
                      )}
                    </span>
                    {a ? (
                      <Num
                        value={a.mid}
                        text={fmt2(a.mid)}
                        source={sourceOf(sets.sample)}
                        className="justify-self-end font-mono text-snow"
                      />
                    ) : (
                      <NoValue className="justify-self-end font-mono" />
                    )}
                    <span className="col-start-2 col-end-4 text-xs text-mist">
                      {a ? intervalText(a, fmt2) : "Not in this result"}
                    </span>
                  </li>
                );
              })}
            </ul>
            <p className="mt-3 text-xs text-mist">
              AUROC at 7 days before the vote, from 0.5 to 1. Set A is drawn from the population;
              Set B matches it on activity, size and age, so it is the harder test.
            </p>
          </Glass>
          <Glass className="p-5" lift={false} delay={0.08}>
            <PanelBadge scene={scene} sample={grid.sample} />
            <h3 className="font-display text-xl">Learn on one type, test on another</h3>
            <table className="mt-3 w-full border-separate border-spacing-1 text-sm">
              <thead>
                <tr>
                  <th className="text-left text-xs font-normal text-mist">Learn on ↓ test on →</th>
                  {grid.data.types.map((t) => (
                    <th key={t} className="text-xs font-normal text-mist">
                      {typeName(t)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {grid.data.types.map((row, i) => (
                  <tr key={row}>
                    <th className="text-left font-normal text-snow">{typeName(row)}</th>
                    {grid.data.types.map((col, j) => {
                      const v = grid.data.grid[i]?.[j] ?? null;
                      // At most 35% ice, so white figures keep 4.5 to 1 on the brightest cell.
                      const tint = v === null ? 0 : Math.min(35, Math.max(0, (v - 0.5) * 70));
                      return (
                        <td
                          key={col}
                          className="rounded-md text-center font-mono text-snow"
                          style={{
                            background: `color-mix(in oklab, var(--color-freeze) ${Math.round(tint)}%, transparent)`,
                          }}
                        >
                          {v === null ? (
                            <NoValue />
                          ) : (
                            <Num value={v} text={fmt2(v)} source={sourceOf(grid.sample)} />
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-3 text-xs text-mist">
              AUROC at 7 days before the vote.
              {grid.data.types.some((t) => t in ORIGIN_NAME) &&
                " The four lists: OFAC, the UK's, the EU's and Israel's NBCTF."}
            </p>
          </Glass>
        </div>
        <Glass className="flex min-h-0 flex-col p-5" lift={false} delay={0.12}>
          <PanelBadge scene={scene} sample={map.sample} />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="font-display text-xl">Frozen wallets by type</h3>
            {types.length > 0 && (
              <ToggleGroup.Root
                type="single"
                value={type}
                onValueChange={(v) => {
                  if (v) setType(v);
                }}
                aria-label="Freeze type"
                className="flex flex-wrap gap-1.5"
                data-own-keys=""
              >
                {["All", ...types].map((t) => (
                  <ToggleGroup.Item key={t} value={t} className="chip">
                    {typeName(t)}
                  </ToggleGroup.Item>
                ))}
              </ToggleGroup.Root>
            )}
          </div>
          <div className="min-h-0 flex-1">
            <StarMap points={map.data} types={types} type={type} />
          </div>
          <p className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-mist">
            {types.map((t) => (
              <Legend
                key={t}
                shape={shapeOf(t, types)}
                label={TYPE_WORD[t] ? `${t}: ${TYPE_WORD[t]}` : typeName(t)}
              />
            ))}
            {map.data.some((p) => p.type === null) && (
              <Legend shape={NO_TYPE} label="Type not known" />
            )}
          </p>
        </Glass>
      </div>
    </Scene>
  );
}

// --- Scene 7: can it be tricked? ---------------------------------------------------------------

const SPARKS = Array.from({ length: 9 }, (_, i) => ({ id: `k${i}`, k: i, y: 40 + i * 27 }));

function Sparks({ shield }: { shield: boolean }) {
  return (
    <svg
      viewBox="0 0 600 300"
      className="h-full w-full"
      role="img"
      aria-label={
        shield ? "Planted payments slide off a glass shield" : "Planted payments reach the wallet"
      }
    >
      <title>Planted payments</title>
      {SPARKS.map((s) => (
        <circle
          key={s.id}
          className={shield ? "spark spark-deflect" : "spark spark-hit"}
          cx={10}
          cy={s.y}
          r={3.5}
          fill="var(--color-flow)"
          style={{
            animationDelay: `${s.k * 0.37}s`,
            ["--k" as string]: s.k,
            ["--dy" as string]: `${150 - s.y}px`,
            ["--slide" as string]: `${s.y < 150 ? -150 : 150}px`,
          }}
        />
      ))}
      <path
        d="M380 60 Q 352 150 380 240"
        fill="none"
        stroke="var(--color-freeze)"
        strokeWidth="10"
        strokeLinecap="round"
        strokeOpacity={shield ? 0.55 : 0}
        style={{ transition: "stroke-opacity 0.6s" }}
      />
      {/* The drawing is scaled to its panel, about two thirds of its own size on a 1920 x 1080
          screen: the words are written large enough to read at 13 CSS pixels there. */}
      <circle
        cx={480}
        cy={150}
        r={66}
        fill="rgb(255 255 255 / 0.06)"
        stroke="rgb(255 255 255 / 0.3)"
      />
      <text x={480} y={145} textAnchor="middle" className="fill-snow text-[20px]">
        Simulated
      </text>
      <text x={480} y={170} textAnchor="middle" className="fill-snow text-[20px]">
        wallet
      </text>
    </svg>
  );
}

export function S7Tricked({ def, variant }: SceneProps) {
  const { data, sample } = useFraming();
  const [version, setVersion] = useState<Version>("Full");
  const trace = data.meter?.[version] ?? null;
  const final = trace?.at(-1) ?? null;
  const payments = trace ? trace.length - 1 : 8;
  const line = data.lines?.[version] ?? LINE; // each version warns above its own line
  const cost = data.medianCost[version] ?? null;
  const framed = data.framed[version] ?? [];
  const source = sourceOf(sample);
  const verdict =
    final === null
      ? "The meter is not in this result."
      : `${final >= line ? "Above" : "Below"} this version's warning line, ${fmtScore(line)}`;
  return (
    <Scene
      def={def}
      variant={variant}
      sample={sample}
      lead={
        variant === "story"
          ? "Simulated wallets receive planted payments that anyone could send. Do their scores move? Aggregates only."
          : undefined
      }
    >
      <div className="flex h-full flex-col gap-5">
        <ToggleGroup.Root
          type="single"
          value={version}
          onValueChange={(v) => {
            if (v) setVersion(v as Version);
          }}
          aria-label="Model version"
          className="flex gap-1.5"
          data-own-keys=""
        >
          {VERSIONS.map((v) => (
            <ToggleGroup.Item key={v} value={v} className="chip">
              {v}
            </ToggleGroup.Item>
          ))}
        </ToggleGroup.Root>
        <div className="grid min-h-0 flex-1 gap-5 @4xl:grid-cols-[1.3fr_0.55fr_1fr]">
          <Glass className="flex min-h-0 flex-col p-5" lift={false}>
            <div className="min-h-32 flex-1">
              <Sparks shield={version !== "Full"} />
            </div>
            <p className="text-sm text-mist">
              {version === "Full"
                ? "Full: every record counts, including ones a stranger can write for free."
                : version === "Clean"
                  ? "Clean: free-to-write records are removed, so the junk slides off."
                  : "Owner-only: only records the wallet signed itself count."}
            </p>
          </Glass>
          <Glass
            className="flex flex-col items-center justify-center gap-3 p-5"
            lift={false}
            delay={0.08}
          >
            <p className="text-center text-sm text-mist">
              Median resemblance after {payments} planted payments of 10 USDT
            </p>
            <div
              className="relative h-56 w-10 overflow-hidden rounded-full bg-white/5 short:h-40 tall:h-72"
              role="img"
              aria-label={
                final === null ? verdict : `Median resemblance ${fmtScore(final)}: ${verdict}`
              }
            >
              <div
                className="absolute inset-x-0 bottom-0 rounded-full bg-gradient-to-t from-flow/40 to-snow/80 transition-[height] duration-1000"
                style={{ height: `${(final ?? 0) * 100}%` }}
              />
              <div
                className="warning-line absolute inset-x-0 h-0.5 bg-warning"
                style={{ bottom: `${line * 100}%` }}
              />
            </div>
            {final === null ? (
              <NoValue className="font-mono text-3xl" />
            ) : (
              <Num
                value={final}
                text={fmtScore(final)}
                source={source}
                className="font-mono text-3xl text-snow"
              />
            )}
            <p className="text-center text-xs text-mist">{verdict}</p>
          </Glass>
          <Glass className="flex flex-col gap-3 p-5" lift={false} delay={0.12}>
            <h3 className="font-display text-xl">Cost to push one over the line</h3>
            {/* The bars stand in the middle of the panel, wider apart on a tall screen. */}
            <div className="flex flex-1 flex-col justify-center gap-3">
              <ul className="grid gap-2 tall:gap-3">
                {BUDGETS.map((b, i) => {
                  const share = framed[i] ?? null;
                  return (
                    <li
                      key={b}
                      className="grid grid-cols-[6.5rem_1fr_3rem] items-center gap-3 text-sm"
                    >
                      <span className="text-mist">{b}</span>
                      <span className="h-1.5 overflow-hidden rounded-full bg-white/5">
                        <span
                          className="block h-full rounded-full bg-warning/70 transition-[width] duration-700"
                          style={{ width: `${(share ?? 0) * 100}%` }}
                        />
                      </span>
                      {share === null ? (
                        <NoValue className="justify-self-end font-mono" />
                      ) : (
                        <Num
                          value={share}
                          text={fmtPct(share)}
                          source={source}
                          className="justify-self-end font-mono text-snow"
                        />
                      )}
                    </li>
                  );
                })}
              </ul>
              <p className="text-sm text-mist">
                Share of comparison wallets below the line pushed over it, by budget. Median cost:{" "}
                {cost === null ? (
                  <span className="text-snow">not reached with 10,000 USDT</span>
                ) : (
                  <span className="font-mono text-snow">{fmtInt(cost)} USDT</span>
                )}
                .
              </p>
            </div>
          </Glass>
        </div>
        <p className="text-sm text-mist">
          Simulated offline on a copy of the data. Nothing is sent on-chain, no method is published,
          and simulated records never enter learning.
        </p>
      </div>
    </Scene>
  );
}
