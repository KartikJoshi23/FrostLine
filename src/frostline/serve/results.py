"""P9: the result store, read into the shapes the dashboard draws (plan 7.1, 7.3.4).

The result store is what earlier steps already wrote, and nothing else: the aggregate reports in
reports/ (P5 to P8), the public trial files in trial/ (P12), counts from the private trial store,
the data checks, the query log and the live service's quota file. Every answer says whether a
result is ready; until the Test has run after the analysis lock, the results are not, and the
dashboard shows its sample data with the label "Sample data — not results".

Only reports of the Test months count as results ("*_test" keys, and reports/p5_test.json), with
the held-out check (reports/p5_heldout.json), which scores the days from 1 November to the lock
once, after it. Tune reports are development work and are never shown as results. A wallet
appears only where Tether froze it: in reveals, and as the centre of the evidence graph.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl

from frostline import kg
from frostline.config import DATA, FINAL, INTERIM, RAW, ROOT
from frostline.features import build
from frostline.qa import pack
from frostline.qa.never_frozen import ADDRESS
from frostline.qa.wording import banned_words
from frostline.trial import lists
from frostline.trial.judge import kind_of_lists

MOMENTS = ("90d", "60d", "30d", "14d", "7d", "3d", "1d", "1h")
LABEL = {
    "90d": "90 days",
    "60d": "60 days",
    "30d": "30 days",
    "14d": "14 days",
    "7d": "7 days",
    "3d": "3 days",
    "1d": "1 day",
    "1h": "1 hour",
}
VERSIONS = ("Full", "Clean", "Owner-only")
BUDGETS = ("fees only", "10 USDT", "100 USDT", "1,000 USDT", "10,000 USDT")
CHECK_NAMES = ("Real", "Better", "Useful", "Strong")
HONEST_VIEWS = ("100", "500", "1000")  # warnings a month, as the Test step names its views
EVIDENCE_DAYS = 180
EVIDENCE_NEIGHBOURS = 40


@dataclass(frozen=True)
class Paths:
    reports: Path = ROOT / "reports"
    trial_public: Path = lists.PUBLIC
    trial_store: Path = lists.STORE
    registry: Path = INTERIM / "registry" / "wallets.parquet"
    edges_base: Path = kg.OUT / "edges.parquet"
    edges_transfer: Path = kg.TRANSFER_EDGES
    quota: Path = DATA / "live" / "quota.json"
    queries: Path = RAW / "bigquery" / "queries.jsonl"
    data_checks: dict[str, Path] = field(
        default_factory=lambda: {
            "Leakage checks L1 to L14 (P4)": INTERIM / "features" / "p4_leakage.json",
            "Quality checks of the main pull (P3)": INTERIM / "bigquery" / "p3_quality.json",
        }
    )
    lock: Path = build.LOCK
    progress: Path = build.PROGRESS
    dist: Path = ROOT / "dashboard" / "dist"
    time_machine: Path = FINAL / "p5_time_machine.json"  # written by p5 test; kept out of git
    notes: Path = DATA / "notes"  # the AI helpers' notes (P9, plan 3.8); kept out of git


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _interval(x: Any) -> dict | None:
    """A bootstrap summary ({value, low, high}) or a bare number, as {mid, lo, hi}."""
    if isinstance(x, dict) and x.get("value") is not None:
        return {"mid": float(x["value"]), "lo": x.get("low"), "hi": x.get("high")}
    if isinstance(x, (int, float)) and not (isinstance(x, float) and math.isnan(x)):
        return {"mid": float(x), "lo": None, "hi": None}
    return None


def _answer(data: Any, source: str | None) -> dict:
    return {"ready": data is not None, "source": source if data is not None else None, "data": data}


# --- results of the Test months -----------------------------------------------------------------


def p5_test(paths: Paths) -> dict | None:
    return _read(paths.reports / "p5_test.json")


def lead_times(paths: Paths) -> dict:
    """AUROC against Set B at the eight moments, with check 1's intervals (plan 6.7), and the
    checklist's on the same matched sets (rq2_checklist_by_moment)."""
    r = p5_test(paths)
    real = (r or {}).get("check_1_real_by_moment") or {}
    checklist = (r or {}).get("rq2_checklist_by_moment") or {}
    rows = [
        {
            "moment": m,
            "label": LABEL[m],
            "model": _interval((real.get(m) or {}).get("auroc")),
            "single": _interval((real.get(m) or {}).get("auroc_single_number")),
            "checklist": _interval((checklist.get(m) or {}).get("auroc")),
        }
        for m in MOMENTS
    ]
    ready = any(row["model"] for row in rows)
    return _answer(rows if ready else None, "reports/p5_test.json, check 1 by moment")


