// The bar on top of both modes: the mode switch, whether the feed is live or recorded, and the
// graphics quality. A recording always shows its badge and is never shown as live (7.2, 10.1).

import { Link } from "@tanstack/react-router";
import { Clock, History, Radio, WifiOff } from "lucide-react";
import { ToggleGroup } from "radix-ui";
import { useEffect } from "react";
import { useLive } from "../store/live";
import { QUALITIES, type Quality, useView } from "../store/view";

type Feed = "live" | "recorded" | "offline" | "starting";

export function feedOf(connected: boolean, badge: string | null, mode: string | undefined): Feed {
  if (badge) return "recorded";
  if (!connected) return "offline";
  return mode === "live" ? "live" : "starting";
}

const FEED = {
  live: { icon: Radio, word: "Live", tone: "text-flow" },
  recorded: { icon: History, word: "Recorded", tone: "text-mist" },
  offline: { icon: WifiOff, word: "Live feed offline", tone: "text-mist" },
  starting: { icon: Clock, word: "Starting", tone: "text-mist" },
} as const;

export function StatusBar() {
  const badge = useLive((s) => s.badge);
  const connected = useLive((s) => s.connected);
  const mode = useLive((s) => s.health?.mode);
  const quality = useView((s) => s.quality);
  const setQuality = useView((s) => s.setQuality);
  const feed = FEED[feedOf(connected, badge, mode)];
  const Icon = feed.icon;
  // The page's styles read the quality too: only "high" blurs the glass (styles.css, PK2).
  useEffect(() => {
    document.documentElement.dataset.quality = quality;
  }, [quality]);
  return (
    <header className="statusbar">
      <Link to="/" search={{ scene: 1 }} className="font-display text-lg tracking-tight text-snow">
        FrostLine
      </Link>
      <nav aria-label="Mode" className="flex gap-1">
        <Link
          to="/"
          search={{ scene: 1 }}
          className="chip"
          activeProps={{ className: "is-on" }}
          activeOptions={{ includeSearch: false }}
        >
          Story
        </Link>
        <Link to="/console" className="chip" activeProps={{ className: "is-on" }}>
          Console
        </Link>
      </nav>
      <div className="ml-auto flex items-center gap-3">
        {badge && (
          <span className="badge-recorded" role="status">
            <History aria-hidden="true" className="size-3.5" />
            {badge}
          </span>
        )}
        <span className={`flex items-center gap-1.5 text-xs ${feed.tone}`} role="status">
          <Icon aria-hidden="true" className="size-3.5" />
          {feed.word}
        </span>
        <ToggleGroup.Root
          type="single"
          value={quality}
          onValueChange={(v) => {
            if (v) setQuality(v as Quality);
          }}
          aria-label="Graphics quality"
          className="flex gap-1"
          data-own-keys=""
        >
          {QUALITIES.map((q) => (
            <ToggleGroup.Item key={q} value={q} className="chip text-xs">
              {q === "off" ? "No WebGL" : q === "high" ? "High" : "Low"}
            </ToggleGroup.Item>
          ))}
        </ToggleGroup.Root>
      </div>
    </header>
  );
}
