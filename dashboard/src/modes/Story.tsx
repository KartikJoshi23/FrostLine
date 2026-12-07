// Story mode (plan 7.3.1): full-screen scenes in order, moved with the arrow keys or a clicker
// (which sends Page Up and Page Down), with a camera move between scenes. The scene is in the
// address bar (?scene=3), so a link opens the right one.

import { useGSAP } from "@gsap/react";
import { getRouteApi, useNavigate } from "@tanstack/react-router";
import gsap from "gsap";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useEffect, useRef } from "react";
import { SceneBoundary } from "../components/ui";
import { useReducedMotion } from "../lib/motion";
import { SCENES } from "../scenes";
import { Backdrop } from "../webgl/Backdrop";

const route = getRouteApi("/");

const OWN_KEYS = "input, textarea, select, [role=slider], [data-own-keys], [contenteditable=true]";

export function Story() {
  const { scene } = route.useSearch();
  const navigate = useNavigate();
  const still = useReducedMotion();
  const layer = useRef<HTMLElement>(null);
  const previous = useRef(scene);

  const go = useCallback(
    (n: number) => {
      const next = Math.min(SCENES.length, Math.max(1, n));
      if (next !== scene) navigate({ to: "/", search: { scene: next } });
    },
    [navigate, scene],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.target instanceof Element && e.target.closest(OWN_KEYS)) return;
      if (e.key === "ArrowRight" || e.key === "PageDown") {
        e.preventDefault();
        go(scene + 1);
      } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
        e.preventDefault();
        go(scene - 1);
      } else if (e.key === "Home") {
        go(1);
      } else if (e.key === "End") {
        go(SCENES.length);
      } else if (/^[0-9]$/.test(e.key)) {
        go(e.key === "0" ? 10 : Number(e.key));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, scene]);

  useGSAP(
    () => {
      const direction = Math.sign(scene - previous.current) || 1;
      previous.current = scene;
      if (still || !layer.current) return;
      gsap.fromTo(
        layer.current,
        { autoAlpha: 0, x: direction * 90, scale: 1.035, filter: "blur(10px)" },
        {
          autoAlpha: 1,
          x: 0,
          scale: 1,
          filter: "blur(0px)",
          duration: 0.9,
          ease: "power3.out",
          clearProps: "filter,transform,opacity,visibility",
        },
      );
    },
    { dependencies: [scene, still] },
  );

  const def = SCENES[scene - 1] ?? SCENES[0];
  if (!def) return null;
  return (
    <>
      <Backdrop scene={scene} river={scene <= 2} />
      <main ref={layer} key={def.id} className="story-layer">
        <SceneBoundary def={def} variant="story">
          <def.Component def={def} variant="story" />
        </SceneBoundary>
      </main>
      <nav className="story-nav" aria-label="Scenes">
        <button
          type="button"
          className="chip"
          onClick={() => go(scene - 1)}
          disabled={scene === 1}
          aria-label="Previous scene"
        >
          <ChevronLeft aria-hidden="true" className="size-4" />
        </button>
        <ol className="flex items-center gap-2">
          {SCENES.map((s) => (
            <li key={s.id}>
              <button
                type="button"
                className={`story-dot ${s.id === scene ? "is-on" : ""}`}
                onClick={() => go(s.id)}
                aria-label={`Scene ${s.id}: ${s.title}`}
                aria-current={s.id === scene ? "step" : undefined}
              />
            </li>
          ))}
        </ol>
        <button
          type="button"
          className="chip"
          onClick={() => go(scene + 1)}
          disabled={scene === SCENES.length}
          aria-label="Next scene"
        >
          <ChevronRight aria-hidden="true" className="size-4" />
        </button>
      </nav>
    </>
  );
}