def honest_counts(paths: Paths) -> dict:
    """Right, early and wrong warnings per 1,000, with their 95% bands, at the lines for 100, 500
    and 1,000 warnings a month (the Test step's honest_count). A view whose line was not set on
    Tune is left out. A Test report written before the honest count existed gives right and wrong
    per 1,000 at the main line only, without bands."""
    r = p5_test(paths) or {}
    views = {
        k: {name: _interval(v.get(name)) for name in ("right", "early", "wrong")}
        for k, v in (r.get("honest_count") or {}).items()
        if k in HONEST_VIEWS and isinstance(v, dict)
    }
    if views:
        return _answer(views, "reports/p5_test.json, the honest count of the Test replay")
    rep = r.get("test_replay") or {}
    right = rep.get("right_per_1000")
    if right is None:
        return _answer(None, None)
    data = {
        "1000": {
            "right": {"mid": float(right), "lo": None, "hi": None},
            "early": None,
            "wrong": {"mid": 1000.0 - float(right), "lo": None, "hi": None},
        }
    }
    return _answer(data, "reports/p5_test.json, the Test replay")


def sets(paths: Paths) -> dict:
    r = p5_test(paths) or {}
    kept = (r.get("kept_model") or {}).get("name")
    a = (((r.get("test_by_moment") or {}).get(kept) or {}).get("7d") or {}).get("auroc")
    b = ((r.get("check_1_real_by_moment") or {}).get("7d") or {}).get("auroc")
    rows = [
        {"key": "A", "name": "Set A: population", "auroc": _interval(a)},
        {"key": "B", "name": "Set B: look-alike", "auroc": _interval(b)},
    ]
    ready = any(row["auroc"] for row in rows)
    return _answer(rows if ready else None, "reports/p5_test.json, AUROC at 7 days")


def verdict(paths: Paths) -> dict:
    r = p5_test(paths)
    if not r or not r.get("verdict"):
        return _answer(None, None)
    seven = (r.get("check_1_real_by_moment") or {}).get("7d") or {}
    passed = [
        seven.get("passed"),
        (r.get("check_2_better") or {}).get("passed"),
        (r.get("check_3_useful") or {}).get("passed"),
        ((r.get("check_4_strong") or {}).get("result") or {}).get("passed"),
    ]
    v = r["verdict"]
    data = {
        "checks": [
            {"n": i + 1, "name": CHECK_NAMES[i], "passed": None if p is None else bool(p)}
            for i, p in enumerate(passed)
        ],
        "sentence": v.get("verdict"),
        "failed": list(v.get("failed") or []),
        "note": v.get("note"),
    }
    return _answer(data, "reports/p5_test.json, the four checks and the verdict")


def type_grid(paths: Paths) -> dict:
    grid = (((_read(paths.reports / "p6_freeze_types.json") or {}).get("grid_test") or {})
            .get("origin") or {}).get("grid") or {}  # fmt: skip
    types = sorted(t for t in grid if t != "all")
    if not types:
        return _answer(None, None)
    rows = [[(grid[a].get("test") or {}).get(b) for b in types] for a in types]
    if all(v is None for row in rows for v in row):
        return _answer(None, None)
    return _answer({"types": types, "grid": rows}, "reports/p6_freeze_types.json, grid_test")


