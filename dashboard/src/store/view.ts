// View settings that are not in the address bar: the WebGL quality preset of plan 7.3.6.
// "off" draws every scene without WebGL; it is also used when the browser has no WebGL.

import { create } from "zustand";

export const QUALITIES = ["high", "low", "off"] as const;
export type Quality = (typeof QUALITIES)[number];

const KEY = "frostline.quality";

function stored(): Quality {
  try {
    const q = window.localStorage.getItem(KEY);
    if (q && (QUALITIES as readonly string[]).includes(q)) return q as Quality;
  } catch {
    // storage can be blocked; the default stands
  }
  return "high";
}

interface View {
  quality: Quality;
  setQuality: (q: Quality) => void;
}

export const useView = create<View>((set) => ({
  quality: typeof window === "undefined" ? "high" : stored(),
  setQuality: (quality) => {
    try {
      window.localStorage.setItem(KEY, quality);
    } catch {
      // storage can be blocked; the choice lasts for this visit
    }
    set({ quality });
  },
}));

/** Particles at most per preset (plan 7.3.6: at most 20,000). */
export const PARTICLES: Record<Quality, number> = { high: 20_000, low: 6_000, off: 0 };
/** Device pixel ratio cap per preset (plan 7.3.6: at most 1.5). */
export const DPR: Record<Quality, number> = { high: 1.5, low: 1, off: 1 };
