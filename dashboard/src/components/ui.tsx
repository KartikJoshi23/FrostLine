// Shared parts: frosted glass, the frame of a view, numbers that show their exact value and source
// on hover (plan 7.3.3), the standard sentence (10.2) and the sample-data badge.

import { CircleAlert, CircleDashed, Database, Info } from "lucide-react";
import { animate, motion } from "motion/react";
import { Tooltip } from "radix-ui";
import {
  Component,
  createContext,
  type PointerEvent,
  type ReactNode,
  type RefObject,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { STANDARD_SENTENCE } from "../data/facts";
import { SAMPLE_LABEL, SOME_SAMPLE_LABEL } from "../data/sample";
import { useReducedMotion } from "../lib/motion";
import type { SceneDef, Variant } from "../scenes/types";

/** Where the cursor is on a panel, for the light that follows it across the glass and its edge
 * (7.3.3, Hover). */
export function followCursor(e: PointerEvent<HTMLElement>): void {
  const r = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
  e.currentTarget.style.setProperty("--my", `${e.clientY - r.top}px`);
}

/**
 * A frosted-glass panel (7.3.3). It rises into place as its frost comes in (500 ms); on hover a
 * soft light follows the cursor across the glass and along its edge, the edge glows, and a panel
 * that may lift rises 4 px. The frost itself is drawn by the WebGL backdrop under the panel's box
 * (Backdrop.tsx), which reads data-glass-delay to let the frost in with the panel. The panel
 * comes in by opacity and movement only, which the compositor draws without painting: a blur
 * that sharpened as it came in cost the graphics chip up to 80 ms a frame for a second each time a
 * page opened (11 December).
 */
export function Glass({
  children,
  className = "",
  delay = 0,
  lift = true,
}: {
  children: ReactNode;
  className?: string;
  delay?: number;
  lift?: boolean;
}) {
  const still = useReducedMotion();
  return (
    <motion.div
      className={`glass ${lift ? "glass-lift" : ""} ${className}`}
      data-glass-delay={delay}
      onPointerMove={followCursor}
      initial={still ? false : { opacity: 0, y: 12, scale: 0.985 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.5, delay, ease: [0.2, 0.7, 0.2, 1] }}
    >
      {children}
    </motion.div>
  );
}

/** True for a view that shares its page with another: it heads its half of the page with its own
 * title, and the page carries the standard sentence once, at its foot. */
export const InSection = createContext(false);

export function StandardSentence({ small = false }: { small?: boolean }) {
  return (
    <p className={`standard ${small ? "text-xs" : "text-sm"}`}>
      <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <span>{STANDARD_SENTENCE}</span>
    </p>
  );
}

/** With some, the scene mixes results and sample data, and each panel of sample data carries
 * its own badge. */
export function SampleBadge({ small = false, some = false }: { small?: boolean; some?: boolean }) {
  return (
    <span className={`sample-badge ${small ? "text-[0.7rem]" : "text-xs"}`}>
      <CircleDashed aria-hidden="true" className="size-3.5" />
      {some ? SOME_SAMPLE_LABEL : SAMPLE_LABEL}
    </span>
  );
}

/** A number with its exact value and its source on hover or focus. */
export function Num({
  value,
  text,
  source,
  className = "",
}: {
  value: number | string;
  text?: string;
  source: string;
  className?: string;
}) {
  const exact =
    typeof value === "number" ? value.toLocaleString("en-GB", { maximumFractionDigits: 6 }) : value;
  return (
    <Tooltip.Root delayDuration={120}>
      <Tooltip.Trigger asChild>
        <button type="button" className={`num ${className}`}>
          {text ?? exact}
        </button>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content className="tip" sideOffset={8} collisionPadding={12}>
          <span className="block font-mono text-snow">{exact}</span>
          <span className="mt-1 block text-mist">Source: {source}</span>
          <Tooltip.Arrow className="tip-arrow" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

/** In the place of a number a result does not have: a dash on screen, the reason in words on hover
 * and for screen readers. */
export function NoValue({
  className = "",
  why = "Not in this result",
}: {
  className?: string;
  why?: string;
}) {
  return (
    <span className={`text-mist ${className}`} title={why}>
      <span aria-hidden="true">–</span>
      <span className="sr-only">{why}</span>
    </span>
  );
}

/** The pixel size of an element, kept up to date, so charts draw at their real size. */
export function useSize<T extends HTMLElement>(): [RefObject<T | null>, { w: number; h: number }] {
  const ref = useRef<T>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => {
      if (!entry) return;
      const w = Math.round(entry.contentRect.width);
      const h = Math.round(entry.contentRect.height);
      setSize((s) => (s.w === w && s.h === h ? s : { w, h }));
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return [ref, size];
}

/** A number that rolls up like a counter (plan 7.3.2, scene 5); still when motion is reduced. */
export function useRolling(target: number, duration = 1.1): number {
  const still = useReducedMotion();
  const [shown, setShown] = useState(still ? target : 0);
  useEffect(() => {
    if (still) {
      setShown(target);
      return;
    }
    const controls = animate(0, target, {
      duration,
      ease: [0.2, 0.7, 0.2, 1],
      onUpdate: (v) => setShown(v),
    });
    return () => controls.stop();
  }, [target, duration, still]);
  return shown;
}

/** The frame every view sits in: its title, and the sentence and badge its data calls for. */
export function Scene({
  def,
  variant,
  sample = false,
  lead,
  children,
}: {
  def: SceneDef;
  variant: Variant;
  sample?: boolean | "some";
  lead?: string;
  children: ReactNode;
}) {
  const shared = useContext(InSection);
  const heading = `scene-${def.id}-${variant}`;
  if (variant === "story" && shared) {
    // One of two views on a page: its icon, title, source and badge on one line, its lead under
    // them, and the page's foot carries the standard sentence.
    const Icon = def.icon;
    return (
      <section aria-labelledby={heading} className="@container view-section">
        <header className="section-head">
          <span className="section-icon" aria-hidden="true">
            <Icon />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
              <h2 id={heading} className="section-title">
                {def.title}
              </h2>
              <span className="source-chip">
                <Database aria-hidden="true" />
                {def.source}
              </span>
              {sample && <SampleBadge small some={sample === "some"} />}
            </div>
            {lead && <p className="section-lead">{lead}</p>}
          </div>
        </header>
        <div className="section-body">{children}</div>
      </section>
    );
  }
  if (variant === "console") {
    return (
      <section aria-labelledby={heading} className="@container flex h-full flex-col gap-3">
        <header className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id={heading} className="font-display text-xl tracking-tight">
            {def.title}
          </h2>
          {sample && <SampleBadge small some={sample === "some"} />}
        </header>
        <div className="min-h-0 flex-1">{children}</div>
        {def.results && <StandardSentence small />}
      </section>
    );
  }
  // A page of one view: where its data come from, its title and one line on what it shows (PK8:
  // the place in a story, "Scene 4 of 10", went with story mode on 10 December).
  return (
    <section aria-labelledby={heading} className="@container flex h-full flex-col">
      <header className="page-head">
        <p className="source-chip">
          <Database aria-hidden="true" />
          {def.source}
        </p>
        <h1 id={heading} className="page-title mt-3">
          {def.title}
        </h1>
        {lead && <p className="page-lead">{lead}</p>}
      </header>
      <div className="mt-5 min-h-0 flex-1 short:mt-4">{children}</div>
      {(def.results || sample) && (
        <footer className="page-foot mt-4 short:mt-3">
          {def.results ? <StandardSentence /> : <span />}
          {sample && <SampleBadge some={sample === "some"} />}
        </footer>
      )}
    </section>
  );
}

/** Holds one view's failure inside its own frame: a view that cannot draw (an answer in a shape it
 * does not expect, say) says so, and the other views and the header with its nav bar keep
 * working, where an error would otherwise blank the whole page mid-presentation. */
export class SceneBoundary extends Component<
  { def: SceneDef; variant: Variant; children: ReactNode },
  { error: Error | null }
> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error) {
    console.error(`"${this.props.def.title}" could not be drawn:`, error);
  }

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    return (
      <Scene def={this.props.def} variant={this.props.variant}>
        <p role="alert" className="flex max-w-3xl items-start gap-2 text-sm text-mist">
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-warning" />
          <span>
            This view could not be drawn ({error.message}). The other views are not affected.
          </span>
        </p>
      </Scene>
    );
  }
}

/** A labelled figure: icon and word as well as colour (plan 7.3.3). */
export function Stat({
  label,
  value,
  text,
  source,
  tone,
  icon,
  big = false,
}: {
  label: string;
  value: number | string;
  text?: string;
  source: string;
  tone: string;
  icon: ReactNode;
  big?: boolean;
}) {
  return (
    <div className="flex flex-col gap-1">
      <span className="flex items-center gap-2 text-sm text-mist">
        <span className={tone}>{icon}</span>
        {label}
      </span>
      <Num
        value={value}
        text={text}
        source={source}
        className={`font-mono tracking-tight ${tone} ${big ? "text-6xl" : "text-3xl"}`}
      />
    </div>
  );
}
