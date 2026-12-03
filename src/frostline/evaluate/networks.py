"""P8: networks and red flags (plan 3.4; RQ3).

    uv run python -m frostline.evaluate.networks [--test]

- The graph: the later-frozen wallets of a split and their direct counterparties (one hop), with
  the cleaned transfers between them that were real at their own time (2.4), each before the
  frozen wallet's public vote minus one hour (L1). Measures per later-frozen wallet: in and out
  degree, reciprocity, concentration (the largest counterparty's share of value), shared funders
  (senders that also paid another later-frozen wallet), and the hops to the nearest other one.
- Communities: Louvain from NetworkX (seed fixed), on the undirected graph weighted by USDT.
- The campaign test: do freeze batches match communities better than chance? Agreement is the
  adjusted Rand index between batch and community labels of the later-frozen wallets; the
  baseline shuffles the batch labels, which keeps every batch's size.
- Red flags (RQ3): the checklist's rules, mapped to FATF Annex A in plan 3.1 (T2, T3, T4, T15,
  T16), at seven days before the vote, in later-frozen wallets against their Set B matches; odds
  ratios with 95% intervals from resampling freeze batches. The rules have not been checked
  against the Annex A text yet (progress.md, section 9).

Learn and Tune before the analysis lock; Test only after it. Results are aggregates.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import polars as pl
from sklearn.metrics import adjusted_rand_score

from frostline.clean import transfers as clean
from frostline.config import ROOT, settings
from frostline.controls import sets as controls
from frostline.features import build
from frostline.models import data, zoo

REPORT = ROOT / "reports" / "p8_networks.json"
MOMENT = "7d"
SHUFFLES = 1000
SEED = 42


class StepRefused(RuntimeError):
    """A step that reads Test months before the analysis lock is recorded."""


# --- the graph ----------------------------------------------------------------------------------


def cuts(registry: pl.DataFrame, split: str) -> pl.DataFrame:
    """wallet, cut, batch_id: the later-frozen wallets of a split (by their vote S) and the last
    moment their transfers may come from, S minus one hour."""
    hours = settings()["moments"]["hours"][0]
    return (
        controls.frozen_moments(registry, (split,))
        .select("wallet", "s_at", "batch_id")
        .unique("wallet")
        .select(
            "wallet",
            (pl.col("s_at") - pl.duration(hours=hours)).alias("cut"),
            "batch_id",
        )
        .sort("wallet")
    )


def edges(transfers: pl.DataFrame, frozen: pl.DataFrame) -> pl.DataFrame:
    """src, dst, usdt, n: transfers touching a later-frozen wallet before its cut, real at their
    own time. A transfer between two of them must come before both cuts."""
    real = transfers.filter(~clean.planted_at(pl.col("ts")))
    cut = frozen.select("wallet", "cut")
    marked = (
        real.join(cut.rename({"wallet": "src", "cut": "src_cut"}), on="src", how="left")
        .join(cut.rename({"wallet": "dst", "cut": "dst_cut"}), on="dst", how="left")
        .filter(pl.col("src_cut").is_not_null() | pl.col("dst_cut").is_not_null())
        .filter(pl.col("src_cut").is_null() | (pl.col("ts") < pl.col("src_cut")))
        .filter(pl.col("dst_cut").is_null() | (pl.col("ts") < pl.col("dst_cut")))
    )
    return (
        marked.group_by("src", "dst")
        .agg((pl.col("amount_micro").sum() / clean.MICRO).alias("usdt"), pl.len().alias("n"))
        .sort("src", "dst")
    )


def graph(e: pl.DataFrame) -> nx.Graph:
    g = nx.Graph()
    for src, dst, usdt, _ in e.iter_rows():
        if src == dst:
            continue
        w = g.get_edge_data(src, dst, {}).get("weight", 0.0)
        g.add_edge(src, dst, weight=w + usdt)
    return g


def measures(e: pl.DataFrame, frozen: list[str], g: nx.Graph) -> pl.DataFrame:
    """One row per later-frozen wallet with its measures (kept in memory; reported as summaries)."""
    fz = set(frozen)
    senders = e.group_by("dst").agg(pl.col("src").unique().alias("from"))
    paid = dict(senders.iter_rows())
    sends_to_frozen: dict[str, set[str]] = {}
    for src, dst, *_ in e.filter(pl.col("dst").is_in(list(fz))).iter_rows():
        sends_to_frozen.setdefault(src, set()).add(dst)
    rows = []
    for w in frozen:
        ins = e.filter(pl.col("dst") == w)
        outs = e.filter(pl.col("src") == w)
        got, sent = set(ins["src"].to_list()), set(outs["dst"].to_list())
        value = pl.concat([ins.select("usdt"), outs.select("usdt")])["usdt"]
        shared = sum(1 for s in paid.get(w, []) if len(sends_to_frozen.get(s, set()) - {w}) > 0)
        hops = None
        if w in g:
            lengths = nx.single_source_shortest_path_length(g, w, cutoff=6)
            others = [d for n, d in lengths.items() if n in fz and n != w]
            hops = min(others) if others else None
        rows.append(
            {
                "wallet": w,
                "in_degree": len(got),
                "out_degree": len(sent),
                "reciprocity": len(got & sent) / len(got | sent) if got | sent else None,
                "concentration": float(value.max() / value.sum()) if value.sum() else None,
                "shared_funders": shared,
                "hops_to_frozen": hops,
            }
        )
    return pl.DataFrame(rows)


def campaign_test(
    frozen: pl.DataFrame, g: nx.Graph, shuffles: int = SHUFFLES, seed: int = SEED
) -> dict[str, Any]:
    """Batch-to-community agreement against shuffled batch labels (sizes kept)."""
    communities = nx.community.louvain_communities(g, weight="weight", seed=seed) if g else []
    label = {n: i for i, c in enumerate(communities) for n in c}
    known = frozen.filter(pl.col("wallet").is_in(list(label)) & pl.col("batch_id").is_not_null())
    if known.height < 2:
        return {
            "communities": len(communities),
            "frozen_in_graph": known.height,
            "ari": None,
            "p": None,
        }
    batches = known["batch_id"].to_numpy()
    groups = np.array([label[w] for w in known["wallet"].to_list()])
    observed = float(adjusted_rand_score(batches, groups))
    rng = np.random.default_rng(seed)
    beat = sum(
        adjusted_rand_score(rng.permutation(batches), groups) >= observed for _ in range(shuffles)
    )
    return {
        "communities": len(communities),
        "frozen_in_graph": known.height,
        "batches": int(np.unique(batches).size),
        "ari": observed,
        "p": (1 + beat) / (1 + shuffles),
    }


def _summary(values: pl.Series) -> dict[str, Any]:
    v = values.drop_nulls()
    if v.is_empty():
        return {"n": 0}
    return {
        "n": v.len(),
        "median": float(v.median()),
        "p25": float(v.quantile(0.25)),
        "p75": float(v.quantile(0.75)),
    }


def network_report(transfers: pl.DataFrame, registry: pl.DataFrame, split: str) -> dict[str, Any]:
    frozen = cuts(registry, split)
    e = edges(transfers, frozen)
    g = graph(e)
    m = measures(e, frozen["wallet"].to_list(), g)
    hops = m["hops_to_frozen"]
    return {
        "later_frozen_wallets": frozen.height,
        "nodes": g.number_of_nodes(),
        "edges": g.number_of_edges(),
        "measures": {
            c: _summary(m[c])
            for c in ("in_degree", "out_degree", "reciprocity", "concentration", "shared_funders")
        },
        "within_two_hops_of_another": float((hops.fill_null(99) <= 2).mean()) if m.height else None,
        "campaign_test": campaign_test(frozen, g),
    }


# --- red flags (RQ3) ----------------------------------------------------------------------------


def flag_rules(learn: pl.DataFrame) -> list[tuple[str, str, str, float | None]]:
    """The checklist's rules with their cut-offs from Learn's comparison rows (as zoo.Checklist)."""
    comparison = learn.filter(pl.col("label") == 0)
    rules = []
    for feature, kind, annex in zoo.CHECKLIST:
        v = comparison[feature].drop_nulls().drop_nans().to_numpy()
        cut = (
            None
            if kind == "near_one" or not len(v)
            else float(np.percentile(v, 10 if kind == "low" else 90))
        )
        rules.append((feature, kind, annex, cut))
    return rules


def fires(frame: pl.DataFrame, rule: tuple[str, str, str, float | None]) -> np.ndarray:
    feature, kind, _, cut = rule
    v = frame[feature].cast(pl.Float64).fill_nan(None).to_numpy()
    with np.errstate(invalid="ignore"):
        if kind == "near_one":
            hit = (v >= 0.9) & (v <= 1.1)
        elif kind == "low":
            hit = v < cut
        else:
            hit = v > cut
    return np.nan_to_num(hit.astype(float)).astype(bool)


def _odds(a: float, b: float, c: float, d: float) -> float:
    """Odds ratio with half a count added to each cell (so an empty cell gives a number)."""
    return ((a + 0.5) * (d + 0.5)) / ((b + 0.5) * (c + 0.5))


def red_flags(
    learn: pl.DataFrame,
    table: pl.DataFrame,
    set_b: pl.DataFrame,
    resamples: int | None = None,
    seed: int = SEED,
) -> dict[str, Any]:
    """Each flag's prevalence in later-frozen rows at the moment and in their Set B matches, the
    odds ratio, and its 95% interval from resampling freeze batches."""
    resamples = settings()["warnings"]["bootstrap_resamples"] if resamples is None else resamples
    cases = table.filter((pl.col("moment") == MOMENT) & (pl.col("label") == 1))
    pairs = set_b.filter(pl.col("case_obs_id").is_in(cases["obs_id"].implode()))
    matched = table.filter(pl.col("obs_id").is_in(pairs["obs_id"].implode())).join(
        pairs.select("obs_id", "case_obs_id"), on="obs_id"
    )
    unit = cases.select(pl.col("obs_id").alias("case_obs_id"), "unit")
    matched = matched.drop("unit").join(unit, on="case_obs_id")
    out: dict[str, Any] = {"later_frozen_rows": cases.height, "set_b_rows": matched.height}
    if cases.is_empty() or matched.is_empty():
        return out | {"flags": {}}
    rules = flag_rules(learn)
    units = np.unique(cases["unit"].to_numpy())
    rng = np.random.default_rng(seed)
    picks = [rng.choice(units, size=len(units)) for _ in range(resamples)]
    case_unit, match_unit = cases["unit"].to_numpy(), matched["unit"].to_numpy()
    flags = {}
    for rule in rules:
        x, y = fires(cases, rule), fires(matched, rule)
        name = f"{rule[0]} ({rule[1]})"
        shares = {
            "annex_a": rule[2],
            "cut_off": rule[3],
            "later_frozen_share": float(x.mean()),
            "set_b_share": float(y.mean()),
        }
        if not x.any() and not y.any():
            # It fires in neither group (a share's cut-off can be the most it can be, 1.0); with
            # half a count in each cell the odds ratio would only reflect the groups' sizes.
            flags[name] = shares | {"odds_ratio": None, "odds_ratio_95": None}
            continue
        point = _odds(x.sum(), (~x).sum(), y.sum(), (~y).sum())
        draws = []
        for pick in picks:
            cx = np.concatenate([x[case_unit == u] for u in pick])
            my = np.concatenate([y[match_unit == u] for u in pick])
            draws.append(np.log(_odds(cx.sum(), (~cx).sum(), my.sum(), (~my).sum())))
        lo, hi = np.exp(np.percentile(draws, [2.5, 97.5]))
        flags[name] = shares | {"odds_ratio": float(point), "odds_ratio_95": [float(lo), float(hi)]}
    return out | {"flags": flags}


# --- the run ------------------------------------------------------------------------------------


def _splits(test: bool, lock: Path, progress: Path) -> tuple[str, ...]:
    if test and not build.lock_recorded(lock, progress):
        raise StepRefused(
            "Test months stay shut until the analysis lock is recorded (plan 6.6); "
            "run without --test"
        )
    return ("test",) if test else ("learn", "tune")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.evaluate.networks")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    splits = _splits(args.test, build.LOCK, build.PROGRESS)
    transfers = pl.read_parquet(clean.OUT / "transfers.parquet")
    registry = pl.read_parquet(build.REGISTRY)
    learn = data.table("learn")
    set_b = pl.read_parquet(build.OUT / "set_b.parquet")
    report = {}
    for split in splits:
        table = learn if split == "learn" else data.table(split)
        report[split] = {
            "network": network_report(transfers, registry, split),
            "red_flags": red_flags(learn, table, set_b),
        }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    old = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.is_file() else {}
    REPORT.write_text(
        json.dumps({**old, **report}, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
