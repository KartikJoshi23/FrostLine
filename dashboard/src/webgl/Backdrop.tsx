// The WebGL layer behind the pages (plan 7.3.3): a slow aurora under a field of faint stars, the
// particle river of live transfers, a pulse ring for each new block, film grain, a soft light that
// follows the cursor, and a camera that eases to each page's place. It also draws the frosted
// glass: under each panel's box (panes.ts) the aurora is blurred and the river's points turn to
// soft, dim discs, so the panels read as glass over moving light without the browser blurring a
// moving canvas.
//
// One way of drawing since 10 December (Prem: no graphics switch, the high look only). It holds
// the frame rate on a laptop's own graphics chip (7.3.6) because the costly parts are drawn small:
// the aurora at half the screen's size in CSS pixels (it is soft, so it loses nothing), and the
// frost is a dozen reads of that picture a step down its mipmaps. Bloom is drawn into each point
// and into the ring instead of over the whole screen. With reduced motion or no WebGL, a still
// gradient is drawn instead, and the panels blur it (CSS).
// The river's points and the ring fade wherever text sits (reading.ts), and the aurora dims
// there, so the motion stays behind and beside the text and never crosses it (PK2).

import { Canvas, type RootState, useFrame } from "@react-three/fiber";
import { type RefObject, useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { usePageVisible, useReducedMotion, webglAvailable } from "../lib/motion";
import { PALETTE } from "../lib/palette";
import { useLive } from "../store/live";
import "./console";
import { MAX_PANES, readPanes } from "./panes";
import { type Box, FEATHER, MAX_BOXES, mergeBoxes, readingBoxes } from "./reading";
import { bed, River } from "./river";

/** Particles at most (plan 7.3.6: at most 20,000) and the device pixel ratio cap (at most 1.5). */
const PARTICLES = 20_000;
const DPR = 1.5;
/** The aurora is drawn at this fraction of the screen's size (CSS pixels) in each direction: a
 * half since 11 December, where a quarter blurred its rays and let its finest folds flicker. */
const SKY_SCALE = 2;

/** How often the page's text is measured again, in milliseconds: often enough to follow a page
 * change or new live data, rarely enough to cost nothing. */
const MEASURE_MS = 400;

/** The boxes to keep clear, measured from the page a few times a second. */
function useReadingBoxes(): RefObject<Box[]> {
  const boxes = useRef<Box[]>([]);
  useEffect(() => {
    const measure = () => {
      boxes.current = mergeBoxes(readingBoxes(document.body));
    };
    measure();
    const id = window.setInterval(measure, MEASURE_MS);
    window.addEventListener("resize", measure);
    return () => {
      window.clearInterval(id);
      window.removeEventListener("resize", measure);
    };
  }, []);
  return boxes;
}

/** Where the cursor is, in CSS pixels; far away when it has left the window. */
function usePointer(): RefObject<{ x: number; y: number }> {
  const at = useRef({ x: -1e4, y: -1e4 });
  useEffect(() => {
    const move = (e: PointerEvent) => {
      at.current = { x: e.clientX, y: e.clientY };
    };
    const away = () => {
      at.current = { x: -1e4, y: -1e4 };
    };
    window.addEventListener("pointermove", move, { passive: true });
    document.documentElement.addEventListener("pointerleave", away);
    return () => {
      window.removeEventListener("pointermove", move);
      document.documentElement.removeEventListener("pointerleave", away);
    };
  }, []);
  return at;
}

/**
 * A shader material whose uniforms are this very object, so a value set on it in useFrame is the
 * value drawn. Handed to R3F as the uniforms prop of a shaderMaterial element, each uniform is
 * copied into a new object on the material (R3F 9.8): numbers set later on the original never
 * reached the GPU, only vectors and arrays changed in place did. The aurora stood still, the block
 * ring never showed and nothing was kept clear behind the text (PK2; shader.test.ts).
 */
function useShader<U extends Record<string, THREE.IUniform>>(
  make: () => U,
  options: Omit<THREE.ShaderMaterialParameters, "uniforms">,
): { material: THREE.ShaderMaterial; uniforms: U } {
  const [made] = useState(() => {
    const uniforms = make();
    return { uniforms, material: new THREE.ShaderMaterial({ ...options, uniforms }) };
  });
  useEffect(() => () => made.material.dispose(), [made]);
  return made;
}

/** The uniforms every shader here shares: the text to keep clear, the panes of glass, and the
 * canvas's size. They are the same objects in every material, so one write reaches them all. */
function sharedUniforms() {
  return {
    uBoxes: { value: Array.from({ length: MAX_BOXES }, () => new THREE.Vector4()) },
    uBoxCount: { value: 0 },
    uPaneBox: { value: Array.from({ length: MAX_PANES }, () => new THREE.Vector4()) },
    uPaneShape: { value: Array.from({ length: MAX_PANES }, () => new THREE.Vector2()) },
    uPaneCount: { value: 0 },
    uBufferHeight: { value: 1 },
    uPixelRatio: { value: 1 },
    uView: { value: new THREE.Vector2(1, 1) },
  };
}
type Shared = ReturnType<typeof sharedUniforms>;

// The loops stop at the count, so a page with few lines of text or panes costs few tests per
// fragment; a pane's box is tested before its corners are. SHARED_GLSL serves both kinds of
// shader; SCREEN_GLSL adds what only a fragment shader can know, its place on the screen.
const SHARED_GLSL = /* glsl */ `
#define MAX_BOXES ${MAX_BOXES}
#define MAX_PANES ${MAX_PANES}
uniform vec4 uBoxes[MAX_BOXES]; // left, top, right, bottom in CSS pixels
uniform int uBoxCount;
uniform vec4 uPaneBox[MAX_PANES]; // left, top, width, height in CSS pixels
uniform vec2 uPaneShape[MAX_PANES]; // corner radius in CSS pixels, how far it has come in
uniform int uPaneCount;
uniform float uBufferHeight; // the drawing buffer's height in device pixels
uniform float uPixelRatio; // device pixels per CSS pixel
uniform vec2 uView; // the canvas in CSS pixels

// How much of the motion is drawn at p: none inside a box to keep clear, all of it from
// ${FEATHER} CSS pixels outside one.
float readingAt(vec2 p) {
  float m = 0.0;
  for (int i = 0; i < MAX_BOXES; i++) {
    if (i >= uBoxCount) break;
    vec4 b = uBoxes[i];
    vec2 d = max(b.xy - p, p - b.zw);
    m = max(m, 1.0 - smoothstep(0.0, ${FEATHER.toFixed(1)}, length(max(d, 0.0))));
  }
  return 1.0 - m;
}

// How far p lies outside a box of half-size e with corners of radius r (negative inside).
float roundedBox(vec2 p, vec2 e, float r) {
  vec2 q = abs(p) - e + r;
  return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

// How much of p lies under glass: 1 inside a pane, 0 outside, across half a pixel at its edge.
float underGlass(vec2 p) {
  float c = 0.0;
  for (int i = 0; i < MAX_PANES; i++) {
    if (i >= uPaneCount) break;
    vec4 b = uPaneBox[i];
    if (p.x < b.x - 1.0 || p.y < b.y - 1.0 || p.x > b.x + b.z + 1.0 || p.y > b.y + b.w + 1.0) {
      continue;
    }
    vec2 e = 0.5 * b.zw;
    float d = roundedBox(p - b.xy - e, e, uPaneShape[i].x);
    c = max(c, (1.0 - smoothstep(-0.5, 0.5, d)) * uPaneShape[i].y);
  }
  return c;
}

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }`;

const SCREEN_GLSL = /* glsl */ `${SHARED_GLSL}
// This fragment's place in CSS pixels from the top left.
vec2 screenPoint() {
  return vec2(gl_FragCoord.x, uBufferHeight - gl_FragCoord.y) / uPixelRatio;
}`;

/** Measures the page once a frame (panes) or a few times a second (text), into the shared
 * uniforms, before anything is drawn. */
function Measure({ shared, boxes }: { shared: Shared; boxes: RefObject<Box[]> }) {
  const buffer = useMemo(() => new THREE.Vector2(), []);
  useFrame((state: RootState) => {
    state.gl.getDrawingBufferSize(buffer);
    const { width, height } = state.size;
    shared.uBufferHeight.value = buffer.y;
    shared.uPixelRatio.value = height > 0 ? buffer.y / height : 1;
    shared.uView.value.set(width, height);
    const list = boxes.current;
    const count = Math.min(list.length, MAX_BOXES);
    for (let i = 0; i < count; i++) {
      const b = list[i] as Box;
      shared.uBoxes.value[i]?.set(b.x, b.y, b.x + b.w, b.y + b.h);
    }
    shared.uBoxCount.value = count;
    const panes = readPanes(performance.now() / 1000, width, height);
    for (const [i, p] of panes.entries()) {
      shared.uPaneBox.value[i]?.set(p.x, p.y, p.w, p.h);
      shared.uPaneShape.value[i]?.set(p.r, p.a);
    }
    shared.uPaneCount.value = panes.length;
  }, -1);
  return null;
}

const FULL_SCREEN_VERTEX = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

// The aurora, drawn small. Its curtains drift; a wash of light falls from the top; it dims behind
// text. It is stored with a gamma of 2.2 and half a step of noise, so its dark blues show no steps
// in 8 bits.
const AURORA_FRAGMENT = /* glsl */ `
uniform float uTime;
uniform vec2 uShift;
uniform vec3 uBg;
uniform vec3 uA;
uniform vec3 uB;
uniform vec3 uC;
uniform vec2 uSkySize; // the small picture's size in its own pixels
uniform float uSkyScale; // CSS pixels per pixel of it
varying vec2 vUv;
${SCREEN_GLSL}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
             mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
// Five octaves: a sixth would fold finer than the small picture's pixels, so it would only flicker.
float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  for (int i = 0; i < 5; i++) { v += a * noise(p); p *= 2.03; a *= 0.5; }
  return v;
}
void main() {
  vec2 p = vUv + uShift;
  float t = uTime * 0.02;
  float band = fbm(vec2(p.x * 1.4 + t, p.y * 0.8 - t * 0.5));
  float curtain = smoothstep(0.40, 0.95, fbm(vec2(p.x * 3.0 - t * 1.3, band * 2.4 + p.y * 0.35)));
  float rays = fbm(vec2(p.x * 11.0 + band * 3.0, t * 1.5));
  curtain *= 0.7 + 0.6 * rays;
  float fade = smoothstep(0.1, 0.7, vUv.y) * (1.0 - smoothstep(0.86, 1.0, vUv.y));
  vec3 colour = mix(uA, uB, smoothstep(0.35, 0.75, band));
  colour = mix(colour, uC, smoothstep(0.6, 1.0, curtain) * 0.5);
  float wash = (1.0 - smoothstep(0.0, 1.0, length((vUv - vec2(0.5, 1.08)) * vec2(0.75, 1.5)))) * 0.1;
  vec2 css = vec2(gl_FragCoord.x, uSkySize.y - gl_FragCoord.y) * uSkyScale;
  float veil = mix(0.4, 1.0, readingAt(css));
  float alpha = clamp((curtain * fade * 0.34 + wash) * veil, 0.0, 1.0);
  vec3 c = pow(mix(uBg, colour, alpha), vec3(1.0 / 2.2));
  c += (hash(gl_FragCoord.xy + fract(uTime * 7.0) * 113.0) - 0.5) / 255.0;
  gl_FragColor = vec4(c, 1.0);
}`;

// The sky on screen: the small aurora drawn large, stars, the cursor's light and, under each pane,
// the frost: the aurora blurred over about 20 CSS pixels and lifted a little, cool. Grain last.
const SKY_FRAGMENT = /* glsl */ `
uniform sampler2D uAurora;
uniform float uTime;
uniform vec2 uPointer; // the cursor in CSS pixels
uniform vec3 uLight;
varying vec2 vUv;
${SCREEN_GLSL}

vec3 sky(vec2 uv) {
  return pow(texture2D(uAurora, uv).rgb, vec3(2.2));
}

// The aurora one step down its mipmaps, a quarter of the screen's size: soft enough that a dozen
// reads of it make the frost.
vec3 frosted(vec2 uv) {
  return pow(textureLod(uAurora, uv, 1.0).rgb, vec3(2.2));
}

void main() {
  vec2 p = screenPoint();
  vec3 c = sky(vUv);
  vec2 cell = floor(p / 5.0);
  float h = hash(cell);
  if (h > 0.9965) {
    vec2 at = (cell + 0.5 + (vec2(hash(cell + 7.1), hash(cell + 3.7)) - 0.5) * 0.6) * 5.0;
    float twinkle = 0.55 + 0.45 * sin(uTime * (0.6 + 2.0 * fract(h * 97.0)) + h * 91.0);
    float star = smoothstep(1.5, 0.0, length(p - at)) * twinkle * (h - 0.9965) / 0.0035;
    c += vec3(0.7, 0.82, 1.0) * star * 0.4 * readingAt(p);
  }
  vec2 d = p - uPointer;
  c += uLight * exp(-dot(d, d) / 96800.0) * 0.016;
  float glass = underGlass(p);
  if (glass > 0.0) {
    vec3 blur = frosted(vUv) * 0.2;
    vec2 px = 1.0 / uView; // one CSS pixel, in UV
    for (int i = 0; i < 6; i++) {
      float a = float(i) * 1.0472;
      vec2 o = vec2(cos(a), sin(a)) * px;
      blur += frosted(vUv + o * 10.0) * 0.0667 + frosted(vUv + o * 20.0) * 0.0667;
    }
    vec3 frost = blur * 0.85 + vec3(0.0030, 0.0042, 0.0080);
    c = mix(c, frost, glass);
  }
  gl_FragColor = vec4(c, 1.0);
  #include <colorspace_fragment>
  gl_FragColor.rgb += (hash(gl_FragCoord.xy + fract(uTime * 7.0) * 113.0) - 0.5) * (3.0 / 255.0);
}`;

function Sky({
  shared,
  pointer,
}: {
  shared: Shared;
  pointer: RefObject<{ x: number; y: number }>;
}) {
  const target = useMemo(
    () =>
      // Mipmapped, for the frost; three makes the mipmaps after each render into it.
      new THREE.WebGLRenderTarget(1, 1, {
        depthBuffer: false,
        minFilter: THREE.LinearMipmapLinearFilter,
        magFilter: THREE.LinearFilter,
        generateMipmaps: true,
      }),
    [],
  );
  useEffect(() => () => target.dispose(), [target]);
  const aurora = useShader(
    () => ({
      uTime: { value: 0 },
      uShift: { value: new THREE.Vector2() },
      uBg: { value: new THREE.Color(PALETTE.night900) },
      uA: { value: new THREE.Color(PALETTE.aurora) },
      uB: { value: new THREE.Color(PALETTE.violet) },
      uC: { value: new THREE.Color(PALETTE.ice) },
      uSkySize: { value: new THREE.Vector2(1, 1) },
      uSkyScale: { value: SKY_SCALE },
      ...shared,
    }),
    {
      vertexShader: FULL_SCREEN_VERTEX,
      fragmentShader: AURORA_FRAGMENT,
      depthWrite: false,
      depthTest: false,
    },
  );
  const screen = useShader(
    () => ({
      uAurora: { value: target.texture },
      uTime: { value: 0 },
      uPointer: { value: new THREE.Vector2(-1e4, -1e4) },
      uLight: { value: new THREE.Color(PALETTE.ice) },
      ...shared,
    }),
    {
      vertexShader: FULL_SCREEN_VERTEX,
      fragmentShader: SKY_FRAGMENT,
      depthWrite: false,
      depthTest: false,
    },
  );
  // The small aurora is drawn by itself, into the target, before the frame.
  const small = useMemo(() => {
    const scene = new THREE.Scene();
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), aurora.material);
    quad.frustumCulled = false;
    scene.add(quad);
    return { scene, camera: new THREE.Camera(), quad };
  }, [aurora.material]);
  useEffect(() => () => small.quad.geometry.dispose(), [small]);

  useFrame((state) => {
    const w = Math.max(1, Math.round(state.size.width / SKY_SCALE));
    const h = Math.max(1, Math.round(state.size.height / SKY_SCALE));
    if (target.width !== w || target.height !== h) target.setSize(w, h);
    const t = state.clock.elapsedTime;
    aurora.uniforms.uTime.value = t;
    aurora.uniforms.uShift.value.set(
      state.camera.position.x * 0.02,
      state.camera.position.y * 0.02,
    );
    aurora.uniforms.uSkySize.value.set(w, h);
    aurora.uniforms.uSkyScale.value = state.size.width / w;
    state.gl.setRenderTarget(target);
    state.gl.render(small.scene, small.camera);
    state.gl.setRenderTarget(null);
    screen.uniforms.uTime.value = t;
    screen.uniforms.uPointer.value.set(pointer.current.x, pointer.current.y);
  });

  return (
    <mesh frustumCulled={false} renderOrder={-1} material={screen.material}>
      <planeGeometry args={[2, 2]} />
    </mesh>
  );
}

