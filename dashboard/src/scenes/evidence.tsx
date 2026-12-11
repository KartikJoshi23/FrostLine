// Scene 9 (plan 7.3.2): the as-of graph around one frozen wallet, with a date slider. The read-only
// API (P9) picks the wallet: the latest revealed trial entry, else the latest freeze it knows.
// Only that frozen wallet is named; neighbours appear by role, never by address. On each day only
// what was public by then is drawn and counted (lib/evidence). Until the API has a graph, this is
// sample data, and the scene says whether the API is still being asked, has no graph yet or does
// not answer. Drawn with sigma (WebGL) when it can be, as SVG otherwise.

import { SigmaContainer, useSigma } from "@react-sigma/core";
import "@react-sigma/core/lib/style.css";
import Graph from "graphology";
import { CircleAlert, Clock, Pause, Play } from "lucide-react";
import { Slider } from "radix-ui";
import { type RefObject, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Glass, Scene, useSize } from "../components/ui";
import { type EvidenceAnswer, useEvidence } from "../data/results";
import type { EvidenceEdge, EvidenceNode } from "../data/sample";
import {
  asOf,
  countText,
  dayText,
  edgeShown,
  frozenBy,
  labelBox,
  labelOf,
  labelsThatFit,
  shownWallet,
} from "../lib/evidence";
import { useReducedMotion, webglAvailable } from "../lib/motion";
import { PALETTE } from "../lib/palette";
import type { SceneProps } from "./types";

function colourOf(n: EvidenceNode, day: number): string {
  if (frozenBy(n, day)) return PALETTE.ice;
  return n.role === "exchange" ? PALETTE.mist : PALETTE.slate;
}

function sizeOf(n: EvidenceNode): number {
  return n.role === "centre" ? 14 : n.role === "exchange" ? 9 : 6;
}

/** The slider's day and the wallets in view on it. */
interface AsOf {
  day: number;
  view: Set<string>;
}

function Refresh({ at, atRef }: { at: AsOf; atRef: RefObject<AsOf> }) {
  const sigma = useSigma();
  useEffect(() => {
    atRef.current = at;
    sigma.refresh();
  }, [sigma, at, atRef]);
  return null;
}

function SigmaGraph({
  nodes,
  edges,
  at,
}: {
  nodes: EvidenceNode[];
  edges: EvidenceEdge[];
  at: AsOf;
}) {
  const atRef = useRef(at);
  // One graph and one set of options for the component's life: the graph is refilled in place
  // when the data change (the sample giving way to the API's graph). A new graph or new options
  // make the container kill its sigma and build another, and <Refresh>, run in the same commit,
  // would refresh the one just killed.
  const [graph] = useState(() => new Graph());
  useLayoutEffect(() => {
    graph.clear();
    for (const n of nodes) {
      graph.addNode(n.id, {
        x: n.x,
        y: n.y,
        size: sizeOf(n),
        label: labelOf(n),
        color: PALETTE.slate,
      });
    }
    for (const e of edges)
      graph.addEdgeWithKey(e.id, e.source, e.target, { size: 1, color: PALETTE.slate });
  }, [graph, nodes, edges]);
  const maps = useMemo(
    () => ({
      byId: new Map(nodes.map((n) => [n.id, n])),
      byEdge: new Map(edges.map((e) => [e.id, e])),
    }),
    [nodes, edges],
  );
  const mapsRef = useRef(maps);
  useLayoutEffect(() => {
    mapsRef.current = maps;
  }, [maps]);
  const options = useMemo(
    () => ({
      settings: {
        allowInvalidContainer: true,
        renderEdgeLabels: false,
        labelRenderedSizeThreshold: 8,
        // Sizes are in pixels. Sigma 4's default ("positions") reads them in graph units, and
        // this graph spans about one unit, so every node covered the panel in one flat block.
        itemSizesReference: "screen" as const,
      },
      nodeReducer: (key: string) => {
        const n = mapsRef.current.byId.get(key);
        if (!n) return {};
        const { day, view } = atRef.current;
        return {
          color: colourOf(n, day),
          labelColor: PALETTE.mist,
          // Above the wallet, clear of the payments drawn out from it to either side.
          labelPosition: "above" as const,
          visibility: view.has(key) ? ("visible" as const) : ("hidden" as const),
        };
      },
      edgeReducer: (key: string) => {
        const { byId, byEdge } = mapsRef.current;
        const e = byEdge.get(key);
        if (!e) return {};
        const { day, view } = atRef.current;
        const a = byId.get(e.source);
        const b = byId.get(e.target);
        const frost = a && b && frozenBy(a, day) && frozenBy(b, day);
        return {
          visibility: edgeShown(e, day, view) ? ("visible" as const) : ("hidden" as const),
          color: frost ? PALETTE.ice : PALETTE.slate,
        };
      },
    }),
    [],
  );
  return (
    <SigmaContainer
      graph={graph}
      options={options}
      className="sigma-frost"
      style={{ height: "100%", width: "100%", background: "transparent" }}
    >
      <Refresh at={at} atRef={atRef} />
    </SigmaContainer>
  );
}

