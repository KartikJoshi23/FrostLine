// Scene 9 (plan 7.3.2): the as-of graph around one frozen wallet, with a date slider. The read-only
// API (P9) picks the wallet: the latest revealed trial entry, else the latest freeze it knows.
// Only that frozen wallet is named; neighbours appear by role, never by address. Until the API has
// a graph, this is sample data. Drawn with sigma (WebGL) when it can be, as SVG otherwise.

import { SigmaContainer, useSigma } from "@react-sigma/core";
import "@react-sigma/core/lib/style.css";
import Graph from "graphology";
import { Pause, Play } from "lucide-react";
import { Slider } from "radix-ui";
import { type RefObject, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Glass, Scene, useSize } from "../components/ui";
import { useEvidence } from "../data/results";
import type { EvidenceEdge, EvidenceNode } from "../data/sample";
import { useReducedMotion, webglAvailable } from "../lib/motion";
import { PALETTE } from "../lib/palette";
import { useView } from "../store/view";
import type { SceneProps } from "./types";

function frozenBy(n: EvidenceNode, day: number): boolean {
  return n.frozenDay !== null && n.frozenDay <= day;
}

function colourOf(n: EvidenceNode, day: number): string {
  if (frozenBy(n, day)) return PALETTE.ice;
  return n.role === "exchange" ? PALETTE.mist : PALETTE.slate;
}

function sizeOf(n: EvidenceNode): number {
  return n.role === "centre" ? 14 : n.role === "exchange" ? 9 : 6;
}

function Refresh({ day, dayRef }: { day: number; dayRef: RefObject<number> }) {
  const sigma = useSigma();
  useEffect(() => {
    dayRef.current = day;
    sigma.refresh();
  }, [sigma, day, dayRef]);
  return null;
}

function SigmaGraph({
  nodes,
  edges,
  day,
}: {
  nodes: EvidenceNode[];
  edges: EvidenceEdge[];
  day: number;
}) {
  const dayRef = useRef(day);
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
        label: n.label,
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
        return n ? { color: colourOf(n, dayRef.current), labelColor: PALETTE.mist } : {};
      },
      edgeReducer: (key: string) => {
        const { byId, byEdge } = mapsRef.current;
        const e = byEdge.get(key);
        if (!e) return {};
        const a = byId.get(e.source);
        const b = byId.get(e.target);
        const frost = a && b && frozenBy(a, dayRef.current) && frozenBy(b, dayRef.current);
        return {
          visibility: e.firstDay <= dayRef.current ? ("visible" as const) : ("hidden" as const),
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
      <Refresh day={day} dayRef={dayRef} />
    </SigmaContainer>
  );
}

function SvgGraph({
  nodes,
  edges,
  day,
}: {
  nodes: EvidenceNode[];
  edges: EvidenceEdge[];
  day: number;
}) {
  const [box, { w, h }] = useSize<HTMLDivElement>();
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const at = (n: EvidenceNode) => [w / 2 + n.x * (w / 2 - 90), h / 2 - n.y * (h / 2 - 36)] as const;
  return (
    <div ref={box} className="h-full min-h-80">
      {w > 0 && h > 0 && (
        <svg width={w} height={h} role="img" aria-label="The as-of graph around one frozen wallet">
          <title>The as-of graph</title>
          {edges.map((e) => {
            const a = byId.get(e.source);
            const b = byId.get(e.target);
            if (!a || !b || e.firstDay > day) return null;
            const [x1, y1] = at(a);
            const [x2, y2] = at(b);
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
            const [cx, cy] = at(n);
            return (
              <g key={n.id}>
                <circle
                  cx={cx}
                  cy={cy}
                  r={sizeOf(n) * 0.9}
                  fill={colourOf(n, day)}
                  style={{ transition: "fill 0.6s" }}
                />
                {(n.role === "centre" || n.role === "exchange") && (
                  <text
                    x={cx}
                    y={cy - sizeOf(n) - 6}
                    textAnchor="middle"
                    className="fill-mist text-[11px]"
                  >
                    {n.label}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}

export function S9Evidence({ def, variant }: SceneProps) {
  const { data, sample } = useEvidence();
  const still = useReducedMotion();
  const quality = useView((s) => s.quality);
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
  // Every wallet drawn is in view on every date, so the count runs over all of them, not only
  // over those frozen at some point.
  const frozen = data.nodes.filter((n) => frozenBy(n, day)).length;
  const total = data.nodes.length;
  // The read-only API marks no exchanges; the legend names a role only when the graph has it.
  const exchanges = data.nodes.some((n) => n.role === "exchange");
  const webgl = quality !== "off" && webglAvailable();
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
      <div className="grid h-full min-h-0 gap-5 @3xl:grid-cols-[1fr_18rem] @3xl:grid-rows-[minmax(0,1fr)]">
        <Glass className="min-h-[22rem] p-2" lift={false}>
          {webgl ? (
            <SigmaGraph nodes={data.nodes} edges={data.edges} day={day} />
          ) : (
            <SvgGraph nodes={data.nodes} edges={data.edges} day={day} />
          )}
        </Glass>
        <Glass className="flex min-h-0 flex-col gap-4 p-5" lift={false} delay={0.08}>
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
              <Slider.Thumb className="slider-thumb" aria-label="Days before the vote" />
            </Slider.Root>
          </div>
          <p className="text-sm text-mist">
            <span className="font-mono text-snow">{-day}</span> days before the vote:{" "}
            <span className="text-freeze">{frozen}</span> of {total} wallets in view frozen by then.
          </p>
          {!sample && data.wallet && (
            <p className="text-xs text-mist">
              Around <span className="break-all font-mono text-snow">{data.wallet}</span>, which
              Tether froze.
            </p>
          )}
          {/* The key takes its colours from the palette the graph is drawn with. */}
          <ul className="grid gap-2 text-sm">
            <li className="flex items-center gap-2">
              <span
                className="size-3 rounded-full"
                style={{ background: PALETTE.ice }}
                aria-hidden="true"
              />
              Frozen by this date
            </li>
            {exchanges && (
              <li className="flex items-center gap-2">
                <span
                  className="size-3 rounded-full"
                  style={{ background: PALETTE.mist }}
                  aria-hidden="true"
                />
                Exchange-labelled service
              </li>
            )}
            <li className="flex items-center gap-2">
              <span
                className="size-3 rounded-full"
                style={{ background: PALETTE.slate }}
                aria-hidden="true"
              />
              Not frozen by this date
            </li>
          </ul>
          <p className="text-xs text-mist">
            Frozen wallets only: neighbours are shown by role, never by address. A fact counts on a
            date only if it was public by then.
          </p>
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
