// The system health panel of console mode (plan 7.3.2), in two groups. The live service: the feed,
// its TronGrid calls today, the last block, message and error, from the live service's health
// messages. The study: the analysis lock, the kept model, the data checks and the last BigQuery
// run, from the read-only API (7.1, P9). Every row says its state in words; a state also has an
// icon, so no state rests on colour alone (7.3.3).

import { Activity, CircleAlert, CircleCheck, CircleDashed } from "lucide-react";
import type { ReactNode } from "react";
import { useHealth } from "../data/results";
import { fmt1, fmtInt, fmtWhen, shortSha, utcTime } from "../lib/format";
import { useLive } from "../store/live";
import { feedOf } from "./StatusBar";

type Tone = "ok" | "wait" | "bad";

const MARK = {
  ok: { Icon: CircleCheck, className: "text-freeze" },
  wait: { Icon: CircleDashed, className: "text-mist" },
  bad: { Icon: CircleAlert, className: "text-warning" },
} as const;

/** A state in words after an icon: done (ok), not there yet (wait) or a problem (bad). */
function State({ tone, children }: { tone: Tone; children: ReactNode }) {
  const { Icon, className } = MARK[tone];
  return (
    <span className="flex items-start gap-1.5">
      <Icon aria-hidden="true" className={`mt-0.5 size-3.5 shrink-0 ${className}`} />
      <span className={tone === "wait" ? "text-mist" : undefined}>{children}</span>
    </span>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="contents">
      <dt className="text-mist">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <h3 className="kicker">{title}</h3>
      <dl className="grid grid-cols-[9rem_minmax(0,1fr)] gap-x-3 gap-y-2 text-sm">{children}</dl>
    </div>
  );
}

function LiveService() {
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
  const share = used !== undefined && cap !== undefined && cap > 0 ? Math.min(1, used / cap) : 0;
  return (
    <Group title="Live service">
      <Row label="Live feed">
        {feed === "live" ? (
          <State tone="ok">Live</State>
        ) : feed === "recorded" ? (
          <State tone="wait">{badge}</State>
        ) : feed === "offline" ? (
          <State tone="bad">Offline: the live service is not answering</State>
        ) : (
          <State tone="wait">Starting</State>
        )}
      </Row>
      <Row label="TronGrid calls today">
        {used === undefined ? (
          <State tone="wait">Not counted yet</State>
        ) : (
          <>
            <span className="font-mono">{fmtInt(used)}</span>
            {cap !== undefined && <span className="text-mist"> of {fmtInt(cap)}</span>}
            <span className="mt-1 block h-1 overflow-hidden rounded-full bg-white/5">
              <span
                className={`block h-full rounded-full ${share >= 0.9 ? "bg-warning" : "bg-mist"}`}
                style={{ width: `${share * 100}%` }}
              />
            </span>
            {health?.paused_for_quota && (
              <span className="mt-1 block text-xs">
                <State tone="bad">Paused for the quota until 00:00 UTC</State>
              </span>
            )}
          </>
        )}
      </Row>
      <Row label="Last block">
        {lastBlock ? (
          <span className="font-mono">{fmtInt(lastBlock)}</span>
        ) : (
          <State tone="wait">No block yet</State>
        )}
      </Row>
      <Row label="Last message">
        {health ? (
          <span className="font-mono">{utcTime(health.at)}</span>
        ) : (
          <State tone="wait">No message yet</State>
        )}
      </Row>
      <Row label="Last error">
        {!health ? (
          <State tone="wait">No message yet</State>
        ) : health.error ? (
          <State tone="bad">{health.error}</State>
        ) : (
          <State tone="ok">None</State>
        )}
      </Row>
    </Group>
  );
}

function Study() {
  const api = useHealth();
  if (api === null) {
    return (
      <Group title="Study">
        <Row label="Read-only API">
          <State tone="bad">Not answering: the study's rows appear once it does (P9)</State>
        </Row>
      </Group>
    );
  }
  const run = api.lastBigQueryRun;
  return (
    <Group title="Study">
      <Row label="Analysis lock">
        {api.lock.recorded && api.lock.sha256 ? (
          <State tone="ok">
            Recorded · <span className="font-mono">{shortSha(api.lock.sha256)}</span>
          </State>
        ) : (
          <State tone="wait">Not recorded yet</State>
        )}
      </Row>
      <Row label="Kept model">
        {api.keptModel ? (
          <State tone="ok">
            {api.keptModel.name} ·{" "}
            <span className="font-mono">{shortSha(api.keptModel.sha256)}</span>
          </State>
        ) : (
          <State tone="wait">None yet</State>
        )}
      </Row>
      <Row label="Data checks">
        {api.dataChecks.length === 0 ? (
          <State tone="wait">No check reports on this machine</State>
        ) : (
          <ul className="grid gap-1">
            {api.dataChecks.map((c) => (
              <li key={c.name}>
                <State tone={c.passed ? "ok" : "bad"}>
                  {c.name}: {c.passed ? "passed" : `not passed (${c.failed.join(", ")})`}
                </State>
              </li>
            ))}
          </ul>
        )}
      </Row>
      <Row label="Last BigQuery run">
        {run ? (
          <span>
            {run.utc ? fmtWhen(run.utc) : "Time not logged"}
            {run.purpose ? ` · ${run.purpose}` : ""}
            {run.bytesBilled === null ? "" : ` · ${fmt1(run.bytesBilled / 1e9)} GB billed`}
          </span>
        ) : (
          <State tone="wait">None logged on this machine</State>
        )}
      </Row>
    </Group>
  );
}

export function SystemHealth() {
  return (
    <section aria-labelledby="health" className="flex flex-col gap-4">
      <h2 id="health" className="flex items-center gap-2 font-display text-xl">
        <Activity aria-hidden="true" className="size-4 text-mist" /> System health
      </h2>
      <LiveService />
      <Study />
    </section>
  );
}