def star_map(paths: Paths) -> dict:
    points = (((_read(paths.reports / "p8_clusters.json") or {}).get("test") or {})
              .get("map") or {}).get("points") or []  # fmt: skip
    if not points:
        return _answer(None, None)
    xs, ys = [p["x"] for p in points], [p["y"] for p in points]

    def scale(v: float, lo: float, hi: float) -> float:
        return 0.5 if hi == lo else (v - lo) / (hi - lo)

    data = [
        {
            "id": f"p{i}",
            "type": p.get("type"),
            "x": scale(p["x"], min(xs), max(xs)),
            "y": scale(p["y"], min(ys), max(ys)),
        }
        for i, p in enumerate(points)
    ]
    return _answer(data, "reports/p8_clusters.json, the Test map")


def framing(paths: Paths) -> dict:
    r = (_read(paths.reports / "p7_cost_to_frame.json") or {}).get("cost_to_frame_test")
    if not r:
        return _answer(None, None)
    shares = r.get("framed_share") or {}
    costs = r.get("median_cost_usdt") or {}
    traces = (r.get("meter") or {}).get("median_score") or {}
    lines = {v: ((r.get("versions") or {}).get(v) or {}).get("line") for v in VERSIONS}
    data = {
        "framed": {
            v: [((shares.get(v) or {}).get("any family") or {}).get(b) for b in BUDGETS]
            for v in VERSIONS
        },
        "medianCost": {
            v: c if isinstance(c := (costs.get(v) or {}).get("any family"), (int, float)) else None
            for v in VERSIONS
        },
        # Scene 7's meter: each version's median score after 0 to 8 planted payments (P7).
        "meter": (
            {v: [float(s) for s in traces[v]] for v in VERSIONS}
            if all(_numbers(traces.get(v)) for v in VERSIONS)
            else None
        ),
        "lines": (
            {v: float(lines[v]) for v in VERSIONS}
            if all(isinstance(lines[v], (int, float)) for v in VERSIONS)
            else None
        ),
    }
    return _answer(data, "reports/p7_cost_to_frame.json, cost_to_frame_test")


def _numbers(x: Any) -> bool:
    """A non-empty list of numbers, none of them missing."""
    return (
        isinstance(x, list)
        and bool(x)
        and all(isinstance(s, (int, float)) and not math.isnan(s) for s in x)
    )


def replay_strip(paths: Paths) -> dict:
    """Scene 4's time machine: already-frozen wallets on each day before their vote, beside their
    Set B wallets, anonymous (replay.time_machine). It is kept with the data, not in git."""
    strip = _read(paths.time_machine)
    if not strip or not strip.get("points"):
        return _answer(None, None)
    data = {k: strip[k] for k in ("line", "days", "points")}
    return _answer(data, "data/final/p5_time_machine.json, the Test replay (kept out of git)")


def _judged(honest: Any, rep: Any) -> dict:
    """Right, early and wrong per 1,000 judged warnings with their intervals (replay.honest_count)
    and the public votes caught (replay.judge), at one line."""
    honest = honest if isinstance(honest, dict) else {}
    rep = rep if isinstance(rep, dict) else {}
    return {
        **{name: _interval(honest.get(name)) for name in ("right", "early", "wrong")},
        "warningsJudged": honest.get("warnings_judged"),
        "votes": rep.get("votes"),
        "caught": rep.get("caught"),
        "caughtEarly": rep.get("caught_early"),
    }


