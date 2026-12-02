"""P4: the leakage checks L1 to L14 (plan 2.6). Each runs as a blocking Dagster asset check, so a
single failure stops the line. No check is ever loosened to make a run pass.

    uv run python -m frostline.features.leakage   # rerun the checks on the written P4 outputs

The report (data/interim/features/p4_leakage.json) holds counts only, no address. Where part of
a rule belongs to a later phase (L9: fitting on Learn and tuning on Tune; L14: the lock itself),
P4 checks its own part and says so; P5 adds the rest.

Several checks recompute a sample of observations by another route than the feature code: L1
counts transfers straight from the transfer table, L3 draws Set A again from data cut at t, and
L5 and L8 recompute the local-network features through the evidence graph's per-node as-of
filter (frostline.kg.facts_as_of). L9 computes a sample again one observation at a time: the
values must not change, so no feature is scaled or fitted across observations.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import polars as pl

from frostline import kg
from frostline.clean import transfers as clean
from frostline.config import settings
from frostline.controls import sets as controls
from frostline.features import build
from frostline.features.columns import FEATURES, GROUPS, HISTORY, WINDOWS, feature_columns
from frostline.tron import is_address

REPORT = build.OUT / "p4_leakage.json"
SAMPLE = 200
REPLAYS = 5
ALONE = 20
TAG_RELATIONS = ("listed_on", "labelled_as")
T_ADDRESS = r"^T[1-9A-HJ-NP-Za-km-z]{33}$"
OUTCOME_WORDS = (
    "release",
    "destroy",
    "freeze_count",
    "voted_only",
    "first_vote",
    "first_freeze",
    "split",
    "batch",
    "gap_minutes",
)
CHECKS = {
    "L1": "Activity after the vote became public: cut at S minus 1 hour at the latest.",
    "L2": "Deposits arriving after a freeze: excluded by L1.",
    "L3": "Comparison wallets chosen by later activity: hash sample plus risk set.",
    "L4": '"Never frozen" judged today: judged at t, from the first vote, executed or not.',
    "L5": "Neighbour labels from later freezes: a neighbour counts as frozen only if frozen "
    "before t.",
    "L6": "Release or destruction flags: never a feature.",
    "L7": "Tags added later: dated tags used only after their date; undated tags for "
    "description only.",
    "L8": "Future graph edges: the graph is rebuilt at each t through the as-of filter.",
    "L9": "Scaling, tuning or early stopping on test data: fitted on Learn, tuned on Tune "
    "(P4 part: raw features and fixed splits).",
    "L10": "Address format and helper columns: one format; helper columns dropped on load.",
    "L11": "Batch siblings in both Learn and Test: batches never split; each comparison wallet "
    "in one split.",
    "L12": "Voted-but-unexecuted wallets as normals: they leave the pool at their vote, not "
    "before.",
    "L13": "Balance at freeze as a shortcut: every feature set exists with and without "
    "balance-type features and the inflow and outflow totals that rebuild net flow.",
    "L14": "Choosing the analysis after seeing test results: nothing held out is touched, and "
    "Test features stay shut until the analysis lock.",
}


def _utc(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def _sample(frame: pl.DataFrame, n: int) -> pl.DataFrame:
    """A fixed sample, the same on every run: obs_id scrambled by a fixed multiplier."""
    key = (pl.col("obs_id").cast(pl.UInt64) * 2654435761) % (1 << 32)
    return frame.with_columns(key.alias("_k")).sort("_k", "obs_id").head(n).drop("_k")


def _same(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)


def _rows_differ(a: pl.DataFrame, b: pl.DataFrame) -> bool:
    """True if two sets of feature rows (one per version) differ in any feature."""
    if a.height != b.height:
        return True
    a, b = a.sort("version"), b.sort("version")
    return any(
        not _same(x, y)
        for name in FEATURES
        for x, y in zip(a[name].to_list(), b[name].to_list(), strict=True)
    )


def _window(t: datetime) -> tuple[datetime, datetime]:
    start = _utc(settings()["splits"]["data_start"])
    return max(t - timedelta(days=HISTORY), start), t


def _counterparties(sub: pl.DataFrame, wallet: str, t: datetime) -> tuple[set[str], set[str]]:
    """All counterparties and the senders of one wallet in the 180 days before t (full version)."""
    lo, hi = _window(t)
    win = sub.filter((pl.col("ts") >= lo) & (pl.col("ts") < hi))
    senders = set(win.filter(pl.col("dst") == wallet)["src"].to_list())
    receivers = set(win.filter(pl.col("src") == wallet)["dst"].to_list())
    return senders | receivers, senders


def l1(obs: pl.DataFrame, full: pl.DataFrame, transfers: pl.DataFrame, n: int = SAMPLE) -> dict:
    frozen = obs.filter(pl.col("group") == "frozen")
    late = frozen.filter(pl.col("t") > pl.col("s_at") - timedelta(hours=1)).height
    after = obs.filter(pl.col("last_ts_used") >= pl.col("t")).height
    sample = _sample(obs, n).select("obs_id", "wallet", "t")
    start = _utc(settings()["splits"]["data_start"])
    lo = pl.max_horizontal(pl.col("t") - pl.duration(days=HISTORY), pl.lit(start))

    def side(col: str) -> pl.DataFrame:
        return (
            sample.join(transfers.select(pl.col(col).alias("wallet"), "ts"), on="wallet")
            .filter((pl.col("ts") >= lo) & (pl.col("ts") < pl.col("t")))
            .group_by("obs_id")
            .len()
        )

    counted = (
        pl.concat([side("src"), side("dst")])
        .group_by("obs_id")
        .agg(pl.col("len").sum().cast(pl.Int64).alias("n"))
    )
    stored = full.select(
        "obs_id", (pl.col("n_in_180d") + pl.col("n_out_180d")).cast(pl.Int64).alias("stored")
    )
    wrong = (
        sample.join(counted, on="obs_id", how="left")
        .join(stored, on="obs_id", how="left")
        .filter(pl.col("n").fill_null(0) != pl.col("stored").fill_null(-1))
        .height
    )
    return {
        "passed": late == 0 and after == 0 and wrong == 0,
        "frozen_moments_after_s_minus_1h": late,
        "observations_using_transfers_at_or_after_t": after,
        "recounted": sample.height,
        "recount_differences": wrong,
    }


def l2(obs: pl.DataFrame) -> dict:
    frozen = obs.filter(pl.col("group") == "frozen")
    moments = frozen.filter(pl.col("t") >= pl.col("f_at")).height
    used = frozen.filter(pl.col("last_ts_used") >= pl.col("f_at")).height
    return {
        "passed": moments == 0 and used == 0,
        "moments_at_or_after_the_freeze": moments,
        "transfers_used_at_or_after_the_freeze": used,
    }


def _replay(obs: pl.DataFrame, transfers: pl.DataFrame, registry: pl.DataFrame, n: int) -> dict:
    """Draw Set A again for a few cases from data cut at t: nothing after t may change it."""
    a = obs.filter(pl.col("group") == "set_a")
    cases = _sample(
        obs.filter(pl.col("group") == "frozen").join(
            a.select(pl.col("case_obs_id").alias("obs_id")).unique(), on="obs_id", how="semi"
        ),
        n,
    )
    hashes = controls.wallet_hashes(
        pl.concat([transfers["src"], transfers["dst"]]).unique().sort().to_list()
    )
    differences = 0
    for obs_id, wallet, t, split in cases.select("obs_id", "wallet", "t", "split").iter_rows():
        before = clean.classify(transfers.filter(pl.col("ts") < t).select(clean.COLUMNS))
        seen = pl.concat([before["src"], before["dst"]]).unique()
        known = hashes.join(seen.to_frame("wallet"), on="wallet", how="semi")
        reg = registry.with_columns(
            pl.when(pl.col(c) <= t).then(pl.col(c)).alias(c)
            for c in ("first_vote_at", "first_freeze_at")
        )
        case = pl.DataFrame(
            {"obs_id": [obs_id], "wallet": [wallet], "t": [t], "split": [split]},
            schema={"obs_id": pl.Int64, "wallet": pl.String, "t": build.TS, "split": pl.String},
        )
        sample = known.filter(pl.col("sampled"))["wallet"]
        again = controls.set_a(case, clean.sides(before, sample), known, controls.stops(reg))
        stored = a.filter(pl.col("case_obs_id") == obs_id).sort("draw")["wallet"].to_list()
        differences += int(again.sort("draw")["wallet"].to_list() != stored)
    return {"replayed": cases.height, "replay_differences": differences}


def l3(
    obs: pl.DataFrame,
    clean_f: pl.DataFrame,
    transfers: pl.DataFrame,
    registry: pl.DataFrame,
    replays: int = REPLAYS,
) -> dict:
    a = obs.filter(pl.col("group") == "set_a")
    hashes = controls.wallet_hashes(a["wallet"].unique().to_list())
    cases = obs.select(pl.col("obs_id").alias("case_obs_id"), pl.col("wallet").alias("case_wallet"))
    j = a.join(hashes, on="wallet", how="left").join(cases, on="case_obs_id", how="left")
    silent = settings()["rules"]["silent_days"]
    real = clean_f.select(
        "obs_id", (pl.col(f"n_in_{silent}d") + pl.col(f"n_out_{silent}d")).alias("_real")
    )
    found = {
        "not_in_the_hash_sample": j.filter(~pl.col("sampled")).height,
        "in_another_split_part": j.filter(pl.col("part") != pl.col("split")).height,
        "drawn_for_itself": j.filter(pl.col("wallet") == pl.col("case_wallet")).height,
        "no_real_transfer_in_the_30_days_before_t": a.join(real, on="obs_id", how="left")
        .filter(pl.col("_real").fill_null(0) == 0)
        .height,
        "without_a_weight": a.filter(pl.col("weight").is_null() | (pl.col("weight") <= 0)).height,
    }
    replay = _replay(obs, transfers, registry, replays)
    return {
        "passed": not any(found.values()) and replay["replay_differences"] == 0,
        "set_a_rows": a.height,
        **found,
        **replay,
    }


def l4(obs: pl.DataFrame, registry: pl.DataFrame) -> dict:
    a = obs.filter(pl.col("group") == "set_a").join(controls.stops(registry), on="wallet")
    after = a.filter(pl.col("stop") <= pl.col("t")).height
    return {
        "passed": after == 0,
        "comparison_rows_at_or_after_a_vote_or_freeze": after,
        "comparison_rows_of_wallets_voted_on_later": a.height - after,
    }


def _local_check(
    obs: pl.DataFrame, full: pl.DataFrame, transfers: pl.DataFrame, n: int
) -> tuple[pl.DataFrame, dict]:
    """A fixed sample of observations, their stored full-version features, and for each its t,
    counterparties and senders counted straight from the transfer table.
    """
    sample = _sample(obs, n).select("obs_id", "wallet", "t")
    wallets = pl.Series(sample["wallet"].unique().to_list(), dtype=pl.String).implode()
    sub = transfers.filter(pl.col("src").is_in(wallets) | pl.col("dst").is_in(wallets))
    found = {}
    for obs_id, wallet, t in sample.iter_rows():
        found[obs_id] = (t, *_counterparties(sub, wallet, t))
    stored = full.join(sample.select("obs_id"), on="obs_id", how="semi")
    return stored, found


def _facts_by_node(
    edges: pl.DataFrame, relation: str, col: str, nodes: set[str]
) -> dict[str, pl.DataFrame]:
    """The facts of one relation about each of the given nodes (as src or dst), one small table
    per node, so each per-node as-of filter reads only that node's facts."""
    some = edges.filter(
        (pl.col("relation") == relation)
        & pl.col(col).is_in(pl.Series(sorted(nodes), dtype=pl.String).implode())
    )
    return {key[0]: part for key, part in some.partition_by(col, as_dict=True).items()}


