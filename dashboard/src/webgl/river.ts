// The particle river of scene 1 (plan 7.3.2), without WebGL so its rules can be tested: one
// particle for each live USDT transfer, sized by its amount band, never more than the preset's
// cap (at most 20,000, plan 7.3.6). When the river is full the oldest particles are reused.

import { BANDS, type Bands } from "../lib/messages";

export const BAND_SIZE: Record<(typeof BANDS)[number], number> = {
  "under 10": 1.6,
  "10 to 1,000": 2.6,
  "1,000 to 100,000": 4.2,
  "100,000 and over": 7,
};

/** Transfers arrive in batches every 6 seconds (plan 7.2); each batch enters over that time. */
export const SPREAD_S = 6;
/** Seconds a particle takes to cross the screen. */
export const CROSSING_S = 16;
const GONE = 2;

export class River {
  readonly capacity: number;
  readonly progress: Float32Array; // below 0: waiting to enter; 0 to 1: on screen; above 1: gone
  readonly speed: Float32Array;
  readonly lane: Float32Array;
  readonly depth: Float32Array;
  readonly size: Float32Array;
  readonly ice: Float32Array;
  private next = 0;

  constructor(
    capacity: number,
    private readonly random: () => number = Math.random,
  ) {
    this.capacity = capacity;
    this.progress = new Float32Array(capacity).fill(GONE);
    this.speed = new Float32Array(capacity);
    this.lane = new Float32Array(capacity);
    this.depth = new Float32Array(capacity);
    this.size = new Float32Array(capacity);
    this.ice = new Float32Array(capacity);
  }

  /** One particle per transfer in the batch; returns how many were placed. */
  spawn(bands: Bands): number {
    let placed = 0;
    for (const band of BANDS) {
      const n = bands[band] ?? 0;
      for (let k = 0; k < n; k++) {
        this.place(BAND_SIZE[band]);
        placed++;
      }
    }
    return placed;
  }

  private place(size: number): void {
    if (this.capacity === 0) return;
    const i = this.next;
    this.next = (this.next + 1) % this.capacity;
    const r = this.random;
    const speed = (0.8 + 0.4 * r()) / CROSSING_S;
    this.speed[i] = speed;
    this.progress[i] = -r() * SPREAD_S * speed;
    this.lane[i] = (r() + r() + r() - 1.5) * 0.55;
    this.depth[i] = (r() - 0.5) * 3;
    this.size[i] = size;
    this.ice[i] = 0;
  }

  /** Moves every particle on; slow is 1 normally and lower while a freeze chills the river. */
  step(dt: number, slow = 1): void {
    for (let i = 0; i < this.capacity; i++) {
      const p = this.progress[i] as number;
      if (p > 1) continue;
      this.progress[i] = p + (this.speed[i] as number) * dt * slow;
      const ice = this.ice[i] as number;
      if (ice > 0) this.ice[i] = Math.max(0, ice - dt * 0.12);
    }
  }

  /** A freeze executed: the particles near the middle of the river turn to ice. */
  chill(): void {
    for (let i = 0; i < this.capacity; i++) {
      const p = this.progress[i] as number;
      if (p >= 0.25 && p <= 0.75) this.ice[i] = 1;
    }
  }

  /** Particles waiting or on screen. */
  inUse(): number {
    let n = 0;
    for (let i = 0; i < this.capacity; i++) if ((this.progress[i] as number) <= 1) n++;
    return n;
  }
}

/** Height of the river bed at progress p across the screen and time t. */
export function bed(p: number, t: number): number {
  return 0.85 * Math.sin(p * 5.2 + 0.4) - 0.7 + 0.12 * Math.sin(p * 13 + t * 0.6);
}
