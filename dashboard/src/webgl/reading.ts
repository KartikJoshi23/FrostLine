// What the backdrop keeps clear (PK2): the river's points and the block ring fade wherever text
// sits, so the motion stays behind and beside the text and never crosses it. The boxes are read
// from the page a few times a second; mergeBoxes() is pure, so its rules are tested without a
// browser.

/** A box in CSS pixels from the top left of the viewport. */
export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

/** At most this many boxes go to the shaders (a fixed-size uniform array). */
export const MAX_BOXES = 24;
/** Clear space added around each box, in CSS pixels; the fade runs on beyond it (FEATHER). */
export const PAD = 16;
/** Over this many CSS pixels outside a box the points come back to full strength. Inside a box
 * nothing of a point or the ring is left: they add their light in linear space, so even 6% of a
 * point still showed at about a quarter of its brightness, and overlapping points added up (PK2:
 * 3.4 to 1 behind scene 1's block number at 1366x768). */
export const FEATHER = 36;

/** Small parts read as a whole: controls, badges and rows of a list (a row's bar or dot is part
 * of what it says). Everything else counts line by line. */
const WHOLE = ".chip, .nav-tab, .source-chip, .feed-pill, .badge-recorded, .sample-badge, li";

const area = (b: Box) => b.w * b.h;

function overlaps(a: Box, b: Box): boolean {
  return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}

function union(a: Box, b: Box): Box {
  const x = Math.min(a.x, b.x);
  const y = Math.min(a.y, b.y);
  return {
    x,
    y,
    w: Math.max(a.x + a.w, b.x + b.w) - x,
    h: Math.max(a.y + a.h, b.y + b.h) - y,
  };
}

/** Each box grown by pad on every side; boxes that then overlap become one; and while there are
 * more than max, the two whose union adds the least area are joined. */
export function mergeBoxes(boxes: Box[], pad = PAD, max = MAX_BOXES): Box[] {
  const out: Box[] = [];
  for (const b of boxes) {
    if (!(b.w > 0 && b.h > 0)) continue;
    let box: Box = { x: b.x - pad, y: b.y - pad, w: b.w + 2 * pad, h: b.h + 2 * pad };
    for (let i = 0; i < out.length; ) {
      const other = out[i] as Box;
      if (overlaps(other, box)) {
        box = union(other, box);
        out.splice(i, 1);
        i = 0;
      } else {
        i++;
      }
    }
    out.push(box);
  }
  while (out.length > Math.max(1, max)) {
    let best = { i: 0, j: 1, cost: Number.POSITIVE_INFINITY };
    for (let i = 0; i < out.length; i++) {
      for (let j = i + 1; j < out.length; j++) {
        const a = out[i] as Box;
        const b = out[j] as Box;
        const cost = area(union(a, b)) - area(a) - area(b);
        if (cost < best.cost) best = { i, j, cost };
      }
    }
    const joined = union(out[best.i] as Box, out[best.j] as Box);
    out.splice(best.j, 1);
    out.splice(best.i, 1, joined);
    // The joined box may now overlap others: merge again without growing.
    const again = mergeBoxes(out, 0, Number.POSITIVE_INFINITY);
    out.splice(0, out.length, ...again);
  }
  return out;
}

/** Every line of visible text on the page, and the small parts read as a whole, as boxes. Parts
 * hidden from assistive technology (the backdrop, the grain) do not count. */
export function readingBoxes(root: Element = document.body): Box[] {
  const out: Box[] = [];
  const add = (r: DOMRect) => {
    if (r.width > 0 && r.height > 0) out.push({ x: r.left, y: r.top, w: r.width, h: r.height });
  };
  for (const el of root.querySelectorAll(WHOLE)) {
    if (!el.closest("[aria-hidden='true']")) add(el.getBoundingClientRect());
  }
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) => {
      const el = node.parentElement;
      if (!el || !node.textContent?.trim()) return NodeFilter.FILTER_REJECT;
      return el.closest(`[aria-hidden='true'], ${WHOLE}`)
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT;
    },
  });
  const range = document.createRange();
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    range.selectNodeContents(node);
    for (const r of range.getClientRects()) add(r);
  }
  return out;
}