def _test_at(paths: Paths, line: Any) -> dict | None:
    """The Test months judged at a line: the Test step's honest count for the view with that line,
    and its replay, which runs at the kept model's line. None when the Test report is missing or
    its line is another: then nothing stands beside the held-out days."""
    r = p5_test(paths) or {}
    if not isinstance(line, (int, float)) or (r.get("kept_model") or {}).get("line") != line:
        return None
    views = (r.get("honest_count") or {}).values()
    view = next((v for v in views if isinstance(v, dict) and v.get("line") == line), None)
    return _judged(view, r.get("test_replay"))


def held_out(paths: Paths) -> dict:
    """The held-out check (plan 6.9; lock, section 11): the days from 1 November to the day before
    the lock, scored once after the lock with the locked model and line, and beside them the Test
    months at the same line. Counts only. Not ready until the check has written its report, on
    the master laptop (K3)."""
    r = _read(paths.reports / "p5_heldout.json")
    if not r:
        return _answer(None, None)
    span, still = r.get("days") or {}, r.get("open_warnings") or {}
    line = (r.get("kept_model") or {}).get("line")
    test = _test_at(paths, line)
    data = {
        "first": span.get("first"),
        "last": span.get("last"),
        "days": span.get("count"),
        "line": line,
        "censusUtc": (r.get("census") or {}).get("built_utc"),
        "scoredUtc": r.get("scored_utc"),
        "heldOut": _judged(r.get("honest_count"), r.get("replay")),
        "test": test,
        "openWarnings": still.get("weight"),
        "rightSoFar": still.get("right_so_far"),
        "pending": still.get("pending"),
    }
    source = "reports/p5_heldout.json, the held-out check"
    if test is not None:
        source += "; beside it reports/p5_test.json, the Test replay at the same line"
    return _answer(data, source)


RESULTS = {
    "lead-times": lead_times,
    "replay": replay_strip,
    "honest-counts": honest_counts,
    "sets": sets,
    "type-grid": type_grid,
    "star-map": star_map,
    "framing": framing,
    "verdict": verdict,
    "held-out": held_out,
}


# --- the trial (P12) ----------------------------------------------------------------------------


def trial(paths: Paths, now: datetime | None = None) -> dict:
    """The public facts of every live list, the days without one, the latest run's funnel (counts
    only), and the reveals.

    A day without a list is a day from the lock to 14 December that is over, an hour after its
    end included (plan 6.9: a root is pushed within an hour of sealing), and has no root. It is
    never filled in later. The report pack's Table 14 counts the days the same way (qa.pack);
    `now` is the time they are counted to, None: now."""
    summary = _read(paths.trial_public / "summary.json") or {}
    judged = {x["list_date"]: x for x in summary.get("lists", [])}
    out_lists, dates = [], []
    for root_file in sorted(paths.trial_public.glob("????-??-??/root.json")):
        rec = json.loads(root_file.read_text(encoding="utf-8"))
        if rec.get("kind") != "live":
            continue
        seal = _read(root_file.parent / "seal.json") or {}
        j = judged.get(rec["list_date"], {})
        dates.append(rec["list_date"])
        out_lists.append(
            {
                "listDate": rec["list_date"],
                "cutoff": rec["data_cutoff_utc"],
                "sealUtc": seal.get("seal_utc"),
                "root": rec["root"],
                "bitcoinBlock": seal.get("bitcoin_height"),
                "size": rec["size"],
                "daysElapsed": j.get("days_elapsed"),
                "hitsSoFar": j.get("hits_so_far"),
                "earlyHitsSoFar": j.get("early_hits_so_far"),
            }
        )
    days = pack.Sources(trial=paths.trial_public, lock=paths.lock, now=now)
    published = days.published()
    without = [d.isoformat() for d in days.list_days() if d not in published]
    funnel = None
    if dates:
        f = _read(paths.trial_store / dates[-1] / "funnel.json")
        if f:
            funnel = {
                "active": f.get("active_7d"),
                "screened": f.get("screened"),
                "scored": f.get("status_scored"),
                "aboveLine": f.get("above_line"),
            }
    reveals = []
    for path in sorted(paths.trial_public.glob("????-??-??/reveals/*.json")):
        r = json.loads(path.read_text(encoding="utf-8"))
        reveals.append(
            {
                "wallet": r["wallet"],
                "listDate": r["list_date"],
                "root": r["root"],
                "frozenUtc": r.get("frozen_utc"),
            }
        )
    return {
        # From the Test verdict itself, as the report pack's Table 14 reads it, so a summary judged
        # before the verdict, or none yet, never shows the lists as still waiting for it.
        "kind": kind_of_lists(paths.reports / "p5_test.json"),
        "label": summary.get("label", "so far"),
        "lists": out_lists,
        "daysWithoutList": without,
        "funnel": funnel,
        "reveals": reveals,
    }


