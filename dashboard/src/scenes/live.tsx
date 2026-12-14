// Scenes 1 and 2 (plan 7.3.2): what the live service sends, as it happens. Transfers appear only
// as counts and amount bands; a vote shows its target in short form; a full address appears only
// for a wallet whose freeze has executed (10.1, rule 12). Each scene says when the feed is not
// running normally (lib/feed), so no figure is shown as current when it is not.

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ArrowRightLeft, Ban, Box, CircleAlert, Clock, Snowflake, Sun, Vote } from "lucide-react";
import { ToggleGroup } from "radix-ui";
import { useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Glass, Num, Scene, Stat } from "../components/ui";
import { rng } from "../data/sample";
import { type FeedNote, feedNote, secondsCovered } from "../lib/feed";
import { fmtInt, shortHash, utcTime } from "../lib/format";
import { BANDS, type Bands, type FreezeEvent } from "../lib/messages";
import { useReducedMotion, webglAvailable } from "../lib/motion";
import { bandsPerMinute, KEEP_EVENTS, perMinute, useLive, type VoteEvent } from "../store/live";
import { BAND_SIZE } from "../webgl/river";
import type { SceneProps } from "./types";

const BAND_LABEL: Record<(typeof BANDS)[number], string> = {
  "under 10": "Under 10 USDT",
  "10 to 1,000": "10 to 1,000 USDT",
  "1,000 to 100,000": "1,000 to 100,000 USDT",
  "100,000 and over": "100,000 USDT and over",
};

const LIVE_SOURCE =
  "Live service: USDT Transfer events from TronGrid, last 60 seconds of block time";

/** A line on the state of the feed: waiting (a clock), or a problem with the figures (a sign). */
function FeedLine({ note }: { note: FeedNote }) {
  const Icon = note.problem ? CircleAlert : Clock;
  return (
    <p
      role="status"
      className={`flex items-start gap-2 text-sm ${note.problem ? "text-snow" : "text-mist"}`}
    >
      <Icon aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-mist" />
      {note.text}
    </p>
  );
}

// --- Scene 1 -----------------------------------------------------------------------------------

let openedOnce = false;

/** The opening: a dark screen, one block pulse, then the name forms out of frost (7.3.3). It is
 * drawn at the top of the page, beside the header: a page's parts rise into place moved by a
 * transform, and inside a moving part a fixed layer fills that part's box only, so the opening
 * was a dark box in the left view for its first half-second (14 December). */
function Opening() {
  const still = useReducedMotion();
  const root = useRef<HTMLButtonElement>(null);
  const [done, setDone] = useState(openedOnce || still);
  useGSAP(
    () => {
      if (done || !root.current) return;
      openedOnce = true;
      gsap
        .timeline({ onComplete: () => setDone(true) })
        .fromTo(
          ".open-ring",
          { scale: 0.2, autoAlpha: 0.9 },
          { scale: 3.2, autoAlpha: 0, duration: 1.6, ease: "power2.out" },
        )
        .fromTo(
          ".open-name",
          { autoAlpha: 0, filter: "blur(24px)", letterSpacing: "0.6em" },
          {
            autoAlpha: 1,
            filter: "blur(0px)",
            letterSpacing: "0.02em",
            duration: 1.8,
            ease: "power3.out",
          },
          0.6,
        )
        .to(root.current, { autoAlpha: 0, duration: 1.2, ease: "power1.inOut" }, "+=0.6");
    },
    { scope: root, dependencies: [done] },
  );
  if (done) return null;
  return createPortal(
    <button
      ref={root}
      type="button"
      className="opening"
      aria-label="Skip the opening"
      onClick={() => setDone(true)}
    >
      <span className="open-ring" />
      <span className="open-name font-display">FrostLine</span>
    </button>,
    document.body,
  );
}