// Each point carries its own glow (a bright core in a soft halo), which bloom drew over the whole
// screen before. Under glass a point grows soft and dim, as light seen through frost.
const POINT_VERTEX = /* glsl */ `
attribute float aSize;
attribute float aIce;
attribute float aAlpha;
uniform float uScale;
varying float vIce;
varying float vAlpha;
varying float vSoft;
${SHARED_GLSL}
void main() {
  // A point not on screen (waiting, or gone) is not drawn at all, so its pixels cost nothing.
  if (aAlpha <= 0.0) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    gl_PointSize = 0.0;
    return;
  }
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mv;
  vec2 ndc = gl_Position.xy / gl_Position.w;
  float glass = underGlass(vec2(0.5 + 0.5 * ndc.x, 0.5 - 0.5 * ndc.y) * uView);
  gl_PointSize = aSize * uScale / -mv.z * (1.0 + 2.2 * glass);
  vIce = aIce;
  vAlpha = aAlpha * (1.0 - 0.75 * glass);
  vSoft = glass;
}`;

const POINT_FRAGMENT = /* glsl */ `
uniform vec3 uFlow;
uniform vec3 uIce;
varying float vIce;
varying float vAlpha;
varying float vSoft;
${SCREEN_GLSL}
void main() {
  // Light falls to nothing before the point's square ends, so no disc shows the square's edges
  // (the soft disc kept a tenth of its light there until 11 December).
  float d = length(gl_PointCoord - 0.5);
  float edge = 1.0 - smoothstep(0.38, 0.5, d);
  float sharp = smoothstep(0.26, 0.0, d) + 0.45 * exp(-d * d * 14.0);
  float soft = exp(-d * d * 16.0);
  float a = mix(sharp, soft, vSoft) * edge * vAlpha;
  if (a < 0.01) discard;
  a *= readingAt(screenPoint());
  if (a < 0.01) discard;
  gl_FragColor = vec4(mix(uFlow, uIce, vIce), min(a, 1.0));
  #include <colorspace_fragment>
}`;

