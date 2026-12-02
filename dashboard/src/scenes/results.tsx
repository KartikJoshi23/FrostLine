// Scenes 3 to 7 (plan 7.3.2). Scene 3 quotes published facts from the plan; scenes 4 to 7 show
// sample data until the Test has run after the analysis lock, and say so on screen. Every one
// carries the standard sentence (10.2). Comparison wallets are anonymous points; no address and no
// wallet identifier appears (10.1, rule 4). Charts draw at their panel's measured size.

import { useGSAP } from "@gsap/react";
import { area, curveMonotoneX, line, scaleLinear, scalePoint } from "d3";
import gsap from "gsap";
import { CircleCheck, CircleX, Pause, Play, Snowflake, Vote } from "lucide-react";
import { Slider, ToggleGroup } from "radix-ui";
import { useEffect, useRef, useState } from "react";
import { Glass, Num, Scene, useRolling, useSize } from "../components/ui";
import { VOTE_WINDOW } from "../data/facts";
import { useFraming, useHonestCounts, useLeadTimes, useReplay, useStarMap } from "../data/results";
import {
  BUDGETS,
  type FreezeType,
  type Interval,
  type LeadTimeRow,
  LINE,
  REPLAY_DAYS,
  type ReplayPoint,
  SETS,
  type StarPoint,
  TYPE_GRID,
  TYPES,
  VERSIONS,
  type Version,
  VIEWS,
  type WarningsAMonth,
} from "../data/sample";
import { fmt2, fmtInt, fmtPct } from "../lib/format";
import { useReducedMotion } from "../lib/motion";
import type { SceneProps } from "./types";