function BandBars({ bands, compact }: { bands: Bands; compact: boolean }) {
  const total = BANDS.reduce((sum, b) => sum + (bands[b] ?? 0), 0);
  return (
    <ul className="grid gap-2">
      {BANDS.map((band) => {
        const n = bands[band] ?? 0;
        const share = total ? n / total : 0;
        return (
          <li key={band} className="grid grid-cols-[1.25rem_11rem_1fr_4.5rem] items-center gap-3">
            <span
              aria-hidden="true"
              className="justify-self-center rounded-full bg-flow"
              style={{ width: BAND_SIZE[band] * 2.2, height: BAND_SIZE[band] * 2.2 }}
            />
            <span className={`text-mist ${compact ? "text-xs" : "text-sm"}`}>
              {BAND_LABEL[band]}
            </span>
            <span className="h-1.5 overflow-hidden rounded-full bg-white/5">
              <span
                className="block h-full rounded-full bg-flow/70 transition-[width] duration-700"
                style={{ width: `${Math.max(share * 100, n ? 1 : 0)}%` }}
              />
            </span>
            <Num
              value={n}
              text={fmtInt(n)}
              source={`${LIVE_SOURCE}, amount band "${BAND_LABEL[band]}"`}
              className="justify-self-end font-mono text-sm text-snow"
            />
          </li>
        );
      })}
    </ul>
  );
}

/** The river drawn as a still image, with the same numbers, for reduced motion and no WebGL. */
function StillRiver({ bands }: { bands: Bands }) {
  const dots = useMemo(() => {
    const r = rng(1);
    const out: { key: string; x: number; y: number; size: number }[] = [];
    for (const band of BANDS) {
      const n = Math.min(bands[band] ?? 0, 400);
      for (let k = 0; k < n; k++) {
        const x = r() * 1000;
        const y = 120 + 48 * Math.sin((x / 1000) * 5.2 + 0.4) + (r() + r() + r() - 1.5) * 28;
        out.push({ key: `${band}-${k}`, x, y, size: BAND_SIZE[band] });
      }
    }
    return out;
  }, [bands]);
  return (
    <svg
      viewBox="0 0 1000 240"
      className="h-full w-full"
      role="img"
      aria-label="USDT transfers in the last minute, as points sized by amount band, at most 400 points a band"
    >
      <title>USDT transfers in the last minute</title>
      <path
        d="M0 140 C 220 40, 420 220, 640 120 S 900 90, 1000 130"
        fill="none"
        stroke="var(--color-flow)"
        strokeOpacity="0.12"
        strokeWidth="70"
        strokeLinecap="round"
      />
      {dots.map((d) => (
        <circle
          key={d.key}
          cx={d.x}
          cy={d.y}
          r={d.size * 0.9}
          fill="var(--color-flow)"
          fillOpacity="0.75"
        />
      ))}
    </svg>
  );
}

export function S1Now({ def, variant }: SceneProps) {
  const perSecond = useLive((s) => s.perSecond);
  const lastBlock = useLive((s) => s.lastBlock);
  const connected = useLive((s) => s.connected);
  const gap = useLive((s) => s.gap);
  const health = useLive((s) => s.health);
  const still = useReducedMotion();
  const perMin = useMemo(() => perMinute(perSecond), [perSecond]);
  const bands = useMemo(() => bandsPerMinute(perSecond), [perSecond]);
  const covered = useMemo(() => secondsCovered(perSecond), [perSecond]);
  const story = variant === "story";
  const drawnStill = still || !webglAvailable();
  const note =
    feedNote({ connected, gap, health }) ??
    (perSecond.length === 0
      ? { problem: false, text: "Connected. No USDT transfers have arrived yet." }
      : null);

  return (
    <Scene
      def={def}
      variant={variant}
      lead={
        story
          ? "Each point of light is one USDT transfer on TRON, sized by its amount band. Each ring is a new block. No addresses are shown."
          : undefined
      }
    >
      {story && <Opening />}
      <div className={`flex h-full flex-col ${story ? "justify-between" : "gap-4"}`}>
        <div className="flex flex-wrap gap-x-14 gap-y-4">
          <Stat
            label="USDT transfers in the last minute"
            value={perMin}
            text={fmtInt(perMin)}
            source={LIVE_SOURCE}
            tone="text-flow"
            icon={<ArrowRightLeft aria-hidden="true" className="size-4" />}
            big={story}
          />
          <Stat
            label="Latest block"
            value={lastBlock}
            text={lastBlock ? fmtInt(lastBlock) : "–"}
            source="Live service: block numbers inside the USDT transfer events"
            tone="text-block"
            icon={<Box aria-hidden="true" className="size-4" />}
            big={story}
          />
        </div>
        {story && drawnStill && (
          <div className="my-4 min-h-0 flex-1">
            <StillRiver bands={bands} />
          </div>
        )}
        <div className={story ? "max-w-2xl" : ""}>
          <p className="mb-2 text-sm text-mist">Transfers in the last minute, by amount band</p>
          <BandBars bands={bands} compact={!story} />
          {(note || covered !== null) && (
            <div className="mt-3 grid gap-1">
              {covered !== null && (
                <FeedLine
                  note={{
                    problem: false,
                    text: `So far the feed covers ${covered} of the last 60 seconds.`,
                  }}
                />
              )}
              {note && <FeedLine note={note} />}
            </div>
          )}
        </div>
      </div>
    </Scene>
  );
}