const HALF_WIDTH = 8.5;

function RiverPoints({ shared }: { shared: Shared }) {
  const river = useMemo(() => new River(PARTICLES), []);
  const buffers = useMemo(() => {
    const position = new Float32Array(PARTICLES * 3);
    const alpha = new Float32Array(PARTICLES);
    const geometry = new THREE.BufferGeometry();
    const dynamic = (array: Float32Array, size: number) =>
      new THREE.BufferAttribute(array, size).setUsage(THREE.DynamicDrawUsage);
    const attributes = {
      position: dynamic(position, 3),
      aSize: dynamic(river.size, 1),
      aIce: dynamic(river.ice, 1),
      aAlpha: dynamic(alpha, 1),
    };
    for (const [name, attribute] of Object.entries(attributes))
      geometry.setAttribute(name, attribute);
    return { geometry, position, alpha, attributes };
  }, [river]);
  useEffect(() => () => buffers.geometry.dispose(), [buffers]);
  const { material, uniforms } = useShader(
    () => ({
      uScale: { value: 46 },
      uFlow: { value: new THREE.Color(PALETTE.aurora) },
      uIce: { value: new THREE.Color(PALETTE.ice) },
      ...shared,
    }),
    {
      vertexShader: POINT_VERTEX,
      fragmentShader: POINT_FRAGMENT,
      transparent: true,
      depthWrite: false,
      depthTest: false,
      blending: THREE.AdditiveBlending,
    },
  );
  const chillSeen = useRef(useLive.getState().chill);
  const slowUntil = useRef(0);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.1);
    const t = state.clock.elapsedTime;
    const live = useLive.getState();
    for (const batch of live.takePending()) river.spawn(batch.bands);
    if (live.chill !== chillSeen.current) {
      chillSeen.current = live.chill;
      river.chill();
      slowUntil.current = t + 6;
    }
    const left = slowUntil.current - t;
    const slow = left > 0 ? 0.2 + 0.8 * (1 - left / 6) ** 3 : 1;
    river.step(dt, slow);
    const { position, alpha, attributes } = buffers;
    for (let i = 0; i < PARTICLES; i++) {
      const p = river.progress[i] as number;
      if (p < 0 || p > 1) {
        alpha[i] = 0;
        continue;
      }
      alpha[i] = Math.min(1, p * 12, (1 - p) * 12) * 0.9;
      position[i * 3] = -HALF_WIDTH + 2 * HALF_WIDTH * p;
      position[i * 3 + 1] = bed(p, t) + (river.lane[i] as number);
      position[i * 3 + 2] = river.depth[i] as number;
    }
    uniforms.uScale.value = 46 * state.viewport.dpr;
    attributes.position.needsUpdate = true;
    attributes.aSize.needsUpdate = true;
    attributes.aIce.needsUpdate = true;
    attributes.aAlpha.needsUpdate = true;
  });

  return <points geometry={buffers.geometry} material={material} frustumCulled={false} />;
}