def l5(
    obs: pl.DataFrame,
    full: pl.DataFrame,
    transfers: pl.DataFrame,
    edges: pl.DataFrame,
    n: int = SAMPLE,
) -> dict:
    stored, found = _local_check(obs, full, transfers, n)
    value = dict(stored.select("obs_id", "frozen_cp_share_180d").iter_rows())
    nodes = {f"wallet:{c}" for (_, cps, _) in found.values() for c in cps}
    froze, none = _facts_by_node(edges, "froze", "dst", nodes), edges.clear()
    wrong = 0
    for obs_id, (t, cps, _) in found.items():
        frozen = sum(
            kg.facts_as_of(froze.get(f"wallet:{c}", none), f"wallet:{c}", t).height > 0 for c in cps
        )
        expected = frozen / len(cps) if cps else None
        wrong += not _same(expected, value.get(obs_id))
    return {"passed": wrong == 0, "recomputed": len(found), "differences": wrong}


def l6(feature_columns_seen: list[str]) -> dict:
    cols = set(feature_columns_seen) - {"obs_id", "version"}
    flagged = sorted(c for c in cols | set(FEATURES) if any(w in c for w in OUTCOME_WORDS))
    unknown = sorted(cols - set(FEATURES))
    missing = sorted(set(FEATURES) - cols)
    groups = sorted({f.group for f in FEATURES.values()} - set(GROUPS))
    return {
        "passed": not flagged and not unknown and not missing and not groups,
        "release_or_destruction_columns": flagged,
        "unknown_columns": unknown,
        "missing_columns": missing,
        "unknown_groups": groups,
    }


