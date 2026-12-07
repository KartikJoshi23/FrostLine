// The WebGL layer behind story mode (plan 7.3.3): a slow aurora shader, the particle river of
// live transfers, a pulse ring for each new block, bloom and grain, and a camera that moves
// between scenes. Quality presets: high (bloom, up to 20,000 particles, pixel ratio 1.5), low,
// and off. With reduced motion, quality off, or no WebGL, a still gradient is drawn instead.
// The river's points and the ring fade wherever text sits (reading.ts), so the motion stays
// behind and beside the text and never crosses it (PK2).

import { Canvas, type RootState, useFrame } from "@react-three/fiber";
import { Bloom, EffectComposer, Noise } from "@react-three/postprocessing";
import { type RefObject, useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { usePageVisible, useReducedMotion, webglAvailable } from "../lib/motion";
import { PALETTE } from "../lib/palette";
import { useLive } from "../store/live";
import { DPR, PARTICLES, useView } from "../store/view";
import { type Box, FEATHER, MAX_BOXES, mergeBoxes, readingBoxes } from "./reading";
import { bed, River } from "./river";

/** How often the page's text is measured again, in milliseconds: often enough to follow a scene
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

// The loop stops at the count, so a scene with few lines of text costs few tests per fragment.
const READING_GLSL = /* glsl */ `
#define MAX_BOXES ${MAX_BOXES}
uniform vec4 uBoxes[MAX_BOXES]; // left, top, right, bottom in CSS pixels
uniform int uBoxCount;
uniform float uBufferHeight; // the drawing buffer's height in device pixels
uniform float uPixelRatio; // device pixels per CSS pixel
// How much of a point or the ring is drawn here: none inside a box to keep clear, all of it from
// ${FEATHER} CSS pixels outside one.
float reading() {
  vec2 p = vec2(gl_FragCoord.x, uBufferHeight - gl_FragCoord.y) / uPixelRatio;
  float m = 0.0;
  for (int i = 0; i < MAX_BOXES; i++) {
    if (i >= uBoxCount) break;
    vec4 b = uBoxes[i];
    vec2 d = max(b.xy - p, p - b.zw);
    m = max(m, 1.0 - smoothstep(0.0, ${FEATHER.toFixed(1)}, length(max(d, 0.0))));
  }
  return 1.0 - m;
}`;

function readingUniforms() {
  return {
    uBoxes: { value: Array.from({ length: MAX_BOXES }, () => new THREE.Vector4()) },
    uBoxCount: { value: 0 },
    uBufferHeight: { value: 1 },
    uPixelRatio: { value: 1 },
  };
}

/** Copies the latest boxes and the canvas's size into a shader's uniforms. */
function setReading(
  u: ReturnType<typeof readingUniforms>,
  boxes: Box[],
  state: RootState,
  buffer: THREE.Vector2,
): void {
  state.gl.getDrawingBufferSize(buffer);
  u.uBufferHeight.value = buffer.y;
  u.uPixelRatio.value = state.size.height > 0 ? buffer.y / state.size.height : 1;
  const count = Math.min(boxes.length, MAX_BOXES);
  for (let i = 0; i < count; i++) {
    const b = boxes[i] as Box;
    u.uBoxes.value[i]?.set(b.x, b.y, b.x + b.w, b.y + b.h);
  }
  u.uBoxCount.value = count;
}

const FULL_SCREEN_VERTEX = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

const AURORA_FRAGMENT = /* glsl */ `
uniform float uTime;
uniform vec2 uShift;
uniform vec3 uBg;
uniform vec3 uA;
uniform vec3 uB;
uniform vec3 uC;
varying vec2 vUv;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
             mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  for (int i = 0; i < 5; i++) { v += a * noise(p); p *= 2.03; a *= 0.5; }
  return v;
}
void main() {
  vec2 p = vUv + uShift;
  float t = uTime * 0.018;
  float band = fbm(vec2(p.x * 1.6 + t, p.y * 0.7 - t * 0.6));
  float curtain = smoothstep(0.42, 0.95, fbm(vec2(p.x * 3.2 - t * 1.4, band * 2.2 + p.y * 0.4)));
  float fade = smoothstep(0.15, 0.75, vUv.y) * (1.0 - smoothstep(0.82, 1.0, vUv.y));
  vec3 colour = mix(uA, uB, smoothstep(0.35, 0.75, band));
  colour = mix(colour, uC, smoothstep(0.65, 1.0, curtain) * 0.45);
  float alpha = curtain * fade * 0.2;
  gl_FragColor = vec4(mix(uBg, colour, alpha), 1.0);
  #include <colorspace_fragment>
}`;

function Aurora() {
  const { material, uniforms } = useShader(
    () => ({
      uTime: { value: 0 },
      uShift: { value: new THREE.Vector2() },
      uBg: { value: new THREE.Color(PALETTE.night900) },
      uA: { value: new THREE.Color(PALETTE.aurora) },
      uB: { value: new THREE.Color(PALETTE.violet) },
      uC: { value: new THREE.Color(PALETTE.ice) },
    }),
    {
      vertexShader: FULL_SCREEN_VERTEX,
      fragmentShader: AURORA_FRAGMENT,
      depthWrite: false,
      depthTest: false,
    },
  );
  useFrame((state) => {
    uniforms.uTime.value = state.clock.elapsedTime;
    uniforms.uShift.value.set(state.camera.position.x * 0.02, state.camera.position.y * 0.02);
  });
  return (
    <mesh frustumCulled={false} renderOrder={-1} material={material}>
      <planeGeometry args={[2, 2]} />
    </mesh>
  );
}

const POINT_VERTEX = /* glsl */ `
attribute float aSize;
attribute float aIce;
attribute float aAlpha;
uniform float uScale;
varying float vIce;
varying float vAlpha;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = aSize * uScale / -mv.z;
  vIce = aIce;
  vAlpha = aAlpha;
}`;

const POINT_FRAGMENT = /* glsl */ `
uniform vec3 uFlow;
uniform vec3 uIce;
varying float vIce;
varying float vAlpha;
${READING_GLSL}
void main() {
  float d = length(gl_PointCoord - 0.5);
  float a = smoothstep(0.5, 0.05, d) * vAlpha * reading();
  if (a < 0.01) discard;
  gl_FragColor = vec4(mix(uFlow, uIce, vIce), a);
  #include <colorspace_fragment>
}`;

const HALF_WIDTH = 8.5;

function RiverPoints({ capacity, boxes }: { capacity: number; boxes: RefObject<Box[]> }) {
  const river = useMemo(() => new River(capacity), [capacity]);
  const buffers = useMemo(() => {
    const position = new Float32Array(capacity * 3);
    const alpha = new Float32Array(capacity);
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
  }, [capacity, river]);
  const { material, uniforms } = useShader(
    () => ({
      uScale: { value: 30 },
      uFlow: { value: new THREE.Color(PALETTE.aurora) },
      uIce: { value: new THREE.Color(PALETTE.ice) },
      ...readingUniforms(),
    }),
    {
      vertexShader: POINT_VERTEX,
      fragmentShader: POINT_FRAGMENT,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    },
  );
  const buffer = useMemo(() => new THREE.Vector2(), []);
  const chillSeen = useRef(useLive.getState().chill);
  const slowUntil = useRef(0);

  useFrame((state, delta) => {
    setReading(uniforms, boxes.current, state, buffer);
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
    for (let i = 0; i < capacity; i++) {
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
    uniforms.uScale.value = 30 * state.viewport.dpr;
    attributes.position.needsUpdate = true;
    attributes.aSize.needsUpdate = true;
    attributes.aIce.needsUpdate = true;
    attributes.aAlpha.needsUpdate = true;
  });

  return <points geometry={buffers.geometry} material={material} frustumCulled={false} />;
}

const RING_VERTEX = /* glsl */ `
void main() {
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;

const RING_FRAGMENT = /* glsl */ `
uniform vec3 uColour;
uniform float uOpacity;
${READING_GLSL}
void main() {
  float a = uOpacity * reading();
  if (a < 0.005) discard;
  gl_FragColor = vec4(uColour, a);
  #include <colorspace_fragment>
}`;

/** A coral ring for each new block, at most one every 2.8 seconds (TRON makes one every 3). */
function PulseRing({ boxes }: { boxes: RefObject<Box[]> }) {
  const mesh = useRef<THREE.Mesh>(null);
  const { material, uniforms } = useShader(
    () => ({
      uColour: { value: new THREE.Color(PALETTE.coral) },
      uOpacity: { value: 0 },
      ...readingUniforms(),
    }),
    {
      vertexShader: RING_VERTEX,
      fragmentShader: RING_FRAGMENT,
      transparent: true,
      depthWrite: false,
    },
  );
  const buffer = useMemo(() => new THREE.Vector2(), []);
  const seen = useRef(useLive.getState().blockPulses);
  const started = useRef(-10);
  useFrame((state) => {
    const t = state.clock.elapsedTime;
    const pulses = useLive.getState().blockPulses;
    if (pulses - seen.current > 3) seen.current = pulses - 1;
    if (pulses > seen.current && t - started.current > 2.8) {
      seen.current += 1;
      started.current = t;
    }
    const k = (t - started.current) / 1.8;
    const on = k >= 0 && k <= 1;
    uniforms.uOpacity.value = on ? (1 - k) ** 2 * 0.75 : 0;
    if (on) setReading(uniforms, boxes.current, state, buffer);
    if (mesh.current) {
      mesh.current.visible = on;
      mesh.current.scale.setScalar(0.3 + k * 4.2);
    }
  });
  return (
    <mesh ref={mesh} position={[0, -0.7, -0.5]} visible={false} material={material}>
      <ringGeometry args={[0.97, 1, 128]} />
    </mesh>
  );
}

const CAMERA: [number, number, number][] = [
  [0, 0, 10],
  [0.6, -0.2, 9.2],
  [1.6, 0.4, 10.5],
  [-1.2, 0.6, 10],
  [0.4, 1, 11],
  [-1.8, -0.4, 10.5],
  [1.2, -0.8, 10],
  [-0.6, 1.2, 11.5],
  [1.8, 0.2, 10],
  [0, 0, 12],
];

/** The camera eases towards each scene's place: scene changes are camera moves. */
function CameraRig({ scene }: { scene: number }) {
  const target = useMemo(() => new THREE.Vector3(...(CAMERA[scene - 1] ?? [0, 0, 10])), [scene]);
  useFrame((state, delta) => {
    state.camera.position.lerp(target, 1 - Math.exp(-Math.min(delta, 0.1) * 1.6));
    state.camera.lookAt(0, -0.4, 0);
  });
  return null;
}

export function Backdrop({ scene, river }: { scene: number; river: boolean }) {
  const quality = useView((s) => s.quality);
  const still = useReducedMotion();
  const visible = usePageVisible();
  if (quality === "off" || still || !webglAvailable()) {
    return <div className="backdrop backdrop-still" aria-hidden="true" />;
  }
  return <Moving scene={scene} river={river} quality={quality} visible={visible} />;
}

function Moving({
  scene,
  river,
  quality,
  visible,
}: {
  scene: number;
  river: boolean;
  quality: "high" | "low";
  visible: boolean;
}) {
  const boxes = useReadingBoxes();
  return (
    <div className="backdrop" aria-hidden="true">
      <Canvas
        flat
        dpr={[1, DPR[quality]]}
        frameloop={visible ? "always" : "never"}
        camera={{ position: [0, 0, 10], fov: 45, near: 0.1, far: 100 }}
        gl={{ antialias: false, alpha: false, powerPreference: "high-performance" }}
      >
        <Aurora />
        {river && <RiverPoints capacity={PARTICLES[quality]} boxes={boxes} />}
        {river && <PulseRing boxes={boxes} />}
        <CameraRig scene={scene} />
        {quality === "high" && (
          <EffectComposer multisampling={0}>
            <Bloom mipmapBlur intensity={0.85} luminanceThreshold={0.2} luminanceSmoothing={0.3} />
            <Noise opacity={0.03} />
          </EffectComposer>
        )}
      </Canvas>
    </div>
  );
}