const SAMPLE_SOURCE = "Sample data made up for the dashboard (src/data/sample.ts); not a result";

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
              {early.years} and{" "}
              <Num value={late.minutes} source={VOTE_WINDOW.source} className="text-snow" /> in{" "}
              {late.years}. Per freeze it is{" "}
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
  const paths = SERIES.map((s) => {
    const pick = (r: LeadTimeRow): Interval => r[s.key];
    return {
      ...s,
      line:
        line<LeadTimeRow>()
          .x(at)
          .y((r) => y(pick(r).mid))
          .curve(curveMonotoneX)(rows) ?? "",
      band:
        area<LeadTimeRow>()
          .x(at)
          .y0((r) => y(pick(r).lo))
          .y1((r) => y(pick(r).hi))
          .curve(curveMonotoneX)(rows) ?? "",
    };
  });
  const seven = rows.find((r) => r.moment === "7d");
  return (
    <figure className="flex h-full min-h-0 flex-col">
      <div ref={box} className="min-h-44 flex-1">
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
                  {v.toFixed(1)}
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
        {SERIES.map((s) => (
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
        <span>Bands: 95% intervals from resampling freeze batches.</span>
      </figcaption>
    </figure>
  );
}

const SHARD = "M0,-7 L4,0 L0,7 L-4,0 Z";

function Replay({ points, autoplay }: { points: ReplayPoint[]; autoplay: boolean }) {
  const [box, { w, h }] = useSize<HTMLDivElement>();
  const [day, setDay] = useState(autoplay ? REPLAY_DAYS : 7);
  const [playing, setPlaying] = useState(autoplay);
  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => setDay((d) => (d <= 0 ? REPLAY_DAYS : d - 1)), 110);
    return () => window.clearInterval(id);
  }, [playing]);
  const pad = 16;
  const y = scaleLinear()
    .domain([0, 1])
    .range([Math.max(pad + 1, h - pad), pad]);
  const px = (p: ReplayPoint) => pad + p.x * Math.max(0, w - 2 * pad);
  const later = points.filter((p) => p.later);
  const others = points.filter((p) => !p.later);
  const above = (p: ReplayPoint) => (p.path[day] ?? 0) >= LINE;
  const laterAbove = later.filter(above).length;
  const othersAbove = others.filter(above).length;
  return (
    <div className="flex h-full flex-col gap-3">
      <div ref={box} className="min-h-40 flex-1">
        {w > 0 && h > 0 && (
          <svg
            width={w}
            height={h}
            role="img"
            aria-label="Later-frozen wallets and anonymous comparison wallets against the warning line"
          >
            <title>The replay</title>
            <defs>
              <filter id="shard-glow" x="-50%" y="-50%" width="200%" height="200%">
                <feGaussianBlur stdDeviation="3" result="b" />
                <feMerge>
                  <feMergeNode in="b" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>
            {others.map((p) => (
              <circle
                key={p.id}
                cx={px(p)}
                cy={y(p.path[day] ?? 0)}
                r={2.6}
                fill="var(--color-steel)"
                fillOpacity="0.8"
              />
            ))}
            <line
              className="warning-line"
              x1={0}
              x2={w}
              y1={y(LINE)}
              y2={y(LINE)}
              stroke="var(--color-warning)"
              strokeWidth="2"
            />
            <text x={w - 6} y={y(LINE) - 8} textAnchor="end" className="fill-warning text-[12px]">
              warning line
            </text>
            {later.map((p) => (
              <path
                key={p.id}
                d={SHARD}
                transform={`translate(${px(p)} ${y(p.path[day] ?? 0)})`}
                fill="var(--color-freeze)"
                fillOpacity={above(p) ? 1 : 0.55}
                filter={above(p) ? "url(#shard-glow)" : undefined}
              />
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
          max={REPLAY_DAYS}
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
  const c = counts.data[1000];
  return (
    <Scene
      def={def}
      variant={variant}
      sample={leads.sample || replay.sample}
      lead={
        story
          ? "How far ahead of the public vote the warnings come. Later-frozen wallets, as they looked on past dates, beside anonymous comparison wallets."
          : undefined
      }
    >
      <div className={`grid h-full min-h-0 gap-5 ${story ? "grid-rows-[1.1fr_1fr]" : ""}`}>
        <div className="grid min-h-0 gap-5 @4xl:grid-cols-[1.6fr_1fr]">
          <Glass className="flex min-h-0 flex-col p-4" lift={false}>
            <LeadTimeChart rows={leads.data} />
          </Glass>
          <Glass className="flex flex-col justify-center gap-4 p-5" lift={false} delay={0.08}>
            <p className="text-sm text-mist">Per 1,000 warnings, at 1,000 warnings a month</p>
            {[
              { label: "Right", v: c.right, tone: "text-freeze", icon: CircleCheck },
              { label: "Early", v: c.early, tone: "text-freeze", icon: Snowflake },
              { label: "Wrong", v: c.wrong, tone: "text-mist", icon: CircleX },
            ].map(({ label, v, tone, icon: Icon }) => (
              <div key={label} className="flex items-baseline justify-between gap-3">
                <span className="flex items-center gap-2 text-snow">
                  <Icon aria-hidden="true" className={`size-4 ${tone}`} /> {label}
                </span>
                <Num
                  value={v.mid}
                  text={fmtInt(v.mid)}
                  source={SAMPLE_SOURCE}
                  className={`font-mono text-3xl ${tone}`}
                />
              </div>
            ))}
          </Glass>
        </div>
        <Glass className="flex min-h-0 flex-col p-4" lift={false} delay={0.12}>
          <Replay points={replay.data} autoplay={story && !still} />
        </Glass>
      </div>
    </Scene>
  );
}

// --- Scene 5: the honest count -----------------------------------------------------------------

function Ribbon({ v, domain, tone }: { v: Interval; domain: [number, number]; tone: string }) {
  const x = scaleLinear().domain(domain).range([8, 292]);
  const id = `soft-${domain[0]}-${tone.replace(/[^a-z]/g, "")}`;
  return (
    <svg
      viewBox="0 0 300 40"
      className="w-full"
      role="img"
      aria-label={`95% band from ${v.lo} to ${v.hi}`}
    >
      <title>95% band</title>
      <defs>
        <filter id={id} x="-20%" y="-200%" width="140%" height="500%">
          <feGaussianBlur stdDeviation="4" />
        </filter>
      </defs>
      <line x1={8} x2={292} y1={20} y2={20} stroke="var(--color-steel)" strokeOpacity="0.4" />
      <rect
        x={x(v.lo)}
        y={13}
        width={x(v.hi) - x(v.lo)}
        height={14}
        rx={7}
        fill={tone}
        fillOpacity="0.45"
        filter={`url(#${id})`}
      />
      <rect
        x={x(v.lo)}
        y={16}
        width={x(v.hi) - x(v.lo)}
        height={8}
        rx={4}
        fill={tone}
        fillOpacity="0.55"
      />
      <line x1={x(v.mid)} x2={x(v.mid)} y1={9} y2={31} stroke="var(--color-snow)" strokeWidth="2" />
      <text x={8} y={39} className="fill-mist font-mono text-[9px]">
        {domain[0]}
      </text>
      <text x={292} y={39} textAnchor="end" className="fill-mist font-mono text-[9px]">
        {domain[1]}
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
}: {
  title: string;
  note: string;
  v: Interval;
  domain: [number, number];
  tone: string;
  colour: string;
  icon: typeof CircleCheck;
  delay: number;
}) {
  const shown = useRolling(v.mid);
  return (
    <Glass className="flex flex-col gap-3 p-5" delay={delay}>
      <span className={`flex items-center gap-2 ${tone}`}>
        <Icon aria-hidden="true" className="size-5" />
        <span className="font-display text-2xl">{title}</span>
      </span>
      <Num
        value={v.mid}
        text={fmtInt(Math.round(shown))}
        source={SAMPLE_SOURCE}
        className={`self-start font-mono text-6xl ${tone}`}
      />
      <Ribbon v={v} domain={domain} tone={colour} />
      <p className="text-sm text-mist">
        95% band {fmtInt(v.lo)} to {fmtInt(v.hi)}. {note}
      </p>
    </Glass>
  );
}

export function S5HonestCount({ def, variant }: SceneProps) {
  const { data, sample } = useHonestCounts();
  const [view, setView] = useState<WarningsAMonth>(1000);
  const c = data[view];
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
          {VIEWS.map((v) => (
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
            v={c.right}
            domain={[0, 200]}
            delay={0}
            note="Voted on within 30 days of the warning."
          />
          <CountCard
            key={`e${view}`}
            title="Early"
            icon={Snowflake}
            tone="text-freeze"
            colour="var(--color-freeze)"
            v={c.early}
            domain={[0, 200]}
            delay={0.08}
            note="Right, and at least 7 days before the vote."
          />
          <CountCard
            key={`w${view}`}
            title="Wrong"
            icon={CircleX}
            tone="text-mist"
            colour="var(--color-mist)"
            v={c.wrong}
            domain={[800, 1000]}
            delay={0.16}
            note="No vote within 30 days."
          />
        </div>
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

const TYPE_SHAPE: Record<FreezeType, { d: string; fill: string; word: string }> = {
  Lists: {
    d: "M0,-4.5 A4.5,4.5 0 1 1 0,4.5 A4.5,4.5 0 1 1 0,-4.5 Z",
    fill: "var(--color-freeze)",
    word: "On a sanctions list",
  },
  Scams: { d: "M0,-5.5 L5,0 L0,5.5 L-5,0 Z", fill: "var(--color-snow)", word: "Scam reports" },
  Undone: { d: "M0,-5.5 L5,4 L-5,4 Z", fill: "var(--color-mist)", word: "Released by the issuer" },
};

function StarMap({ points, type }: { points: StarPoint[]; type: "All" | FreezeType }) {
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
            const shape = TYPE_SHAPE[p.type];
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

export function S6FairClear({ def, variant }: SceneProps) {
  const { data: points, sample } = useStarMap();
  const [type, setType] = useState<"All" | FreezeType>("All");
  const x = scaleLinear().domain([0.5, 1]).range([0, 100]);
  return (
    <Scene
      def={def}
      variant={variant}
      sample={sample}
      lead={
        variant === "story"
          ? "Against look-alike wallets, by freeze type, and learning on one type while testing on another."
          : undefined
      }
    >
      <div className="grid h-full min-h-0 gap-5 @4xl:grid-cols-[1fr_1.15fr]">
        <div className="flex min-h-0 flex-col gap-5">
          <Glass className="p-5" lift={false}>
            <h3 className="font-display text-xl">Set A and Set B</h3>
            <ul className="mt-3 grid gap-3">
              {SETS.map((s) => (
                <li key={s.key} className="grid grid-cols-[10rem_1fr_3.5rem] items-center gap-3">
                  <span className="text-sm text-snow">{s.name}</span>
                  <span className="relative h-2 rounded-full bg-white/5">
                    <span
                      className="absolute inset-y-0 rounded-full bg-freeze/60"
                      style={{
                        left: `${x(s.auroc.lo)}%`,
                        width: `${x(s.auroc.hi) - x(s.auroc.lo)}%`,
                      }}
                    />
                    <span
                      className="absolute -inset-y-1 w-0.5 bg-snow"
                      style={{ left: `${x(s.auroc.mid)}%` }}
                    />
                  </span>
                  <Num
                    value={s.auroc.mid}
                    text={fmt2(s.auroc.mid)}
                    source={SAMPLE_SOURCE}
                    className="justify-self-end font-mono text-snow"
                  />
                </li>
              ))}
            </ul>
            <p className="mt-3 text-xs text-mist">
              AUROC at 7 days before the vote, from 0.5 to 1. Set A is drawn from the population;
              Set B matches it on activity, size and age, so it is the harder test.
            </p>
          </Glass>
          <Glass className="p-5" lift={false} delay={0.08}>
            <h3 className="font-display text-xl">Learn on one type, test on another</h3>
            <table className="mt-3 w-full border-separate border-spacing-1 text-sm">
              <thead>
                <tr>
                  <th className="text-left text-xs font-normal text-mist">Learn on ↓ test on →</th>
                  {TYPES.map((t) => (
                    <th key={t} className="text-xs font-normal text-mist">
                      {t}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {TYPES.map((row, i) => (
                  <tr key={row}>
                    <th className="text-left font-normal text-snow">{row}</th>
                    {TYPES.map((col, j) => {
                      const v = TYPE_GRID[i]?.[j] ?? 0.5;
                      return (
                        <td
                          key={col}
                          className="rounded-md text-center font-mono text-snow"
                          style={{
                            background: `color-mix(in oklab, var(--color-freeze) ${Math.round((v - 0.5) * 140)}%, transparent)`,
                          }}
                        >
                          <Num value={v} text={fmt2(v)} source={SAMPLE_SOURCE} />
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </Glass>
        </div>
        <Glass className="flex min-h-0 flex-col p-5" lift={false} delay={0.12}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="font-display text-xl">Frozen wallets by type</h3>
            <ToggleGroup.Root
              type="single"
              value={type}
              onValueChange={(v) => {
                if (v) setType(v as "All" | FreezeType);
              }}
              aria-label="Freeze type"
              className="flex gap-1.5"
              data-own-keys=""
            >
              {(["All", ...TYPES] as const).map((t) => (
                <ToggleGroup.Item key={t} value={t} className="chip">
                  {t}
                </ToggleGroup.Item>
              ))}
            </ToggleGroup.Root>
          </div>
          <div className="min-h-0 flex-1">
            <StarMap points={points} type={type} />
          </div>
          <p className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-mist">
            {TYPES.map((t) => (
              <span key={t} className="flex items-center gap-2">
                <svg width="12" height="12" viewBox="-6 -6 12 12" aria-hidden="true">
                  <path d={TYPE_SHAPE[t].d} fill={TYPE_SHAPE[t].fill} />
                </svg>
                {t}: {TYPE_SHAPE[t].word}
              </span>
            ))}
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
      <circle
        cx={480}
        cy={150}
        r={52}
        fill="rgb(255 255 255 / 0.06)"
        stroke="rgb(255 255 255 / 0.3)"
      />
      <text x={480} y={146} textAnchor="middle" className="fill-snow text-[13px]">
        Simulated
      </text>
      <text x={480} y={164} textAnchor="middle" className="fill-snow text-[13px]">
        wallet
      </text>
    </svg>
  );
}

export function S7Tricked({ def, variant }: SceneProps) {
  const { data, sample } = useFraming();
  const [version, setVersion] = useState<Version>("Full");
  const meter = data.meter[version];
  const final = meter.at(-1) ?? 0;
  const cost = data.medianCost[version];
  const framed = data.framed[version];
  const verdict = final >= LINE ? "above the warning line" : "below the warning line";
  return (
    <Scene
      def={def}
      variant={variant}
      sample={sample}
      lead={
        variant === "story"
          ? "A simulated innocent wallet receives planted payments that anyone could send. Does its score move? Aggregates only."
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
          <Glass className="flex min-h-0 flex-col p-4" lift={false}>
            <div className="min-h-48 flex-1">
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
          <Glass className="flex flex-col items-center gap-3 p-4" lift={false} delay={0.08}>
            <p className="text-center text-sm text-mist">Resemblance after 8 planted payments</p>
            <div
              className="relative h-56 w-10 overflow-hidden rounded-full bg-white/5"
              role="img"
              aria-label={`Resemblance ${fmt2(final)}, ${verdict}`}
            >
              <div
                className="absolute inset-x-0 bottom-0 rounded-full bg-gradient-to-t from-flow/40 to-snow/80 transition-[height] duration-1000"
                style={{ height: `${final * 100}%` }}
              />
              <div
                className="warning-line absolute inset-x-0 h-0.5 bg-warning"
                style={{ bottom: `${LINE * 100}%` }}
              />
            </div>
            <Num
              value={final}
              text={fmt2(final)}
              source={SAMPLE_SOURCE}
              className="font-mono text-3xl text-snow"
            />
            <p className="text-center text-xs text-mist">{verdict}</p>
          </Glass>
          <Glass className="flex flex-col gap-3 p-4" lift={false} delay={0.12}>
            <h3 className="font-display text-xl">Cost to push one over the line</h3>
            <ul className="grid gap-2">
              {BUDGETS.map((b, i) => {
                const share = framed[i] ?? 0;
                return (
                  <li
                    key={b}
                    className="grid grid-cols-[6.5rem_1fr_3rem] items-center gap-3 text-sm"
                  >
                    <span className="text-mist">{b}</span>
                    <span className="h-1.5 overflow-hidden rounded-full bg-white/5">
                      <span
                        className="block h-full rounded-full bg-warning/70 transition-[width] duration-700"
                        style={{ width: `${share * 100}%` }}
                      />
                    </span>
                    <Num
                      value={share}
                      text={fmtPct(share)}
                      source={SAMPLE_SOURCE}
                      className="justify-self-end font-mono text-snow"
                    />
                  </li>
                );
              })}
            </ul>
            <p className="text-sm text-mist">
              Share of comparison wallets below the line pushed over it, by budget. Median cost:{" "}
              <span className="font-mono text-snow">
                {cost === null ? "not reached with 10,000 USDT" : `${fmtInt(cost)} USDT`}
              </span>
              .
            </p>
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
