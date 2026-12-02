// The system health panel of console mode (plan 7.3.2): the live feed and its TronGrid calls today
// from the live service's health messages; data checks, fingerprints and the last BigQuery run come
// from the read-only API (7.1, P9), which is not built yet, and the panel says so.

import { Activity, CircleDashed } from "lucide-react";
import { fmtInt, utcTime } from "../lib/format";
import { useLive } from "../store/live";
import { feedOf } from "./StatusBar";

const NOT_YET = "Not connected: the read-only API (P9) that serves it is not built yet.";

export function SystemHealth() {
  const health = useLive((s) => s.health);
  const connected = useLive((s) => s.connected);
  const badge = useLive((s) => s.badge);
  const lastBlock = useLive((s) => s.lastBlock);
  const feed = feedOf(connected, badge, health?.mode);
  const used = health?.calls_today;
  const left = health?.calls_left_today;
  const share =
    used !== undefined && left !== undefined && used + left > 0 ? used / (used + left) : 0;
  const rows: [string, string][] = [
    ["Data checks", NOT_YET],
    ["Model and lock fingerprints", NOT_YET],
    ["Last BigQuery run", NOT_YET],
  ];
  return (
    <section aria-labelledby="health" className="flex flex-col gap-3">
      <h2 id="health" className="flex items-center gap-2 font-display text-xl">
        <Activity aria-hidden="true" className="size-4 text-mist" /> System health
      </h2>
      <dl className="grid grid-cols-[9rem_1fr] gap-x-3 gap-y-2 text-sm">
        <dt className="text-mist">Live feed</dt>
        <dd>
          {feed === "recorded"
            ? badge
            : feed === "live"
              ? "Live"
              : feed === "offline"
                ? "Offline"
                : "Starting"}
        </dd>
        <dt className="text-mist">TronGrid calls today</dt>
        <dd>
          {used === undefined ? (
            "–"
          ) : (
            <>
              <span className="font-mono">{fmtInt(used)}</span>
              {left !== undefined && <span className="text-mist"> of {fmtInt(used + left)}</span>}
              <span className="mt-1 block h-1 overflow-hidden rounded-full bg-white/5">
                <span
                  className="block h-full rounded-full bg-mist"
                  style={{ width: `${share * 100}%` }}
                />
              </span>
              {health?.paused_for_quota && (
                <span className="text-xs text-mist">Paused for the quota until 00:00 UTC</span>
              )}
            </>
          )}
        </dd>
        <dt className="text-mist">Last block</dt>
        <dd className="font-mono">{lastBlock ? fmtInt(lastBlock) : "–"}</dd>
        <dt className="text-mist">Last message</dt>
        <dd className="font-mono">{health ? utcTime(health.at) : "–"}</dd>
        <dt className="text-mist">Last error</dt>
        <dd>{health?.error ?? "None"}</dd>
        {rows.map(([label, text]) => (
          <div key={label} className="contents">
            <dt className="text-mist">{label}</dt>
            <dd className="flex items-start gap-1.5 text-mist">
              <CircleDashed aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
              {text}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