function SvgGraph({
  nodes,
  edges,
  at,
}: {
  nodes: EvidenceNode[];
  edges: EvidenceEdge[];
  at: AsOf;
}) {
  const [box, { w, h }] = useSize<HTMLDivElement>();
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const xy = (n: EvidenceNode) => [w / 2 + n.x * (w / 2 - 90), h / 2 - n.y * (h / 2 - 36)] as const;
  const { day, view } = at;
  // The frozen wallet's label is always drawn; a service's only where it has room, clear of that
  // label and of every wallet that carries one. Labels lie over the payments, with a dark edge so
  // a line behind one does not cut it.
  const labelAbove = (n: EvidenceNode) => {
    const [x, y] = xy(n);
    return { id: n.id, x, y: y - sizeOf(n) - 6, text: labelOf(n) };
  };
  const round = (n: EvidenceNode) => {
    const [x, y] = xy(n);
    const r = sizeOf(n);
    return { l: x - r, t: y - r, r: x + r, b: y + r };
  };
  const centre = nodes.filter((n) => view.has(n.id) && n.role === "centre");
  const services = nodes.filter((n) => view.has(n.id) && n.role === "exchange");
  const always = centre.map(labelAbove);
  const labels = [
    ...always,
    ...labelsThatFit(services.map(labelAbove), 11, [
      ...always.map((l) => labelBox(l, 11)),
      ...[...centre, ...services].map(round),
    ]),
  ];
  return (
    <div ref={box} className="h-full min-h-80">
      {w > 0 && h > 0 && (
        <svg width={w} height={h} role="img" aria-label="The as-of graph around one frozen wallet">
          <title>The as-of graph</title>
          {edges.map((e) => {
            const a = byId.get(e.source);
            const b = byId.get(e.target);
            if (!a || !b || !edgeShown(e, day, view)) return null;
            const [x1, y1] = xy(a);
            const [x2, y2] = xy(b);
            const frost = frozenBy(a, day) && frozenBy(b, day);
            return (
              <line
                key={e.id}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke={frost ? PALETTE.ice : PALETTE.slate}
                strokeOpacity={frost ? 0.9 : 0.45}
              />
            );
          })}
          {nodes.map((n) => {
            if (!view.has(n.id)) return null;
            const [cx, cy] = xy(n);
            return (
              <circle
                key={n.id}
                cx={cx}
                cy={cy}
                r={sizeOf(n) * 0.9}
                fill={colourOf(n, day)}
                style={{ transition: "fill 0.6s" }}
              />
            );
          })}
          {labels.map((l) => (
            <text
              key={`label-${l.id}`}
              x={l.x}
              y={l.y}
              textAnchor="middle"
              className="fill-mist text-[11px]"
              stroke="var(--color-night-900)"
              strokeWidth={3}
              strokeLinejoin="round"
              style={{ paintOrder: "stroke" }}
            >
              {l.text}
            </text>
          ))}
        </svg>
      )}
    </div>
  );
}

/** Why the scene shows the sample: the API is being asked, has no graph yet, or does not answer. */
const STANDING: Record<Exclude<EvidenceAnswer["standing"], "ready">, [boolean, string]> = {
  asking: [false, "Asking the read-only API for a frozen wallet's graph."],
  "not ready": [
    false,
    "The read-only API has no evidence graph on this laptop yet, so this is the sample.",
  ],
  "no answer": [true, "The read-only API on this laptop is not answering, so this is the sample."],
};

function StandingLine({ standing }: { standing: EvidenceAnswer["standing"] }) {
  if (standing === "ready") return null;
  const [problem, text] = STANDING[standing];
  const Icon = problem ? CircleAlert : Clock;
  return (
    <p
      role="status"
      className={`flex items-start gap-2 text-xs ${problem ? "text-snow" : "text-mist"}`}
    >
      <Icon aria-hidden="true" className="mt-px size-3.5 shrink-0 text-mist" />
      {text}
    </p>
  );
}

function Key({ colour, children }: { colour: string; children: string }) {
  return (
    <li className="flex items-center gap-2">
      <span className="size-3 rounded-full" style={{ background: colour }} aria-hidden="true" />
      {children}
    </li>
  );
}