# --- system health ------------------------------------------------------------------------------


def health(paths: Paths) -> dict:
    import hashlib

    recorded = build.lock_recorded(paths.lock, paths.progress)
    lock_sha = hashlib.sha256(paths.lock.read_bytes()).hexdigest() if recorded else None
    kept = ((_read(paths.reports / "p5_tune.json") or {}).get("kept_model")) or None
    checks = []
    for name, path in paths.data_checks.items():
        r = _read(path)
        if r is None:
            continue
        failed = r.get("failed") or []
        checks.append({"name": name, "passed": not failed, "failed": [str(x) for x in failed]})
    last_run = None
    if paths.queries.is_file():
        for line in paths.queries.read_text(encoding="utf-8").splitlines():
            row = json.loads(line) if line.strip() else {}
            if row.get("kind") == "run":
                last_run = {
                    "utc": row.get("utc"),
                    "purpose": row.get("purpose"),
                    "bytesBilled": row.get("bytes_billed"),
                }
    calls = None
    if paths.quota.is_file():
        from frostline.live.quota import DAILY_CAP, DailyQuota

        calls = {"used": DailyQuota(paths.quota).used(), "cap": DAILY_CAP}
    return {
        "lock": {"recorded": recorded, "sha256": lock_sha},
        "keptModel": {"name": kept["name"], "sha256": kept["file_sha256"]} if kept else None,
        "dataChecks": checks,
        "lastBigQueryRun": last_run,
        "tronGridCallsToday": calls,
    }


# --- the evidence graph (frozen wallets only) ---------------------------------------------------


def is_frozen(wallet: str, paths: Paths) -> bool:
    if not paths.registry.is_file():
        return False
    reg = pl.read_parquet(paths.registry, columns=["wallet", "first_freeze_at"])
    hit = reg.filter((pl.col("wallet") == wallet) & pl.col("first_freeze_at").is_not_null())
    return hit.height > 0


