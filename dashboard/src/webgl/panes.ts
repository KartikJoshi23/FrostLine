// Where the frosted glass lies (plan 7.3.3, Glass). The WebGL backdrop draws the frost itself,
// under each panel's box, so the browser never blurs a moving canvas: that blur is drawn again in
// every frame, and on a laptop's own graphics chip it cost most of the frames (PK2: "high" ran at
// 20 to 29 frames a second at 1920x1080). The panels are read from the page in every frame, so a
// panel that lifts on hover, or rises in with its page, takes its frost with it. The rules that
// need no browser are pure functions, tested in panes.test.ts.

/** A pane of glass in CSS pixels from the top left of the viewport: its box, its corner radius,
 * and how far it has come in (0 to 1). */
export interface Pane {
  x: number;
  y: number;
  w: number;
  h: number;
  r: number;
  a: number;
}

/** At most this many panes go to the shaders (a fixed-size uniform array). */
export const MAX_PANES = 16;
/** What counts as glass: the panels, and the header's bar. */
export const GLASS = ".glass, [data-frost]";
/** The box a page scrolls in (Pages.tsx): a panel scrolled out of it under the header is cut off
 * there, and so is its frost. */
const CLIP = ".page-scroll";
/** Seconds the frost takes to come in, as long as a panel takes to crystallise (ui.tsx). */
export const FADE_S = 0.5;

/** How far a pane has come in at a time, from the time it starts: 0 before, 1 after FADE_S, and a
 * smooth step between. */
export function appear(now: number, start: number): number {
  const k = Math.min(1, Math.max(0, (now - start) / FADE_S));
  return k * k * (3 - 2 * k);
}

/** The part of a pane inside a box that clips it, or null if none of it is. */
export function clipPane(
  p: Pane,
  box: { x: number; y: number; w: number; h: number },
): Pane | null {
  const x = Math.max(p.x, box.x);
  const y = Math.max(p.y, box.y);
  const w = Math.min(p.x + p.w, box.x + box.w) - x;
  const h = Math.min(p.y + p.h, box.y + box.h) - y;
  if (w <= 0 || h <= 0) return null;
  return { ...p, x, y, w, h, r: Math.min(p.r, w / 2, h / 2) };
}

/** The panes the viewport shows, the largest first, at most max of them; a pane too small to see
 * or wholly off screen is left out. */
export function pickPanes(panes: Pane[], width: number, height: number, max = MAX_PANES): Pane[] {
  return panes
    .filter((p) => p.w >= 2 && p.h >= 2 && p.x + p.w > 0 && p.y + p.h > 0)
    .filter((p) => p.x < width && p.y < height && p.a > 0)
    .sort((a, b) => b.w * b.h - a.w * a.h)
    .slice(0, max);
}

interface Seen {
  start: number; // when its frost starts to come in, in seconds
  radius: number;
  outer: boolean; // not inside another pane: a pane inside one adds no second frost
  clip: Element | null;
}

const seen = new WeakMap<Element, Seen>();

/** Every pane on the page now. A panel's start is when it was first seen, plus the delay its
 * crystallising waits for (data-glass-delay, in seconds). */
export function readPanes(now: number, width: number, height: number): Pane[] {
  const out: Pane[] = [];
  for (const el of document.querySelectorAll<HTMLElement>(GLASS)) {
    let s = seen.get(el);
    if (!s) {
      s = {
        start: now + (Number(el.dataset.glassDelay) || 0),
        radius: Number.parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0,
        outer: !el.parentElement?.closest(GLASS),
        clip: el.closest(CLIP),
      };
      seen.set(el, s);
    }
    if (!s.outer) continue;
    const b = el.getBoundingClientRect();
    const pane: Pane = {
      x: b.left,
      y: b.top,
      w: b.width,
      h: b.height,
      r: Math.min(s.radius, b.width / 2, b.height / 2),
      a: appear(now, s.start),
    };
    const c = s.clip?.getBoundingClientRect();
    const shown = c ? clipPane(pane, { x: c.left, y: c.top, w: c.width, h: c.height }) : pane;
    if (shown) out.push(shown);
  }
  return pickPanes(out, width, height);
}