export function S9Evidence({ def, variant }: SceneProps) {
  const { data, sample, standing } = useEvidence();
  const still = useReducedMotion();
  const story = variant === "story";
  const [day, setDay] = useState(story && !still ? Math.floor(data.start) : 0);
  const [playing, setPlaying] = useState(story && !still);
  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => setDay((d) => Math.min(0, d + 2)), 60);
    return () => window.clearInterval(id);
  }, [playing]);
  useEffect(() => {
    if (day >= 0) setPlaying(false);
  }, [day]);
  const { view, total, frozen } = useMemo(
    () => asOf(data.nodes, data.edges, day),
    [data.nodes, data.edges, day],
  );
  const at = useMemo(() => ({ day, view }), [day, view]);
  const wallet = sample ? null : shownWallet(data.wallet, data.nodes);
  // The read-only API marks no exchanges; the key names a role only when the graph has it.
  const exchanges = data.nodes.some((n) => n.role === "exchange");
  const alone = !sample && data.nodes.length <= 1;
  // With reduced motion the graph is a still drawing (7.3.6), as the backdrop is.
  const webgl = !still && webglAvailable();
  return (
    <Scene
      def={def}
      variant={variant}
      sample={sample}
      lead={
        story
          ? "What was public about one frozen wallet's neighbourhood on each date. Frost spreads as the slider passes each freeze."
          : undefined
      }
    >
      {/* The row keeps to the scene's height, so a long note scrolls in its panel instead of
          pushing both panels past the scene. */}
      <div className="grid h-full min-h-0 gap-5 @3xl:grid-cols-[1fr_20rem] @3xl:grid-rows-[minmax(0,1fr)]">
        <Glass className="flex min-h-[22rem] flex-col p-2" lift={false}>
          <div className="min-h-0 flex-1">
            {webgl ? (
              <SigmaGraph nodes={data.nodes} edges={data.edges} at={at} />
            ) : (
              <SvgGraph nodes={data.nodes} edges={data.edges} at={at} />
            )}
          </div>
          <p className="px-3 pb-2 text-xs text-mist">
            Frozen wallets only: neighbours are shown by role, never by address. A neighbour appears
            with its first public payment; a fact counts on a date only if it was public by then.
          </p>
        </Glass>
        <Glass className="flex min-h-0 flex-col gap-4 p-5 short:gap-3" lift={false} delay={0.08}>
          <div className="flex items-center gap-3" data-own-keys="">
            <button
              type="button"
              className="chip"
              onClick={() => setPlaying((on) => !on)}
              aria-label={playing ? "Pause" : "Play"}
            >
              {playing ? (
                <Pause aria-hidden="true" className="size-4" />
              ) : (
                <Play aria-hidden="true" className="size-4" />
              )}
            </button>
            <Slider.Root
              className="slider flex-1"
              min={Math.floor(data.start)}
              max={0}
              step={1}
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
              <Slider.Thumb
                className="slider-thumb"
                aria-label="Days before the vote"
                aria-valuetext={`${dayText(day)}: ${countText(total, frozen)}`}
              />
            </Slider.Root>
          </div>
          <p className="text-sm text-mist">
            <span className="text-snow">{dayText(day)}</span>:{" "}
            <span className="font-mono text-snow">{total}</span>{" "}
            {total === 1 ? "wallet" : "wallets"} in view,{" "}
            <span className="font-mono text-freeze">{frozen}</span> frozen by then.
          </p>
          {sample && <StandingLine standing={standing} />}
          {wallet && (
            <p className="text-xs text-mist">
              Around <span className="break-all font-mono text-snow">{wallet}</span>, which Tether
              froze.
            </p>
          )}
          {alone && (
            <p className="text-xs text-mist">
              Our data hold no payment to or from this wallet in the {Math.round(-data.start)} days
              before its vote, so it stands alone.
            </p>
          )}
          {/* The key takes its colours from the palette the graph is drawn with. */}
          <ul className="grid gap-1.5 text-sm">
            <Key colour={PALETTE.ice}>Frozen by this date</Key>
            {exchanges && <Key colour={PALETTE.mist}>Exchange-labelled service</Key>}
            <Key colour={PALETTE.slate}>Not frozen by this date</Key>
          </ul>
          {!sample && data.note && (
            <section
              aria-label="Note on this wallet"
              className="min-h-0 flex-1 overflow-y-auto border-t border-white/10 pt-3"
            >
              <p className="text-xs text-mist">
                Note from the AI helpers, from public facts only, read and approved by one of us
              </p>
              <p className="mt-1.5 text-sm text-snow">{data.note.text}</p>
              <p className="mt-1.5 text-xs text-mist">
                Facts as of {data.note.asOf.slice(0, 10)} ·{" "}
                {data.note.source === "template"
                  ? "the fixed template, after two drafts failed the number check"
                  : `written by ${data.note.model}, run on the laptop`}
              </p>
            </section>
          )}
        </Glass>
      </div>
    </Scene>
  );
}