// The ring is drawn, not built of triangles: a square around it, and in each pixel its distance
// from the ring's line, so the line stays 2 CSS pixels wide and smooth at any size, with a glow
// around it. A ring of triangles 3% of its radius wide broke into dashes while it was small and
// had stepped edges without antialiasing (11 December). Under glass the line turns to a wide, dim
// glow, as light seen through frost.
const RING_VERTEX = /* glsl */ `
uniform float uExtent; // half the square's side, in the ring's own units
varying vec2 vLocal;
void main() {
  vLocal = position.xy * uExtent;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(vLocal, 0.0, 1.0);
}`;

const RING_FRAGMENT = /* glsl */ `
uniform vec3 uColour;
uniform float uOpacity;
uniform float uRadius;
varying vec2 vLocal;
${SCREEN_GLSL}
void main() {
  float r = length(vLocal);
  // The ring's units per screen pixel, the same in every direction: taken from the square's own
  // coordinates, which change smoothly. fwidth(r) read 41% more on the diagonals than on the axes
  // and broke at the centre, which drew a dark cross in the glow of a young ring (11 December).
  vec2 dx = dFdx(vLocal);
  vec2 dy = dFdy(vLocal);
  float unit = sqrt(abs(dx.x * dy.y - dx.y * dy.x));
  float d = abs(r - uRadius) / max(unit, 1e-6) / uPixelRatio; // CSS pixels from the line
  vec2 p = screenPoint();
  float line = 1.0 - smoothstep(0.5, 1.5, d);
  float glow = exp(-d * d / 80.0);
  float frost = exp(-d * d / 600.0);
  float a = mix(0.9 * line + 0.4 * glow, 0.3 * frost, underGlass(p)) * uOpacity * readingAt(p);
  if (a < 0.003) discard;
  gl_FragColor = vec4(uColour, min(a, 1.0));
  #include <colorspace_fragment>
}`;

