// The system health panel of console mode (plan 7.3.2): the live feed and its TronGrid calls today
// from the live service's health messages; the analysis lock, the kept model, the data checks and
// the last BigQuery run from the read-only API (7.1, P9).

import { Activity, CircleCheck, CircleDashed, CircleX } from "lucide-react";
import type { ReactNode } from "react";
import { useHealth } from "../data/results";
import { fmtInt, utcTime } from "../lib/format";
import { useLive } from "../store/live";
import { feedOf } from "./StatusBar";

const OFF = "Not connected: the read-only API (P9) is not answering.";

const short = (sha: string) => `${sha.slice(0, 12)}…`;

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="contents">
      <dt className="text-mist">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Off() {
  return (
    <span className="flex items-start gap-1.5 text-mist">
      <CircleDashed aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
      {OFF}
    </span>
  );
}

export function SystemHealth() {
  const health = useLive((s) => s.health);
  const connected = useLive((s) => s.connected);
  const badge = useLive((s) => s.badge);
  const lastBlock = useLive((s) => s.lastBlock);
  const api = useHealth();
  const feed = feedOf(connected, badge, health?.mode);
  // The live service's own count while it sends one; otherwise its quota file, through the API.
  const fromFeed = health?.calls_today !== undefined;
  const used = fromFeed ? health?.calls_today : api?.tronGridCallsToday?.used;
  const left = health?.calls_left_today;
  const cap =
    fromFeed && used !== undefined && left !== undefined
      ? used + left
      : api?.tronGridCallsToday?.cap;
  const share = used !== undefined && cap !== undefined && cap > 0 ? used / cap : 0;
  const run = api?.lastBigQueryRun;
  return (
    <section aria-labelledby="health" className="flex flex-col gap-3">
      <h2 id="health" className="flex items-center gap-2 font-display text-xl">
        <Activity aria-hidden="true" className="size-4 text-mist" /> System health
      </h2>
      <dl className="grid grid-cols-[9rem_1fr] gap-x-3 gap-y-2 text-sm">
        <Row label="Live feed">
          {feed === "recorded"
            ? badge
            : feed === "live"
              ? "Live"
              : feed === "offline"
                ? "Offline"
                : "Starting"}
        </Row>
        <Row label="TronGrid calls today">
          {used === undefined ? (
            "–"
          ) : (
            <>
              <span className="font-mono">{fmtInt(used)}</span>
              {cap !== undefined && <span className="text-mist"> of {fmtInt(cap)}</span>}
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
        </Row>
        <Row label="Last block">
          <span className="font-mono">{lastBlock ? fmtInt(lastBlock) : "–"}</span>
        </Row>
        <Row label="Last message">
          <span className="font-mono">{health ? utcTime(health.at) : "–"}</span>
        </Row>
        <Row label="Last error">{health?.error ?? "None"}</Row>
        <Row label="Analysis lock">
          {api === null ? (
            <Off />
          ) : api.lock.recorded && api.lock.sha256 ? (
            <span>
              Recorded · <span className="font-mono">{short(api.lock.sha256)}</span>
            </span>
          ) : (
            "Not recorded yet"
          )}
        </Row>
        <Row label="Kept model">
          {api === null ? (
            <Off />
          ) : api.keptModel ? (
            <span>
              {api.keptModel.name} ·{" "}
              <span className="font-mono">{short(api.keptModel.sha256)}</span>
            </span>
          ) : (
            "None yet"
          )}
        </Row>
        <Row label="Data checks">
          {api === null ? (
            <Off />
          ) : api.dataChecks.length === 0 ? (
            "No check reports on this machine"
          ) : (
            <ul className="grid gap-1">
              {api.dataChecks.map((c) => (
                <li key={c.name} className="flex items-start gap-1.5">
                  {c.passed ? (
                    <CircleCheck
                      aria-hidden="true"
                      className="mt-0.5 size-3.5 shrink-0 text-freeze"
                    />
                  ) : (
                    <CircleX aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-warning" />
                  )}
                  <span>
                    {c.name}: {c.passed ? "passed" : `not passed (${c.failed.join(", ")})`}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Row>
        <Row label="Last BigQuery run">
          {api === null ? (
            <Off />
          ) : run ? (
            <span>
              {run.utc ?? "time not logged"}
              {run.purpose ? ` · ${run.purpose}` : ""}
              {run.bytesBilled === null ? "" : ` · ${(run.bytesBilled / 1e9).toFixed(1)} GB billed`}
            </span>
          ) : (
            "None logged"
          )}
        </Row>
      </dl>
    </section>
  );
}
