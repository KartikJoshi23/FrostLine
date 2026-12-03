// The palette validator of plan 7.3.3: text contrast on the night backgrounds (WCAG 2.2), and how
// far apart the colour roles stay for viewers with colour-vision deficiency.
// - Simulation: Machado, Oliveira and Fernandes (2009), IEEE TVCG 15(6), 1291-1298, Table 1 at
//   severity 1.0 (https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html).
//   We apply the matrices to linear RGB; the authors' page does not name the space.
// - Distance: OKLab. CSS Color 4, section 14.2.1, takes one just-noticeable difference as 0.02
//   (https://www.w3.org/TR/css-color-4/#GMA-Binary-local-MINDE). Our floor is four of them, for
//   every pair of roles under every vision. The floor is our choice, made in P11.
// Colour never carries a meaning alone on the dashboard: every state also has an icon and a word.
//
// Changed from the starting values of plan 7.3.3 because they failed (P11, 2 Dec 2026):
// - slate #5C6A85 -> #74839F: 3.2 to 3.7 to 1 on the night backgrounds, below the 4.5 needed for
//   quiet labels; now 4.5 to 5.3.
// - ice #8BE9FF -> #A5ECFE: 0.060 from aurora under tritanopia, below the floor of 0.08; now 0.088.

export const PALETTE = {
  night900: "#05070d",
  night800: "#0a0f1c",
  night700: "#121a2e",
  snow: "#eef3ff",
  mist: "#a9b4c9",
  slate: "#74839f",
  ice: "#a5ecfe",
  aurora: "#4be3a6",
  amber: "#ffb648",
  violet: "#b193ff",
  coral: "#ff6b7d",
} as const;

export const BACKGROUNDS = ["night900", "night800", "night700"] as const;
export const TEXT = ["snow", "mist", "slate"] as const; // text, WCAG AA: 4.5 to 1
export const ROLES = ["ice", "aurora", "amber", "violet", "coral"] as const; // also used as text
export const TEXT_CONTRAST = 4.5;
export const JND = 0.02;
export const MIN_SEPARATION = 4 * JND;

type RGB = [number, number, number];

function channel(c: number): number {
  const s = c / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

export function linear(hex: string): RGB {
  const n = Number.parseInt(hex.slice(1), 16);
  return [channel((n >> 16) & 255), channel((n >> 8) & 255), channel(n & 255)];
}

export function contrast(a: string, b: string): number {
  const lum = (hex: string) => {
    const [r, g, bl] = linear(hex);
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl;
  };
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

const MACHADO: Record<string, number[][]> = {
  protanopia: [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
  ],
  deuteranopia: [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.01182, 0.04294, 0.968881],
  ],
  tritanopia: [
    [1.255528, -0.076749, -0.178779],
    [-0.078411, 0.930809, 0.147602],
    [0.004733, 0.691367, 0.3039],
  ],
};
export const VISION = ["typical", ...Object.keys(MACHADO)] as const;

export function simulate(rgb: RGB, vision: string): RGB {
  const m = MACHADO[vision];
  if (!m) return rgb;
  return m.map((row) =>
    Math.min(
      1,
      Math.max(0, (row[0] ?? 0) * rgb[0] + (row[1] ?? 0) * rgb[1] + (row[2] ?? 0) * rgb[2]),
    ),
  ) as RGB;
}

export function oklab([r, g, b]: RGB): RGB {
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

export function distance(a: string, b: string, vision = "typical"): number {
  const p = oklab(simulate(linear(a), vision));
  const q = oklab(simulate(linear(b), vision));
  return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
}

/** The closest pair of colour roles for one kind of vision. */
export function closestRoles(vision: string): { pair: [string, string]; distance: number } {
  let best = { pair: ["", ""] as [string, string], distance: Number.POSITIVE_INFINITY };
  for (const [i, a] of ROLES.entries()) {
    for (const b of ROLES.slice(i + 1)) {
      const d = distance(PALETTE[a], PALETTE[b], vision);
      if (d < best.distance) best = { pair: [a, b], distance: d };
    }
  }
  return best;
}