// --- Scene 2 -----------------------------------------------------------------------------------

const ACTION_WORD: Record<string, string> = {
  freeze: "freeze",
  release: "release",
  destroy: "destroy the frozen funds of",
};

function voteText(v: VoteEvent): string {
  const action = ACTION_WORD[v.action] ?? "change the list for";
  if (v.stage === "proposed") return `A public vote to ${action} ${v.target} started`;
  if (v.stage === "signed") return `Vote to ${action} ${v.target}: signed`;
  return `Vote to ${action} ${v.target}: executed`;
}

function VoteRow({ v }: { v: VoteEvent }) {
  return (
    <li className="flex items-start gap-3 rounded-xl border border-vote/25 bg-vote/[0.06] px-3 py-2">
      <Vote aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-vote" />
      <div className="min-w-0 flex-1">
        <p className="text-sm text-snow">{voteText(v)}</p>
        <p className="font-mono text-xs text-mist">
          {utcTime(v.at)} · block {fmtInt(v.block)} · stage {v.stage}
        </p>
      </div>
    </li>
  );
}

function listsLine(f: Extract<FreezeEvent, { kind: "freeze" }>): string {
  const l = f.lists;
  if (l.status === "on our list") {
    const ahead =
      l.daysBeforeVote === null ? "" : `, ${fmtInt(l.daysBeforeVote)} days before the vote`;
    return `On our sealed list since ${l.since}${ahead}`;
  }
  if (l.status === "not on our lists") return "Not on our lists";
  return "No sealed lists yet: daily lists begin after the analysis lock";
}

function FreezeCard({ f }: { f: FreezeEvent }) {
  const tone =
    f.kind === "freeze"
      ? {
          icon: Snowflake,
          word: "Tether froze this wallet",
          cls: "text-freeze",
          frame: "border-freeze/30 frost",
        }
      : f.kind === "release"
        ? { icon: Sun, word: "Released by the issuer", cls: "text-mist", frame: "border-white/10" }
        : {
            icon: Ban,
            word: "Frozen funds destroyed by the issuer",
            cls: "text-mist",
            frame: "border-white/10",
          };
  const Icon = tone.icon;
  return (
    <li
      className={`relative overflow-hidden rounded-xl border bg-white/[0.04] px-3 py-2 ${tone.frame}`}
    >
      <div className="relative z-10 flex items-start gap-3">
        <Icon aria-hidden="true" className={`mt-0.5 size-4 shrink-0 ${tone.cls}`} />
        <div className="min-w-0 flex-1">
          <p className="text-sm text-snow">
            {tone.word}
            {f.kind === "destroy" && f.usdt !== undefined && (
              <span className="text-mist"> · {fmtInt(f.usdt)} USDT</span>
            )}
          </p>
          <p className="break-all font-mono text-xs text-snow/90">{f.wallet}</p>
          <p className="font-mono text-xs text-mist">
            {utcTime(f.at)} · block {fmtInt(f.block)} · tx {shortHash(f.tx)}
          </p>
          {f.kind === "freeze" && <p className="mt-1 text-xs text-freeze">{listsLine(f)}</p>}
        </div>
      </div>
    </li>
  );
}

