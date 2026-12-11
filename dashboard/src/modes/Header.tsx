// The header on every page (PK8, 10 December): one bar of frosted glass that floats over the
// backdrop. On the left the name; in the middle the nav bar, every page by name and the console,
// so a talk opens the pages it has time for, in any order, in one click each, and a lit pill
// glides to the page on screen; on the right the state of the live feed. A recording always shows
// its badge and is never shown as live (7.2, 10.1). The graphics quality switch went on 10
// December (Prem): the dashboard draws one way, tuned to hold the frame rate (7.3.6).

import { Link, useRouterState } from "@tanstack/react-router";
import { Clock, History, LayoutGrid, WifiOff } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef } from "react";
import { useReducedMotion } from "../lib/motion";
import { PAGES } from "../scenes";
import { useLive } from "../store/live";

type Feed = "live" | "recorded" | "offline" | "starting";

export function feedOf(connected: boolean, badge: string | null, mode: string | undefined): Feed {
  if (badge) return "recorded";
  if (!connected) return "offline";
  return mode === "live" ? "live" : "starting";
}

/** A snowflake over the warning line: the frost line. Ice means freezes and amber our warnings,
 * as everywhere on the dashboard (7.3.3). */
function Mark() {
  return (
    <svg viewBox="0 0 32 32" className="brand-mark" aria-hidden="true">
      <defs>
        <linearGradient id="brand-tile" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="rgb(165 236 254 / 0.28)" />
          <stop offset="1" stopColor="rgb(177 147 255 / 0.12)" />
        </linearGradient>
      </defs>
      <rect x="0.5" y="0.5" width="31" height="31" rx="9" className="brand-tile" />
      <g className="text-freeze" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
        <path d="M16 6.5v13M10.37 9.75l11.26 6.5M21.63 9.75l-11.26 6.5" />
        <path d="M14.4 7.6 16 9l1.6-1.4M14.4 18.4 16 17l1.6 1.4" />
      </g>
      <path d="M8.5 24.5h15" stroke="var(--color-warning)" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

/** Whether the feed is live, starting or offline; a recording shows its badge instead. */
function FeedState() {
  const badge = useLive((s) => s.badge);
  const connected = useLive((s) => s.connected);
  const mode = useLive((s) => s.health?.mode);
  const feed = feedOf(connected, badge, mode);
  if (badge) {
    return (
      <span className="badge-recorded" role="status">
        <History aria-hidden="true" className="size-3.5" />
        {badge}
      </span>
    );
  }
  if (feed === "live") {
    return (
      <span className="feed-pill is-live" role="status">
        <span className="live-dot" aria-hidden="true" />
        Live
      </span>
    );
  }
  const Icon = feed === "offline" ? WifiOff : Clock;
  return (
    <span className="feed-pill" role="status">
      <Icon aria-hidden="true" className="size-3.5" />
      {feed === "offline" ? "Live feed offline" : "Starting"}
    </span>
  );
}

/** The lit pill behind the page on screen; it glides from page to page unless motion is reduced. */
function Pill() {
  const still = useReducedMotion();
  return (
    <motion.span
      layoutId={still ? undefined : "nav-pill"}
      className="nav-pill"
      aria-hidden="true"
      transition={{ type: "spring", stiffness: 480, damping: 38 }}
    />
  );
}

function NavBar() {
  const path = useRouterState({ select: (s) => s.location.pathname });
  const row = useRef<HTMLUListElement>(null);

  // On a screen too narrow for the whole bar, it scrolls sideways: keep the page on screen in the
  // middle of what shows. On a laptop's width and wider there is nothing to scroll.
  useEffect(() => {
    const ul = row.current;
    const on = ul?.querySelector<HTMLElement>(`a[href="${path}"]`);
    if (!ul || !on || ul.scrollWidth <= ul.clientWidth) return;
    ul.scrollLeft = on.offsetLeft - (ul.clientWidth - on.offsetWidth) / 2;
  }, [path]);

  return (
    <nav className="app-nav" aria-label="Pages">
      <ul ref={row} className="nav-row">
        {PAGES.map((p) => {
          const on = p.path === path;
          const Icon = p.icon;
          return (
            <li key={p.n}>
              <Link
                to={p.path}
                className="nav-tab"
                activeProps={{}}
                activeOptions={{ exact: true, includeSearch: false }}
                aria-current={on ? "page" : undefined}
                title={`${p.title} · key ${p.n}`}
              >
                {on && <Pill />}
                <Icon aria-hidden="true" className="nav-icon" />
                {p.name}
              </Link>
            </li>
          );
        })}
      </ul>
      <span className="nav-split" aria-hidden="true" />
      <Link
        to="/console"
        className="nav-tab nav-console"
        activeProps={{}}
        aria-current={path === "/console" ? "page" : undefined}
        title="Every panel in one grid, with the system health"
      >
        {path === "/console" && <Pill />}
        <LayoutGrid aria-hidden="true" className="nav-icon" />
        Console
      </Link>
    </nav>
  );
}

export function Header() {
  return (
    <header className="app-header">
      <div className="dock" data-frost="">
        <Link to="/" className="brand" activeProps={{}}>
          <Mark />
          <span className="brand-name">FrostLine</span>
          <span className="brand-tag">USDT freezes on TRON</span>
        </Link>
        <NavBar />
        <div className="dock-end">
          <FeedState />
        </div>
      </div>
    </header>
  );
}