def l7(edges: pl.DataFrame, n: int = 100) -> dict:
    undated = edges.filter(pl.col("known_from").is_null())
    nodes = undated.select(pl.col("src").alias("node")).unique().sort("node").head(n)["node"]
    some = nodes.implode()
    near = edges.filter(pl.col("src").is_in(some) | pl.col("dst").is_in(some))
    far = datetime(9999, 12, 31, tzinfo=UTC)
    leaked = sum(
        kg.facts_as_of(near, node, far).filter(pl.col("known_from").is_null()).height
        for node in nodes.to_list()
    )
    used = build.local_facts(edges).sort("wallet")
    bare = edges.filter(
        pl.col("known_from").is_not_null() & ~pl.col("relation").is_in(list(TAG_RELATIONS))
    )
    changed = not used.equals(build.local_facts(bare).sort("wallet"))
    tags = [name for name, f in FEATURES.items() if f.group not in GROUPS]
    return {
        "passed": leaked == 0 and not changed and not tags,
        "undated_facts": undated.height,
        "list_or_label_facts": edges.filter(pl.col("relation").is_in(list(TAG_RELATIONS))).height,
        "nodes_checked": nodes.len(),
        "undated_facts_through_the_as_of_filter": leaked,
        "feature_inputs_change_without_undated_list_or_label_facts": changed,
        "features_from_lists_or_labels": len(tags),
    }


