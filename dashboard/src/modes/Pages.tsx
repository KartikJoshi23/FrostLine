// The pages: six, each at its own address and opened from the nav bar in the header (Prem, 10
// December: a dashboard, not a story told in order, and six pages rather than ten). A page shows
// one view of plan 7.3.2, or two side by side under one heading. The WebGL backdrop stays mounted
// from page to page, so its camera eases to each page's place instead of starting again.
// Keys, for a talk with a clicker (which sends Page Up and Page Down): Page Down or the right arrow
// opens the next page in the nav bar, Page Up or the left arrow the one before, Home and End the
// live page and the verdict, and 1 to 6 a page by its place in the bar. On a screen too short for
// a page, it scrolls under the header.

import { useGSAP } from "@gsap/react";
import { Outlet, useNavigate, useRouterState } from "@tanstack/react-router";
import gsap from "gsap";
import { useCallback, useEffect, useRef } from "react";
import { InSection, SceneBoundary, StandardSentence } from "../components/ui";
import { useReducedMotion } from "../lib/motion";
import { PAGES, pageAt } from "../scenes";
import type { PageDef } from "../scenes/types";
import { Backdrop } from "../webgl/Backdrop";

const OWN_KEYS = "input, textarea, select, [role=slider], [data-own-keys], [contenteditable=true]";

export function PagesLayout() {
  const path = useRouterState({ select: (s) => s.location.pathname });
  const navigate = useNavigate();
  const n = pageAt(path)?.n ?? 1;

  const go = useCallback(
    (to: number) => {
      const next = PAGES[Math.min(PAGES.length, Math.max(1, to)) - 1];
      if (next && next.n !== n) navigate({ to: next.path });
    },
    [navigate, n],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.target instanceof Element && e.target.closest(OWN_KEYS)) return;
      if (e.key === "ArrowRight" || e.key === "PageDown") {
        e.preventDefault();
        go(n + 1);
      } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
        e.preventDefault();
        go(n - 1);
      } else if (e.key === "Home") {
        go(1);
      } else if (e.key === "End") {
        go(PAGES.length);
      } else if (/^[1-9]$/.test(e.key) && Number(e.key) <= PAGES.length) {
        go(Number(e.key));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, n]);

  return (
    <>
      <Backdrop page={n} river={n === 1} />
      <Outlet />
    </>
  );
}

/** One page: its parts rise into place one after another when it opens, unless motion is
 * reduced. */
export function Page({ page }: { page: PageDef }) {
  const still = useReducedMotion();
  const layer = useRef<HTMLElement>(null);
  useGSAP(
    () => {
      const parts = layer.current?.querySelectorAll(
        ".page-head, .page-views > section, .page-foot, .page-one > section",
      );
      if (still || !parts?.length) return;
      gsap.fromTo(
        parts,
        { autoAlpha: 0, y: 16 },
        {
          autoAlpha: 1,
          y: 0,
          duration: 0.55,
          stagger: 0.08,
          ease: "power3.out",
          clearProps: "transform,opacity,visibility",
        },
      );
    },
    { dependencies: [page.n, still], scope: layer },
  );
  const [one, two] = page.scenes;
  return (
    <main ref={layer} className="page-layer">
      <div className="page-scroll">
        {two ? (
          <div className={`page-inner ${page.layout}`}>
            <header className="page-head">
              <h1 className="page-title">{page.title}</h1>
              {page.lead && <p className="page-lead">{page.lead}</p>}
            </header>
            <div className="page-views">
              <InSection.Provider value={true}>
                {page.scenes.map((def) => (
                  <SceneBoundary key={def.id} def={def} variant="story">
                    <def.Component def={def} variant="story" />
                  </SceneBoundary>
                ))}
              </InSection.Provider>
            </div>
            {page.scenes.some((s) => s.results) && (
              <footer className="page-foot">
                <StandardSentence />
              </footer>
            )}
          </div>
        ) : (
          <div className="page-inner page-one">
            <SceneBoundary def={one} variant="story">
              <one.Component def={one} variant="story" />
            </SceneBoundary>
          </div>
        )}
      </div>
    </main>
  );
}