const RING_CENTRE = new THREE.Vector3(0, -0.7, -0.5);
/** How far the ring's glow reaches past its line, in CSS pixels: the square must hold it. */
const RING_REACH = 80;

/** A coral ring for each new block, at most one every 2.8 seconds (TRON makes one every 3). */
function PulseRing({ shared }: { shared: Shared }) {
  const mesh = useRef<THREE.Mesh>(null);
  const { material, uniforms } = useShader(
    () => ({
      uColour: { value: new THREE.Color(PALETTE.coral) },
      uOpacity: { value: 0 },
      uRadius: { value: 1 },
      uExtent: { value: 1 },
      ...shared,
    }),
    {
      vertexShader: RING_VERTEX,
      fragmentShader: RING_FRAGMENT,
      transparent: true,
      depthWrite: false,
      depthTest: false,
      blending: THREE.AdditiveBlending,
    },
  );
  // The ring is drawn once in its first frame, wholly transparent. Its program is finished only at
  // its first draw, and when that waited for a block to arrive the screen stood still for about
  // 130 ms a few seconds after the page opened (11 December); now it happens while the page loads.
  const unseen = useRef(true);
  const seen = useRef(useLive.getState().blockPulses);
  const started = useRef(-10);
  useFrame((state) => {
    if (unseen.current) {
      unseen.current = false;
      uniforms.uOpacity.value = 0;
      if (mesh.current) mesh.current.visible = true;
      return;
    }
    const t = state.clock.elapsedTime;
    const pulses = useLive.getState().blockPulses;
    if (pulses - seen.current > 3) seen.current = pulses - 1;
    if (pulses > seen.current && t - started.current > 2.8) {
      seen.current += 1;
      started.current = t;
    }
    const k = (t - started.current) / 1.8;
    const on = k >= 0 && k <= 1;
    const radius = 0.3 + k * 4.2;
    // World units per CSS pixel at the ring's distance, for the square to hold the glow.
    const fov = (state.camera as THREE.PerspectiveCamera).fov ?? 45;
    const away = state.camera.position.distanceTo(RING_CENTRE);
    const perPixel = (2 * away * Math.tan((fov * Math.PI) / 360)) / Math.max(1, state.size.height);
    uniforms.uOpacity.value = on ? (1 - k) ** 2 * 0.85 : 0;
    uniforms.uRadius.value = radius;
    uniforms.uExtent.value = radius + RING_REACH * perPixel;
    if (mesh.current) mesh.current.visible = on;
  });
  return (
    <mesh
      ref={mesh}
      position={RING_CENTRE}
      visible={false}
      material={material}
      frustumCulled={false}
    >
      <planeGeometry args={[2, 2]} />
    </mesh>
  );
}