def l8(
    obs: pl.DataFrame,
    full: pl.DataFrame,
    transfers: pl.DataFrame,
    edges: pl.DataFrame,
    n: int = SAMPLE,
) -> dict:
    stored, found = _local_check(obs, full, transfers, n)
    value = dict(stored.select("obs_id", "shared_funder_share_180d").iter_rows())
    nodes = {f"wallet:{s}" for (_, _, senders) in found.values() for s in senders}
    paid, none = _facts_by_node(edges, "paid", "src", nodes), edges.clear()
    payees = {d for part in paid.values() for d in part["dst"].to_list()}
    froze = _facts_by_node(edges, "froze", "dst", payees)
    wrong = 0
    for obs_id, (t, _, senders) in found.items():
        funders = 0
        for s in senders:
            node = f"wallet:{s}"
            facts = kg.facts_as_of(paid.get(node, none), node, t).filter(pl.col("src") == node)
            funders += any(
                kg.facts_as_of(froze.get(dst, none), dst, t).height > 0
                for dst in facts["dst"].unique().to_list()
            )
        expected = funders / len(senders) if senders else None
        wrong += not _same(expected, value.get(obs_id))
    return {"passed": wrong == 0, "recomputed": len(found), "differences": wrong}


def l9(
    obs: pl.DataFrame,
    features: pl.DataFrame,
    transfers: pl.DataFrame,
    edges: pl.DataFrame,
    n: int = ALONE,
) -> dict:
    learn_end = _utc(settings()["splits"]["learn"][1]) + timedelta(days=1)
    early_test = obs.filter((pl.col("split") == "test") & (pl.col("t") < learn_end)).height
    unknown = obs.filter(~pl.col("split").is_in(list(controls.MODELLED))).height
    sample = _sample(obs, n).select("obs_id", "wallet", "t")
    wallets = pl.Series(sample["wallet"].unique().to_list(), dtype=pl.String).implode()
    sub = transfers.filter(pl.col("src").is_in(wallets) | pl.col("dst").is_in(wallets))
    facts = build.local_facts(edges)
    differences = 0
    for i in range(sample.height):
        one = sample.slice(i, 1)
        alone = build.compute(one, clean.sides(sub, one["wallet"]), facts)["features"]
        stored = features.filter(pl.col("obs_id") == one["obs_id"][0])
        differences += _rows_differ(stored, alone)
    return {
        "passed": early_test == 0 and unknown == 0 and differences == 0,
        "test_moments_before_learn_ends": early_test,
        "observations_outside_learn_tune_test": unknown,
        "computed_again_one_at_a_time": sample.height,
        "differences": differences,
        "note": "P4 part only: raw features of each observation alone, with fixed splits; "
        "fitting on Learn and tuning on Tune are checked in P5",
    }


