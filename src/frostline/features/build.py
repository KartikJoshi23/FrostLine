"""P4: features at time t (plan 3.1, 3.2) and the run of all P4 steps.

    uv run python -m frostline.features.build

Runs after the cleaning (frostline.clean.transfers) and the transfer facts (frostline.kg
transfers). It draws the observations (frostline.controls.sets), computes the features of every
observation in both versions, gives each its status, matches Set B, writes
data/interim/features/ and runs the leakage checks L1 to L14 (frostline.features.leakage).

Every feature of an observation, a wallet at a moment t, uses only its non-zero USDT transfers in
the 180 days before t (3.1); the column definitions are in frostline.features.columns. The
"clean" version leaves out the transfers that count as planted at t (2.4).

Local-network features read the evidence graph through its one as-of rule (frostline.kg.known_at,
3.7): a counterparty counts as frozen only once its freeze was public, and a sender as a shared
funder only once it was public that it had paid a wallet frozen by then (L5, L8).

There are no data before 1 January 2024 (2.6): windows are cut to what exists, the per-day rates
divide by the days that exist, and observations with less than 180 days carry left_cut.

Outputs (never committed):
- observations.parquet: every observation, its split, group, moment, status and Set A weight;
- set_b.parquet: Set B, as pairs of a frozen observation and a Set A observation;
- features-<split>.parquet: both versions. Read Test only through read_features, which refuses
  until the analysis lock is committed, fingerprinted and recorded in progress.md (6.6, L14);
- diagnostics-<split>.parquet: zero-value, planted and lookalike counts, for D3 only (3.1);
- p4_summary.json: counts only, with Test as a total until the lock;
- p4_leakage.json: the leakage checks.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import polars as pl

from frostline import kg
from frostline.clean import transfers as clean
from frostline.config import INTERIM, ROOT, settings
from frostline.controls import sets as controls
from frostline.features.columns import FEATURES, HISTORY, VERSIONS, WINDOWS

OUT = INTERIM / "features"
REGISTRY = INTERIM / "registry" / "wallets.parquet"
LOCK = ROOT / "docs" / "analysis-lock.md"
PROGRESS = ROOT / "progress.md"
SUMMARY = "p4_summary.json"
TS = pl.Datetime("us", "UTC")
MICRO = clean.MICRO
DAY_MS, HOUR_MS, SHIFT = controls.DAY_MS, controls.HOUR_MS, controls.SHIFT
CHUNK_ROWS = 2_000_000


def local_facts(edges: pl.DataFrame) -> pl.DataFrame:
    """wallet, frozen_ms, funded_ms: the two dated facts the local-network features read."""
    frozen = kg.frozen_from(edges).select(
        "wallet", pl.col("frozen_from").dt.timestamp("ms").alias("frozen_ms")
    )
    funded = kg.funded_frozen_from(edges).select(
        "wallet", pl.col("funded_frozen_from").dt.timestamp("ms").alias("funded_ms")
    )
    return frozen.join(funded, on="wallet", how="full", coalesce=True)


def _numbered(obs: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    names = (
        obs.select("wallet")
        .unique()
        .sort("wallet")
        .with_row_index("widx")
        .with_columns(pl.col("widx").cast(pl.Int64))
    )
    o = (
        obs.select("obs_id", "wallet", pl.col("t").dt.timestamp("ms").alias("t_ms"))
        .join(names, on="wallet")
        .sort("widx", "t_ms", "obs_id")
    )
    return names, o


def _ranges(
    o: pl.DataFrame, side_widx: np.ndarray, side_ms: np.ndarray, origin: int
) -> tuple[np.ndarray, np.ndarray]:
    """For each observation, the rows of its wallet in [max(t - 180 days, data start), t)."""
    key = (side_widx << SHIFT) + (side_ms - origin)
    w = o["widx"].to_numpy().astype(np.int64)
    t = o["t_ms"].to_numpy().astype(np.int64)
    lo_ms = np.maximum(t - HISTORY * DAY_MS, origin)
    lo = np.searchsorted(key, (w << SHIFT) + (lo_ms - origin), "left")
    hi = np.searchsorted(key, (w << SHIFT) + (t - origin), "left")
    return lo, np.maximum(hi, lo)


def _gather(lo: np.ndarray, hi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    counts = hi - lo
    owner = np.repeat(np.arange(len(lo), dtype=np.int64), counts)
    offset = np.repeat(lo - (np.cumsum(counts) - counts), counts)
    return offset + np.arange(int(counts.sum()), dtype=np.int64), owner


def _chunks(counts: np.ndarray, limit: int) -> list[tuple[int, int]]:
    if len(counts) == 0:
        return [(0, 0)]
    cut = np.cumsum(counts) // max(limit, 1)
    bounds = (np.flatnonzero(np.diff(cut)) + 1).tolist()
    edges = [0, *bounds, len(counts)]
    return list(zip(edges[:-1], edges[1:], strict=True))


def _mask(version: str) -> pl.Expr:
    return pl.lit(True) if version == "full" else ~pl.col("planted")


def _ratio(num: pl.Expr, den: pl.Expr) -> pl.Expr:
    return pl.when(den > 0).then(num / den)


def _flags(rows: pl.DataFrame) -> pl.DataFrame:
    t, ts = pl.col("t_ms"), pl.col("ts_ms")
    rows = rows.with_columns(
        clean.planted_at(t).alias("planted"),
        (pl.col("amount_micro") / MICRO).alias("usdt"),
        (ts // DAY_MS).alias("day"),
        (ts // HOUR_MS).alias("hour"),
        ((pl.col("amount_micro") % (100 * MICRO)) == 0).alias("round"),
        kg.known_at(pl.col("frozen_ms"), t).alias("frozen"),
        kg.known_at(pl.col("funded_ms"), t).alias("funded"),
        *[(ts >= t - w * DAY_MS).alias(f"w{w}") for w in WINDOWS],
    ).with_columns(
        (
            pl.col("planted")
            & pl.col("lookalike_from").is_not_null()
            & (pl.col("lookalike_from") < t)
        ).alias("look")
    )
    dwell = []
    for v in VERSIONS:
        m = _mask(v)
        last_in = pl.when(pl.col("inbound") & m).then(ts).forward_fill().over("o")
        dwell.append(
            pl.when(~pl.col("inbound") & m).then((ts - last_in) / HOUR_MS).alias(f"dwell_{v}")
        )
    return rows.with_columns(dwell)


def _per_obs(rows: pl.DataFrame) -> pl.DataFrame:
    aggs = [pl.col("ts_ms").max().alias("last_ts_used"), pl.len().alias("rows_used")]
    for v in VERSIONS:
        m = _mask(v)
        for w in WINDOWS:
            inw, x = pl.col(f"w{w}"), f"_{w}d__{v}"
            m_in, m_out, m_all = pl.col("inbound") & m & inw, ~pl.col("inbound") & m & inw, m & inw
            aggs += [
                m_in.sum().alias("n_in" + x),
                m_out.sum().alias("n_out" + x),
                pl.col("usdt").filter(m_in).sum().alias("in_usdt" + x),
                pl.col("usdt").filter(m_out).sum().alias("out_usdt" + x),
                pl.col("usdt").filter(m_all).median().alias("median_usdt" + x),
                pl.col("usdt").filter(m_all).max().alias("max_usdt" + x),
                pl.col("day").filter(m_all).n_unique().alias("active_days" + x),
                (pl.col("round") & m_all).sum().alias("_round" + x),
                pl.col(f"dwell_{v}").filter(inw).median().alias("dwell_median_hours" + x),
            ]
        aggs += [
            pl.col("ts_ms").filter(m).min().alias(f"_first__{v}"),
            pl.col("ts_ms").filter(m).max().alias(f"_last__{v}"),
            pl.col("ts_ms").filter(m).diff().max().alias(f"_gap__{v}"),
        ]
    for w in WINDOWS:
        aggs += [
            (pl.col("planted") & pl.col(f"w{w}")).sum().alias(f"planted_in_{w}d"),
            (pl.col("look") & pl.col(f"w{w}")).sum().alias(f"lookalike_in_{w}d"),
        ]
    return rows.group_by("o").agg(aggs)


def _per_hour(rows: pl.DataFrame) -> pl.DataFrame:
    hourly = [
        (_mask(v) & pl.col(f"w{w}")).sum().alias(f"h_{w}_{v}") for v in VERSIONS for w in WINDOWS
    ]
    return (
        rows.group_by("o", "hour")
        .agg(hourly)
        .group_by("o")
        .agg(
            [
                pl.col(f"h_{w}_{v}").max().alias(f"max_per_hour_{w}d__{v}")
                for v in VERSIONS
                for w in WINDOWS
            ]
        )
    )


def _per_cp(rows: pl.DataFrame) -> pl.DataFrame:
    cp_aggs = [pl.col("frozen").first(), pl.col("funded").first()]
    for v in VERSIONS:
        m = _mask(v)
        for w in WINDOWS:
            inw, y = pl.col(f"w{w}"), f"{w}_{v}"
            cp_aggs += [
                (pl.col("inbound") & m & inw).any().alias(f"i_{y}"),
                (~pl.col("inbound") & m & inw).any().alias(f"o_{y}"),
                pl.col("usdt").filter(m & inw).sum().alias(f"val_{y}"),
            ]
            if w < HISTORY:
                cp_aggs.append((m & ~inw).any().alias(f"b_{y}"))
    per = rows.group_by("o", "cp").agg(cp_aggs)
    obs_aggs = []
    for v in VERSIONS:
        for w in WINDOWS:
            y, x = f"{w}_{v}", f"_{w}d__{v}"
            got, sent, val = pl.col(f"i_{y}"), pl.col(f"o_{y}"), pl.col(f"val_{y}")
            seen = got | sent
            obs_aggs += [
                got.sum().alias("senders" + x),
                sent.sum().alias("receivers" + x),
                seen.sum().alias("counterparties" + x),
                (got & sent).sum().alias("_recip" + x),
                val.max().alias("_topval" + x),
                val.sum().alias("_val" + x),
                (seen & pl.col("frozen")).sum().alias("_frozen" + x),
                (got & pl.col("funded")).sum().alias("_funded" + x),
            ]
            if w < HISTORY:
                obs_aggs.append((seen & ~pl.col(f"b_{y}")).sum().alias("_new" + x))
    return per.group_by("o").agg(obs_aggs)


def _version_columns(v: str) -> list[pl.Expr]:
    cols = [pl.col("obs_id"), pl.lit(v).alias("version")]
    for w in WINDOWS:
        x, z = f"_{w}d__{v}", f"_{w}d"
        n_in = pl.col("n_in" + x).fill_null(0)
        n_out = pl.col("n_out" + x).fill_null(0)
        n = (n_in + n_out).cast(pl.Float64)
        got = pl.col("in_usdt" + x).fill_null(0.0)
        sent = pl.col("out_usdt" + x).fill_null(0.0)
        cps = pl.col("counterparties" + x).fill_null(0)
        senders = pl.col("senders" + x).fill_null(0)
        named = {
            "in_usdt": got,
            "out_usdt": sent,
            "median_usdt": pl.col("median_usdt" + x),
            "max_usdt": pl.col("max_usdt" + x),
            "n_in": n_in,
            "n_out": n_out,
            "per_day": _ratio(n, pl.col(f"eff_{w}")),
            "active_days": pl.col("active_days" + x).fill_null(0),
            "max_per_hour": pl.col("max_per_hour" + x).fill_null(0),
            "dwell_median_hours": pl.col("dwell_median_hours" + x),
            "pass_through": _ratio(sent, got),
            "net_flow_usdt": got - sent,
            "senders": senders,
            "receivers": pl.col("receivers" + x).fill_null(0),
            "counterparties": cps,
            "top_share": _ratio(pl.col("_topval" + x), pl.col("_val" + x)),
            "new_share": _ratio(pl.col("_new" + x), cps) if w < HISTORY else None,
            "round_share": _ratio(pl.col("_round" + x), n),
            "frozen_cp_share": _ratio(pl.col("_frozen" + x), cps),
            "reciprocity": _ratio(pl.col("_recip" + x), cps),
            "shared_funder_share": _ratio(pl.col("_funded" + x), senders),
        }
        cols += [e.alias(k + z) for k, e in named.items() if e is not None]
    t, short = pl.col("t_ms"), min(WINDOWS)

    def count(w: int) -> pl.Expr:
        both = pl.col(f"n_in_{w}d__{v}").fill_null(0) + pl.col(f"n_out_{w}d__{v}").fill_null(0)
        return both.cast(pl.Float64)

    cols += [
        ((t - pl.col(f"_first__{v}")) / DAY_MS).alias("days_since_first"),
        ((t - pl.col(f"_last__{v}")) / DAY_MS).alias("days_since_last"),
        (pl.col(f"_gap__{v}") / DAY_MS).alias("longest_silence_days"),
        _ratio(
            _ratio(count(short), pl.col(f"eff_{short}")),
            _ratio(count(HISTORY), pl.col(f"eff_{HISTORY}")),
        ).alias("activation_ratio"),
    ]
    return cols


def _aggregate(
    part: pl.DataFrame, rows: pl.DataFrame, origin: int
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    base = part.with_columns(
        pl.min_horizontal(pl.lit(float(w)), (pl.col("t_ms") - origin) / DAY_MS).alias(f"eff_{w}")
        for w in WINDOWS
    )
    j = (
        base.join(_per_obs(rows), on="o", how="left")
        .join(_per_hour(rows), on="o", how="left")
        .join(_per_cp(rows), on="o", how="left")
    )
    features = pl.concat(
        [j.select(_version_columns(v)).select("obs_id", "version", *FEATURES) for v in VERSIONS]
    )
    diagnostics = j.select(
        "obs_id",
        *[pl.col(f"{k}_in_{w}d").fill_null(0) for k in ("planted", "lookalike") for w in WINDOWS],
    )
    audit = j.select("obs_id", "last_ts_used", pl.col("rows_used").fill_null(0))
    return features, diagnostics, audit


def _zero_counts(
    o: pl.DataFrame, names: pl.DataFrame, zsd: pl.DataFrame, origin: int
) -> pl.DataFrame:
    z = (
        zsd.join(names, on="wallet")
        .select("widx", pl.col("ts").dt.timestamp("ms").alias("ts_ms"), "inbound")
        .sort("widx", "ts_ms")
    )
    lo, hi = _ranges(o, z["widx"].to_numpy(), z["ts_ms"].to_numpy(), origin)
    idx, owner = _gather(lo, hi)
    t = o["t_ms"].to_numpy()
    rows = z.drop("widx")[idx].with_columns(
        pl.Series("o", owner, dtype=pl.Int64), pl.Series("t_ms", t[owner], dtype=pl.Int64)
    )
    names_ = []
    aggs = []
    for w in WINDOWS:
        inw = pl.col("ts_ms") >= pl.col("t_ms") - w * DAY_MS
        aggs += [
            (pl.col("inbound") & inw).sum().alias(f"zero_in_{w}d"),
            (~pl.col("inbound") & inw).sum().alias(f"zero_out_{w}d"),
        ]
        names_ += [f"zero_in_{w}d", f"zero_out_{w}d"]
    per = rows.group_by("o").agg(aggs)
    return (
        o.with_row_index("o")
        .select(pl.col("o").cast(pl.Int64), "obs_id")
        .join(per, on="o", how="left")
        .select("obs_id", *[pl.col(c).fill_null(0) for c in names_])
    )


def compute(
    obs: pl.DataFrame,
    sd: pl.DataFrame,
    facts: pl.DataFrame,
    zsd: pl.DataFrame | None = None,
    chunk_rows: int = CHUNK_ROWS,
) -> dict[str, pl.DataFrame]:
    """features (obs_id, version and every FEATURES column), diagnostics (D3 counts only) and
    audit (obs_id, last_ts_used in milliseconds, rows_used) for every observation."""
    origin = controls.data_start_ms()
    names, o = _numbered(obs)
    side = (
        sd.join(names, on="wallet")
        .select(
            "widx",
            "cp",
            pl.col("ts").dt.timestamp("ms").alias("ts_ms"),
            "amount_micro",
            "inbound",
            "small",
            pl.col("planted_until").dt.timestamp("ms"),
            pl.col("lookalike_from").dt.timestamp("ms"),
        )
        .sort(["widx", "ts_ms", "inbound"], descending=[False, False, True])
        .join(facts, left_on="cp", right_on="wallet", how="left", maintain_order="left")
    )
    lo, hi = _ranges(o, side["widx"].to_numpy(), side["ts_ms"].to_numpy(), origin)
    side = side.drop("widx")
    t_all = o["t_ms"].to_numpy()
    feats, diags, audits = [], [], []
    for a, b in _chunks(hi - lo, chunk_rows):
        idx, owner = _gather(lo[a:b], hi[a:b])
        part = o.slice(a, b - a).with_row_index("o").select("o", "obs_id", "t_ms")
        rows = side[idx].with_columns(
            pl.Series("o", owner, dtype=pl.UInt32),
            pl.Series("t_ms", t_all[a:b][owner], dtype=pl.Int64),
        )
        f, d, au = _aggregate(part, _flags(rows), origin)
        feats.append(f)
        diags.append(d)
        audits.append(au)
    diagnostics = pl.concat(diags)
    if zsd is not None:
        diagnostics = diagnostics.join(_zero_counts(o, names, zsd, origin), on="obs_id", how="left")
    return {
        "features": pl.concat(feats).sort("obs_id", "version"),
        "diagnostics": diagnostics.sort("obs_id"),
        "audit": pl.concat(audits).sort("obs_id"),
    }


def _counts(frame: pl.DataFrame, col: str) -> dict[str, int]:
    return dict(frame.group_by(col).len().sort(col).iter_rows())


def summarize(obs: pl.DataFrame, set_b: pl.DataFrame, registry: pl.DataFrame) -> dict:
    """Counts only (no address). Test is a total until the analysis lock (6.6, L14)."""
    k = settings()["rules"]["set_a_per_frozen"]
    later = controls.stops(registry).select("wallet")
    out: dict = {"line_usdt": clean.line_micro() / MICRO, "observations": {}}
    for split in controls.MODELLED:
        part = obs.filter(pl.col("split") == split)
        if split == "test":
            out["observations"][split] = {
                "rows": part.height,
                "note": "totals only until the analysis lock (plan 6.6)",
            }
            continue
        frozen = part.filter(pl.col("group") == "frozen")
        a = part.filter(pl.col("group") == "set_a")
        drawn = frozen.select(pl.col("obs_id").alias("case_obs_id")).join(
            a.group_by("case_obs_id").len(), on="case_obs_id", how="left"
        )
        scored = frozen.filter(pl.col("status") == "scored").select(
            pl.col("obs_id").alias("case_obs_id")
        )
        per_case = scored.join(
            set_b.group_by("case_obs_id").len(), on="case_obs_id", how="left"
        ).with_columns(pl.col("len").fill_null(0))
        out["observations"][split] = {
            "frozen_wallets": frozen["wallet"].n_unique(),
            "frozen_wallets_not_warnable": frozen.filter(~pl.col("warnable"))["wallet"].n_unique(),
            "frozen_by_status": _counts(frozen, "status"),
            "set_a_by_status": _counts(a, "status"),
            "set_a_distinct_wallets": a["wallet"].n_unique(),
            "set_a_cases_drawn_short": drawn.filter(pl.col("len").fill_null(0) < k).height,
            "set_a_wallets_voted_on_later": a.join(later, on="wallet", how="semi")[
                "wallet"
            ].n_unique(),
            "set_b_pairs": set_b.join(scored, on="case_obs_id", how="semi").height,
            "scored_cases_by_set_b_size": {
                "full": per_case.filter(
                    pl.col("len") >= settings()["rules"]["set_b_per_frozen"]
                ).height,
                "some": per_case.filter(
                    (pl.col("len") > 0) & (pl.col("len") < settings()["rules"]["set_b_per_frozen"])
                ).height,
                "none": per_case.filter(pl.col("len") == 0).height,
            },
            "left_cut_observations": part.filter(pl.col("left_cut")).height,
        }
    return out


def run(
    transfers_dir: Path | None = None,
    registry_path: Path = REGISTRY,
    out_dir: Path = OUT,
    edges: pl.DataFrame | None = None,
) -> dict:
    """All P4 steps after the cleaning and the transfer facts. Returns the summary."""
    folder = transfers_dir or clean.OUT
    tr = pl.read_parquet(folder / "transfers.parquet")
    zero = pl.read_parquet(folder / "zero_value.parquet")
    guarded = pl.read_parquet(folder / "guarded.parquet")
    registry = pl.read_parquet(registry_path)
    edges = kg.load_edges() if edges is None else edges
    obs = controls.observations(registry, tr)
    wallets = obs["wallet"].unique().to_list()
    sd = clean.sides(tr, wallets)
    got = compute(obs, sd, local_facts(edges), clean.zero_sides(zero, wallets))
    features = got["features"]
    clean_f = features.filter(pl.col("version") == "clean")
    audit = got["audit"].with_columns(
        pl.from_epoch("last_ts_used", time_unit="ms").dt.replace_time_zone("UTC").cast(TS)
    )
    history = controls.history_at(obs, sd)
    obs = controls.statuses(obs.join(history, on="obs_id", how="left"), clean_f, guarded)
    obs = (
        obs.join(audit, on="obs_id", how="left")
        .join(controls.warnable(obs), on="wallet", how="left")
        .with_columns(
            pl.when(pl.col("group") == "frozen").then(pl.col("warnable")).alias("warnable")
        )
        .join(controls.cells(clean_f, history), on="obs_id", how="left")
        .sort("obs_id")
    )
    set_b = controls.match_set_b(obs)
    out_dir.mkdir(parents=True, exist_ok=True)
    obs.write_parquet(out_dir / "observations.parquet")
    set_b.write_parquet(out_dir / "set_b.parquet")
    for split in controls.MODELLED:
        ids = obs.filter(pl.col("split") == split).select("obs_id")
        features.join(ids, on="obs_id", how="semi").write_parquet(
            out_dir / f"features-{split}.parquet"
        )
        got["diagnostics"].join(ids, on="obs_id", how="semi").write_parquet(
            out_dir / f"diagnostics-{split}.parquet"
        )
    summary = summarize(obs, set_b, registry)
    (out_dir / SUMMARY).write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


def lock_recorded(lock: Path = LOCK, progress: Path = PROGRESS) -> bool:
    """True once the analysis lock exists and its SHA-256 is written in progress.md (6.6)."""
    if not lock.is_file() or not progress.is_file():
        return False
    digest = hashlib.sha256(lock.read_bytes()).hexdigest()
    return digest in progress.read_text(encoding="utf-8")


def read_features(
    split: str,
    version: str = "clean",
    out_dir: Path = OUT,
    lock: Path = LOCK,
    progress: Path = PROGRESS,
) -> pl.DataFrame:
    """One split's features in one version. Test stays shut until the lock (6.6, L14)."""
    if split not in controls.MODELLED:
        raise ValueError(f"unknown split {split!r}; held-out data are not part of P4")
    if version not in VERSIONS:
        raise ValueError(f"unknown version {version!r}")
    if split == "test" and not lock_recorded(lock, progress):
        raise PermissionError(
            "Test features stay shut until the analysis lock is committed, fingerprinted and "
            "recorded in progress.md (plan 6.6, L14)"
        )
    frame = pl.read_parquet(out_dir / f"features-{split}.parquet")
    return frame.filter(pl.col("version") == version)


def main() -> int:
    from frostline.features import leakage

    summary = run()
    report = leakage.run_checks()
    leakage.write_report(report)
    print(json.dumps(summary, indent=1))
    for name, result in report["checks"].items():
        print(f"{name}: {'pass' if result['passed'] else 'FAIL'}")
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