const KINDS = ["vote", "freeze", "release", "destroy"] as const;
const KIND_LABEL: Record<(typeof KINDS)[number], string> = {
  vote: "Votes",
  freeze: "Freezes",
  release: "Releases",
  destroy: "Destructions",
};

/** Under a list: why it is empty (nothing received, or all hidden by the choice of kinds), and
 * that only the latest events are kept. An empty list says why in the middle of its panel, under
 * the list's icon (PK8). */
function ListFoot({
  received,
  shown,
  none,
  icon: Icon,
}: {
  received: number;
  shown: number;
  none: string;
  icon: typeof Vote;
}) {
  if (shown === 0) {
    return (
      <div className="empty-state">
        <Icon aria-hidden="true" />
        <p>{received === 0 ? none : `${fmtInt(received)} hidden by the choice of events above.`}</p>
      </div>
    );
  }
  return (
    received >= KEEP_EVENTS && (
      <p className="mt-2 text-xs text-mist">The latest {KEEP_EVENTS} are kept.</p>
    )
  );
}

export function S2FreezeWatch({ def, variant }: SceneProps) {
  const votes = useLive((s) => s.votes);
  const freezes = useLive((s) => s.freezes);
  const connected = useLive((s) => s.connected);
  const gap = useLive((s) => s.gap);
  const health = useLive((s) => s.health);
  const [kinds, setKinds] = useState<string[]>([...KINDS]);
  const story = variant === "story";
  const shownVotes = kinds.includes("vote") ? votes : [];
  const shownFreezes = freezes.filter((f) => kinds.includes(f.kind));
  const note = feedNote({ connected, gap, health }, true);
  // Before the feed has ever opened, the line above says it is awaited.
  const none = connected || gap ? "None received since the dashboard opened." : "Nothing yet.";

  return (
    <Scene
      def={def}
      variant={variant}
      lead={
        story
          ? "Votes on Tether's TRON multisig, and the freezes, releases and destructions that follow, as they happen. A wallet under a vote shows a short form until its freeze executes."
          : undefined
      }
    >
      <div className="flex h-full flex-col gap-3">
        {note && <FeedLine note={note} />}
        {!story && (
          <ToggleGroup.Root
            type="multiple"
            value={kinds}
            onValueChange={setKinds}
            aria-label="Show these events"
            className="flex flex-wrap gap-1.5"
            data-own-keys=""
          >
            {KINDS.map((k) => (
              <ToggleGroup.Item key={k} value={k} className="chip">
                {KIND_LABEL[k]}
              </ToggleGroup.Item>
            ))}
          </ToggleGroup.Root>
        )}
        <div className={`grid min-h-0 flex-1 gap-5 ${story ? "grid-cols-2" : "@2xl:grid-cols-2"}`}>
          <Glass className="flex min-h-0 flex-col p-4" lift={false}>
            <h3 className="mb-3 flex items-center gap-2 text-sm text-mist">
              <Vote aria-hidden="true" className="size-4 text-vote" /> Public votes
            </h3>
            <ol className="flex min-h-0 flex-col gap-2 overflow-y-auto">
              {shownVotes.map((v) => (
                <VoteRow key={`${v.proposal}-${v.stage}-${v.at}`} v={v} />
              ))}
            </ol>
            <ListFoot received={votes.length} shown={shownVotes.length} none={none} icon={Vote} />
          </Glass>
          <Glass className="flex min-h-0 flex-col p-4" lift={false} delay={0.08}>
            <h3 className="mb-3 flex items-center gap-2 text-sm text-mist">
              <Snowflake aria-hidden="true" className="size-4 text-freeze" /> Freezes, releases and
              destructions
            </h3>
            <ol className="flex min-h-0 flex-col gap-2 overflow-y-auto">
              {shownFreezes.map((f) => (
                <FreezeCard key={`${f.kind}-${f.tx}-${f.wallet}`} f={f} />
              ))}
            </ol>
            <ListFoot
              received={freezes.length}
              shown={shownFreezes.length}
              none={none}
              icon={Snowflake}
            />
          </Glass>
        </div>
      </div>
    </Scene>
  );
}