def l10(obs: pl.DataFrame, transfers: pl.DataFrame, n: int = 10_000) -> dict:
    bad_obs = obs.filter(~pl.col("wallet").str.contains(T_ADDRESS)).height
    bad_tr = transfers.filter(
        ~pl.col("src").str.contains(T_ADDRESS) | ~pl.col("dst").str.contains(T_ADDRESS)
    ).height
    checksum = sum(not is_address(w) for w in obs["wallet"].unique().to_list())
    some = pl.concat([transfers["src"], transfers["dst"]]).unique().sort().head(n).to_list()
    checksum += sum(not is_address(w) for w in some)
    extra = sorted(set(transfers.columns) - set(clean.COLUMNS) - set(clean.MARKS))
    missing = sorted((set(clean.COLUMNS) | set(clean.MARKS)) - set(transfers.columns))
    return {
        "passed": bad_obs == 0 and bad_tr == 0 and checksum == 0 and not extra and not missing,
        "observation_wallets_not_in_t_form": bad_obs,
        "transfers_not_in_t_form": bad_tr,
        "failed_checksums": checksum,
        "helper_columns_left": extra,
        "missing_columns": missing,
    }


def l11(obs: pl.DataFrame, set_b: pl.DataFrame) -> dict:
    frozen = obs.filter((pl.col("group") == "frozen") & pl.col("batch_id").is_not_null())
    batches = (
        frozen.group_by("batch_id")
        .agg(pl.col("split").n_unique().alias("n"))
        .filter(pl.col("n") > 1)
    ).height
    a = obs.filter(pl.col("group") == "set_a")
    wallets = (
        a.group_by("wallet").agg(pl.col("split").n_unique().alias("n")).filter(pl.col("n") > 1)
    ).height
    split = obs.select("obs_id", "split")
    pairs = (
        set_b.join(split.rename({"obs_id": "case_obs_id", "split": "case_split"}), on="case_obs_id")
        .join(split, on="obs_id")
        .filter(pl.col("case_split") != pl.col("split"))
        .height
    )
    return {
        "passed": batches == 0 and wallets == 0 and pairs == 0,
        "batches_in_two_splits": batches,
        "comparison_wallets_in_two_splits": wallets,
        "set_b_pairs_across_splits": pairs,
    }


def l12(obs: pl.DataFrame, registry: pl.DataFrame) -> dict:
    voted_only = registry.filter(pl.col("voted_only")).select(
        "wallet", pl.col("first_vote_at").alias("vote")
    )
    rows = obs.filter(pl.col("group") == "set_a").join(voted_only, on="wallet")
    late = rows.filter(pl.col("t") >= pl.col("vote")).height
    return {
        "passed": late == 0,
        "voted_only_comparison_rows": rows.height,
        "voted_only_rows_at_or_after_the_vote": late,
        "note": "that they stay in the pool before their vote is a unit test",
    }


def _net_flow_pairs() -> list[set[str]]:
    """Pairs of features that give net flow together: inflow minus outflow, or either total with
    the pass-through of the same window."""
    pairs = []
    for w in WINDOWS:
        i, o, p = f"in_usdt_{w}d", f"out_usdt_{w}d", f"pass_through_{w}d"
        pairs += [{i, o}, {i, p}, {o, p}]
    return pairs