def evidence(wallet: str, paths: Paths) -> dict | None:
    """The as-of graph around one frozen wallet (plan 3.7, scene 9), or None if the wallet was
    not frozen. Neighbours are shown by role only; the days are counted from the wallet's vote."""
    if not is_frozen(wallet, paths) or not paths.edges_base.is_file():
        return None
    reg = pl.read_parquet(paths.registry).filter(pl.col("wallet") == wallet)
    s = reg["first_vote_at"][0] or reg["first_freeze_at"][0]
    edges = kg.load_edges(paths.edges_base, paths.edges_transfer)
    me = f"wallet:{wallet}"
    paid = (
        edges.filter(
            (pl.col("relation") == "paid")
            & ((pl.col("src") == me) | (pl.col("dst") == me))
            & pl.col("known_from").is_not_null()
            & (pl.col("known_from") < s)
        )
        .with_columns(
            pl.when(pl.col("src") == me).then(pl.col("dst")).otherwise(pl.col("src")).alias("other")
        )
        .group_by("other")
        .agg(pl.col("known_from").min().alias("first"))
        .with_columns(((pl.col("first") - pl.lit(s)).dt.total_seconds() / 86_400).alias("day"))
        .filter(pl.col("day") >= -EVIDENCE_DAYS)
        .sort("first", "other")
        .head(EVIDENCE_NEIGHBOURS)
    )
    frozen = dict(kg.frozen_from(edges).iter_rows())
    nodes = [
        {
            "id": "n0",
            "role": "centre",
            "label": "Frozen wallet",
            "frozenDay": 0.0,
            "x": 0.0,
            "y": 0.0,
        }
    ]
    out_edges = []
    n = max(paid.height, 1)
    for i, (other, _, day) in enumerate(paid.iter_rows(), start=1):
        address = other.removeprefix("wallet:")
        f = frozen.get(address)
        frozen_day = None if f is None else (f - s).total_seconds() / 86_400
        role = "frozen" if frozen_day is not None and frozen_day <= 0 else "counterparty"
        angle = 2 * math.pi * i / n
        radius = 0.45 + 0.1 * (i % 3) / 2
        nodes.append(
            {
                "id": f"n{i}",
                "role": role,
                "label": "Frozen counterparty" if role == "frozen" else "Counterparty",
                "frozenDay": frozen_day if role == "frozen" else None,
                "x": radius * math.cos(angle),
                "y": radius * math.sin(angle),
            }
        )
        out_edges.append({"id": f"e{i}", "source": "n0", "target": f"n{i}", "firstDay": float(day)})
    return {"nodes": nodes, "edges": out_edges, "start": float(-EVIDENCE_DAYS)}


def latest_frozen(paths: Paths) -> list[str]:
    """The wallets scene 9 may show, best first: revealed trial entries, latest freeze first, then
    the wallet Tether froze most recently in the registry. All of them were frozen."""
    revealed = []
    for path in paths.trial_public.glob("????-??-??/reveals/*.json"):
        r = json.loads(path.read_text(encoding="utf-8"))
        revealed.append((r.get("frozen_utc") or "", r["wallet"]))
    out = [w for _, w in sorted(revealed, reverse=True)]
    if paths.registry.is_file():
        reg = pl.read_parquet(paths.registry, columns=["wallet", "first_freeze_at"])
        reg = reg.filter(pl.col("first_freeze_at").is_not_null()).sort("first_freeze_at", "wallet")
        if reg.height:
            out.append(reg["wallet"][-1])
    return list(dict.fromkeys(out))


def approved_note(wallet: str, paths: Paths) -> dict | None:
    """The latest note the AI helpers wrote about this frozen wallet that a person approved (plan
    3.8, a). A note is served only while it still keeps the wording rules (10.2) and holds no
    address, whatever its file says."""
    best: dict | None = None
    for path in sorted(paths.notes.glob("*.json")) if paths.notes.is_dir() else []:
        r = _read(path) or {}
        text = r.get("note")
        if r.get("wallet") != wallet or r.get("decision") != "yes" or not isinstance(text, str):
            continue
        if banned_words(text) or ADDRESS.search(text):
            continue
        if best is None or str(r.get("written", "")) > str(best.get("written", "")):
            best = r
    if best is None:
        return None
    return {
        "text": best["note"],
        "asOf": str(best.get("as_of", "")),
        "model": str(best.get("model", "")),
        "source": "template" if best.get("source") == "template" else "model",
    }


def evidence_latest(paths: Paths) -> dict:
    """The as-of graph around one frozen wallet, chosen here so the dashboard need not send one:
    the latest revealed entry that has a graph, else the latest freeze in the registry. With it
    goes the latest approved note on that wallet, if there is one."""
    for wallet in latest_frozen(paths):
        graph = evidence(wallet, paths)
        if graph is not None:
            note = approved_note(wallet, paths)
            data = {"wallet": wallet, **graph, "note": note}
            return _answer(data, "data/interim/kg: the evidence graph")
    return _answer(None, None)


def now_utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