/** Each page's place for the camera, in the nav bar's order. */
const CAMERA: [number, number, number][] = [
  [0, 0, 10],
  [1.6, 0.4, 10.5],
  [0.4, 1, 11],
  [-1.8, -0.4, 10.5],
  [-0.6, 1.2, 11.5],
  [0, 0, 12],
];

/** The camera eases towards each page's place: page changes are camera moves. */
function CameraRig({ page }: { page: number }) {
  const target = useMemo(() => new THREE.Vector3(...(CAMERA[page - 1] ?? [0, 0, 10])), [page]);
  useFrame((state, delta) => {
    state.camera.position.lerp(target, 1 - Math.exp(-Math.min(delta, 0.1) * 1.6));
    state.camera.lookAt(0, -0.4, 0);
  });
  return null;
}

export function Backdrop({ page, river }: { page: number; river: boolean }) {
  const still = useReducedMotion();
  const visible = usePageVisible();
  if (still || !webglAvailable()) {
    return <div className="backdrop backdrop-still" aria-hidden="true" />;
  }
  return <Moving page={page} river={river} visible={visible} />;
}

function Moving({ page, river, visible }: { page: number; river: boolean; visible: boolean }) {
  const boxes = useReadingBoxes();
  const pointer = usePointer();
  const shared = useMemo(sharedUniforms, []);
  // The panels leave their frost to the backdrop while it draws (styles.css).
  useEffect(() => {
    document.documentElement.dataset.backdrop = "webgl";
    return () => {
      delete document.documentElement.dataset.backdrop;
    };
  }, []);
  return (
    <div className="backdrop" aria-hidden="true">
      <Canvas
        flat
        dpr={[1, DPR]}
        frameloop={visible ? "always" : "never"}
        camera={{ position: [0, 0, 10], fov: 45, near: 0.1, far: 100 }}
        gl={{
          antialias: false,
          alpha: false,
          depth: false,
          stencil: false,
          powerPreference: "high-performance",
        }}
      >
        <Measure shared={shared} boxes={boxes} />
        <Sky shared={shared} pointer={pointer} />
        {river && <RiverPoints shared={shared} />}
        {river && <PulseRing shared={shared} />}
        <CameraRig page={page} />
      </Canvas>
    </div>
  );
}