def l13() -> dict:
    balance = {n for n, f in FEATURES.items() if f.balance == "balance"}
    totals = {n for n, f in FEATURES.items() if f.balance == "rebuilds"}
    windowed = {n for n, f in FEATURES.items() if f.balance == "pass_through"}
    problems = 0
    for moment, _ in controls.moment_offsets():
        without = set(feature_columns(False, moment))
        early = controls.moment_hours(moment) >= 7 * 24
        problems += bool((balance | totals) & without)
        problems += any(pair <= without for pair in _net_flow_pairs())
        problems += early and not windowed <= without
        problems += (not early) and bool(windowed & without)
        problems += not (balance | totals) <= set(feature_columns(True, moment))
        problems += not without
    return {
        "passed": problems == 0 and bool(balance) and bool(totals) and bool(windowed),
        "balance_type_features": len(balance),
        "totals_that_rebuild_net_flow": len(totals),
        "windowed_pass_through_features": len(windowed),
        "problems": int(problems),
    }


def l14(
    obs: pl.DataFrame,
    transfers: pl.DataFrame,
    summary: dict,
    out_dir: Path,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> dict:
    held = _utc(settings()["splits"]["held_out_from"])
    late_obs = obs.filter(pl.col("t") >= held).height
    late_tr = transfers.filter(pl.col("ts") >= held).height
    test_keys = set(summary.get("observations", {}).get("test", {}))
    detail = bool(test_keys - {"rows", "note"})
    locked = build.lock_recorded(lock, progress)
    try:
        build.read_features("test", out_dir=out_dir, lock=lock, progress=progress)
        shut = False
    except PermissionError:
        shut = True
    except FileNotFoundError:
        shut = not locked
    gate = shut != locked
    return {
        "passed": late_obs == 0 and late_tr == 0 and not detail and gate,
        "observations_from_the_held_out_period": late_obs,
        "transfers_from_the_held_out_period": late_tr,
        "test_detail_in_the_summary": detail,
        "analysis_lock_recorded": locked,
        "test_features_shut_before_the_lock": shut if not locked else None,
    }


def run_checks(
    out_dir: Path = build.OUT,
    transfers_dir: Path | None = None,
    registry_path: Path = build.REGISTRY,
    edges: pl.DataFrame | None = None,
    sample: int = SAMPLE,
    replays: int = REPLAYS,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> dict:
    folder = transfers_dir or clean.OUT
    obs = pl.read_parquet(out_dir / "observations.parquet")
    frames = [pl.read_parquet(out_dir / f"features-{s}.parquet") for s in controls.MODELLED]
    features = pl.concat(frames)
    full = features.filter(pl.col("version") == "full")
    clean_f = features.filter(pl.col("version") == "clean")
    set_b = pl.read_parquet(out_dir / "set_b.parquet")
    transfers = pl.read_parquet(folder / "transfers.parquet")
    registry = pl.read_parquet(registry_path)
    edges = kg.load_edges() if edges is None else edges
    summary = json.loads((out_dir / build.SUMMARY).read_text(encoding="utf-8"))
    checks = {
        "L1": l1(obs, full, transfers, sample),
        "L2": l2(obs),
        "L3": l3(obs, clean_f, transfers, registry, replays),
        "L4": l4(obs, registry),
        "L5": l5(obs, full, transfers, edges, sample),
        "L6": l6(sorted({c for f in frames for c in f.columns})),
        "L7": l7(edges),
        "L8": l8(obs, full, transfers, edges, sample),
        "L9": l9(obs, features, transfers, edges),
        "L10": l10(obs, transfers),
        "L11": l11(obs, set_b),
        "L12": l12(obs, registry),
        "L13": l13(),
        "L14": l14(obs, transfers, summary, out_dir, lock, progress),
    }
    return {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "checks": checks,
        "failed": [name for name, result in checks.items() if not result["passed"]],
    }


def write_report(report: dict, path: Path | None = None) -> None:
    target = path or REPORT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")


def read_report(path: Path | None = None) -> dict:
    return json.loads((path or REPORT).read_text(encoding="utf-8"))


def main() -> int:
    report = run_checks()
    write_report(report)
    for name, result in report["checks"].items():
        print(f"{name}: {'pass' if result['passed'] else 'FAIL'}")
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
