// The pages: six, each at its own address and opened from the nav bar in the header (Prem, 10
// December: a dashboard, not a story told in order, and six pages rather than ten). A page shows
// one view of plan 7.3.2, or two side by side under one heading. The WebGL backdrop stays mounted
// from page to page, so its camera eases to each page's place instead of starting again.
// Keys, for a talk with a clicker (which sends Page Up and Page Down): Page Down or the right arrow
// opens the next page in the nav bar, Page Up or the left arrow the one before, Home and End the
// live page and the verdict, and 1 to 6 a page by its place in the bar. On a screen too short for
// a page, it scrolls under the header.

import { useGSAP } from "@gsap/react";
import { useNavigate, useRouterState } from "@tanstack/react-router";
import gsap from "gsap";
import { useCallback, useDeferredValue, useEffect, useMemo, useRef } from "react";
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

  // The new page is drawn in the background, a few milliseconds at a time, while the old one stays
  // on screen and the backdrop keeps moving; the nav bar and the camera answer the key at once.
  // Drawn in the key's own event, a page held the screen still for up to 130 ms (11 December).
  // The same element until the shown page changes, so the key's own render skips the old page.
  const shown = useDeferredValue(n);
  const view = useMemo(() => {
    const page = PAGES[shown - 1] ?? (PAGES[0] as PageDef);
    return <Page key={page.n} page={page} />;
  }, [shown]);
  return (
    <>
      <Backdrop page={n} river={shown === 1} />
      {view}
    </>
  );
}

/** One page: its parts rise into place one after another when it opens, unless motion is
 * reduced. */
export function Page({ page }: { page: PageDef }) {
  const still = useReducedMotion();
  const layer = useRef<HTMLElement>(null);
  // The browser's tab and history name the page on screen.
  useEffect(() => {
    document.title = `${page.name} · FrostLine`;
  }, [page.name]);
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
