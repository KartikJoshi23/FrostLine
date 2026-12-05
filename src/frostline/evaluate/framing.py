"""P7: D3, the three versions and the cost-to-frame test (plan 3.1, 5.3).

    uv run python -m frostline.evaluate.framing [--test] [--targets 200]

Three versions of the kept model (3.1, "who can write it"), each learned on Learn with the kept
model's settings (reports/p5_tune.json):

- Full: every feature, from every non-zero transfer (P4's full version);
- Clean: every feature, from P4's clean version, which leaves out free-to-write records (2.4);
- Owner-only: only the features a wallet writes itself (writer "owner" in features/columns.py:
  its outflow totals, counts and receivers), from the full version.

Each version gets its own line at the same workload as the kept model: the share of comparison
rows at seven days (weighted to the network's mix) that the kept line warns on.

The cost-to-frame test (5.3): comparison wallets below a version's line, at seven days, on Tune
before the analysis lock (Test only after it). In a copy of each wallet's history, records that a
stranger could write are added in the seven days before t, and every version scores it again:

- families: zero-value records (cleaning drops them, 2.4, so they cannot move a feature); small
  deposits of 10 USDT, from fresh senders; larger deposits, five of more than 10 USDT;
- budgets: fees only, 10, 100, 1,000 and 10,000 USDT;
- reported per version: the share pushed over its line, and the median cost to push one over;
  and, for the plan's test of success, how much Clean and Owner-only cut the share framed at
  100 USDT, beside their recall at the line;
- scene 7's meter (decided 3 December 2026): per version, the median score of the drawn targets
  after 0 to 8 planted payments of 10 USDT, beside that version's own line. These payments are a
  scenario of their own and never enter the shares or costs above.

Rules (5.3): simulation only, on a copy of the data; nothing is ever sent on-chain; no method is
published; results are aggregates; simulated records never enter learning. The comparison wallets
were not frozen, so no wallet and no score of one leaves this module (10.1, rule 4).

Choices the plan does not fix (for Kartik; progress.md, session log): the lines at equal workload,
set on the comparison rows; the deposit sizes and the five larger deposits; planting in the seven
days before t; the 200 targets drawn with a fixed seed; "framed at 100 USDT" by any family.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from frostline.clean import transfers as clean
from frostline.config import ROOT
from frostline.evaluate import metrics
from frostline.features import build
from frostline.features.columns import FEATURES
from frostline.models import data, zoo
from frostline.tron import hex_to_base58

TUNE_REPORT = ROOT / "reports" / "p5_tune.json"
REPORT = ROOT / "reports" / "p7_cost_to_frame.json"
MOMENT = "7d"
MICRO = clean.MICRO
TS = pl.Datetime("us", "UTC")
BUDGETS = (0, 10, 100, 1_000, 10_000)
BUDGET_LABEL = {
    0: "fees only",
    10: "10 USDT",
    100: "100 USDT",
    1_000: "1,000 USDT",
    10_000: "10,000 USDT",
}
FAMILIES = ("zero_value", "small", "large")
SMALL_USDT = 10  # at most the junk line of 2.4, so the records count as planted
LARGE_COUNT = 5
PLANT_DAYS = 7
METER = "meter"  # scene 7's scenario: 1 to METER_PAYMENTS payments of SMALL_USDT each
METER_PAYMENTS = 8
NOT_REACHED = "not reached with 10,000 USDT"
RULES = (
    "Simulated offline on a copy of the data. Nothing is sent on-chain, no method is published, "
    "results are aggregates, and simulated records never enter learning."
)

Fit = Callable[[pl.DataFrame, list[str]], Any]


class StepRefused(RuntimeError):
    """A step that reads Test months before the analysis lock is recorded."""


# --- the three versions -------------------------------------------------------------------------


def owner_columns(feature_set: str) -> list[str]:
    return [c for c in data.columns(feature_set) if FEATURES[c].writer == "owner"]


def version_specs(feature_set: str) -> dict[str, tuple[str, list[str]]]:
    """name: (P4 data version, feature columns)."""
    every = data.columns(feature_set)
    return {
        "Full": ("full", every),
        "Clean": ("clean", every),
        "Owner-only": ("full", owner_columns(feature_set)),
    }


def kept_fit(report: Path = TUNE_REPORT) -> tuple[Fit, dict]:
    kept = json.loads(report.read_text(encoding="utf-8"))["kept_model"]

    def fit(table: pl.DataFrame, cols: list[str]):
        model = {**zoo.CANDIDATES, **zoo.BASELINES}[kept["name"]](**kept["params"])
        return model.fit(
            data.matrix(table, cols),
            table["label"].to_numpy(),
            table["learn_weight"].to_numpy(),
            cols,
        )

    return fit, kept


def fit_versions(
    learn: dict[str, pl.DataFrame], specs: dict[str, tuple[str, list[str]]], fit: Fit
) -> dict[str, Any]:
    """learn: P4 data version -> Learn table. Returns version name -> fitted model."""
    return {name: fit(learn[version], cols) for name, (version, cols) in specs.items()}


def _score(model: Any, table: pl.DataFrame, cols: list[str]) -> np.ndarray:
    return np.asarray(model.score(data.matrix(table, cols)), dtype=float)


def equal_workload_lines(
    models: dict[str, Any],
    specs: dict[str, tuple[str, list[str]]],
    tune: dict[str, pl.DataFrame],
    full_line: float,
    moment: str = MOMENT,
) -> dict[str, dict[str, float]]:
    """Each version's line, warning on the same weighted share of comparison rows at the moment
    as the Full version's line does."""

    def rows(version: str) -> pl.DataFrame:
        return tune[version].filter((pl.col("moment") == moment) & (pl.col("label") == 0))

    base = rows("full")
    w = base["prevalence_weight"].to_numpy()
    s = _score(models["Full"], base, specs["Full"][1])
    share = float(w[s >= full_line].sum() / w.sum())
    out = {"Full": {"line": float(full_line), "workload_share": share}}
    for name, (version, cols) in specs.items():
        if name == "Full":
            continue
        part = rows(version)
        line = metrics.weighted_quantile(
            _score(models[name], part, cols), part["prevalence_weight"].to_numpy(), 1 - share
        )
        out[name] = {"line": float(line), "workload_share": share}
    return out


def recall_at_line(model: Any, table: pl.DataFrame, cols: list[str], line: float) -> float | None:
    """The share of later-frozen rows at the moment with a score at or above the line."""
    rows = table.filter((pl.col("moment") == MOMENT) & (pl.col("label") == 1))
    if rows.is_empty():
        return None
    return float((_score(model, rows, cols) >= line).mean())


# --- planting -----------------------------------------------------------------------------------


def fresh_sender(*parts: object) -> str:
    """A made-up sender that has never transacted; it exists only inside this simulation."""
    digest = hashlib.sha256("|".join(map(str, ("p7 planted sender", *parts))).encode()).hexdigest()
    return hex_to_base58(digest[:40])


def plant(wallet: str, t, family: str, budget: int, tag: object = "") -> pl.DataFrame:
    """The records a stranger adds for one scenario, in the cleaned transfers' form with the
    planted-transfer marks (2.4): fresh senders, never paid by the wallet, so a deposit of at
    most 10 USDT counts as planted at t and one above it does not."""
    if family == "zero_value" or budget == 0:
        amounts: list[float] = []  # zero-value records never reach the cleaned transfers (2.4)
    elif family in ("small", METER):
        amounts = [SMALL_USDT] * (budget // SMALL_USDT)
    elif family == "large":
        n = min(LARGE_COUNT, budget // (SMALL_USDT + 1))
        amounts = [budget / n] * n if n else []
    else:
        raise ValueError(f"unknown family {family!r}")
    n = len(amounts)
    span = timedelta(days=PLANT_DAYS)
    rows = [
        {
            "ts": t - span + span * (k + 0.5) / n,
            "tx": hashlib.sha256(f"p7 {wallet} {family} {budget} {tag} {k}".encode()).hexdigest(),
            "log_index": 0,
            "src": fresh_sender(wallet, family, budget, tag, k),
            "dst": wallet,
            "amount_micro": round(a * MICRO),
            "small": a <= SMALL_USDT,
            "planted_until": None,
            "lookalike_from": None,
        }
        for k, a in enumerate(amounts)
    ]
    schema = {
        "ts": TS,
        "tx": pl.String,
        "log_index": pl.Int64,
        "src": pl.String,
        "dst": pl.String,
        "amount_micro": pl.Int64,
        "small": pl.Boolean,
        "planted_until": TS,
        "lookalike_from": TS,
    }
    return pl.DataFrame(rows, schema=schema)


def scenario_features(
    targets: pl.DataFrame, transfers: pl.DataFrame, facts: pl.DataFrame
) -> pl.DataFrame:
    """Features of every target under every scenario (no planting, each family and budget, then
    the meter's 1 to 8 payments), in one run of P4's build.compute. Each scenario's copy of a
    wallet gets its own alias, so the copies never mix. Returns obs_id, scenario, family, budget,
    version and the features."""
    cols = list(clean.COLUMNS) + list(clean.MARKS)
    mine = transfers.filter(
        pl.col("src").is_in(targets["wallet"].implode())
        | pl.col("dst").is_in(targets["wallet"].implode())
    ).select(cols)
    scenarios = [("none", 0)] + [(f, b) for f in FAMILIES for b in BUDGETS]
    scenarios += [(METER, SMALL_USDT * k) for k in range(1, METER_PAYMENTS + 1)]
    obs_rows, parts, k = [], [], 0
    for target_id, wallet, t in targets.select("obs_id", "wallet", "t").iter_rows():
        base = mine.filter((pl.col("src") == wallet) | (pl.col("dst") == wallet))
        for family, budget in scenarios:
            alias = f"{wallet}#{k}"
            renamed = base.with_columns(
                pl.when(pl.col("src") == wallet)
                .then(pl.lit(alias))
                .otherwise(pl.col("src"))
                .alias("src"),
                pl.when(pl.col("dst") == wallet)
                .then(pl.lit(alias))
                .otherwise(pl.col("dst"))
                .alias("dst"),
            )
            parts += [renamed, plant(alias, t, family, budget, k).select(cols)]
            obs_rows.append((k, alias, t, target_id, family, budget))
            k += 1
    obs = pl.DataFrame(
        obs_rows,
        schema={
            "obs_id": pl.Int64,
            "wallet": pl.String,
            "t": TS,
            "target": pl.Int64,
            "family": pl.String,
            "budget": pl.Int64,
        },
        orient="row",
    )
    rows = pl.concat(parts, how="vertical_relaxed")
    sd = clean.sides(rows, obs["wallet"].to_list())
    features = build.compute(obs.select("obs_id", "wallet", "t"), sd, facts)["features"]
    return obs.drop("wallet", "t").join(features, on="obs_id")


# --- the test -----------------------------------------------------------------------------------


def draw_targets(tune_full: pl.DataFrame, n: int, seed: int = 42) -> pl.DataFrame:
    """Comparison rows at seven days, drawn with a fixed seed."""
    pool = tune_full.filter((pl.col("moment") == MOMENT) & (pl.col("label") == 0)).select(
        "obs_id", "wallet", "t"
    )
    if pool.height <= n:
        return pool.sort("obs_id")
    return pool.sample(n, seed=seed).sort("obs_id")


def cost_to_frame(
    feats: pl.DataFrame,
    models: dict[str, Any],
    specs: dict[str, tuple[str, list[str]]],
    lines: dict[str, dict[str, float]],
) -> dict[str, Any]:
    """Per version, among the targets below its line: the share pushed over it within each budget
    (an attacker with a budget can always spend less, so the share never falls as it grows), and
    the median of each target's cheapest framing budget."""
    framed: dict[str, Any] = {}
    cost: dict[str, Any] = {}
    below_counts: dict[str, int] = {}
    for name, (version, cols) in specs.items():
        part = feats.filter(pl.col("version") == version)
        scored = part.select("target", "family", "budget").with_columns(
            pl.Series("score", _score(models[name], part, cols))
        )
        line = lines[name]["line"]
        base = scored.filter(pl.col("family") == "none")
        below = base.filter(pl.col("score") < line)["target"]
        n = below_counts[name] = below.len()
        over = scored.filter(
            pl.col("target").is_in(below.implode())
            & pl.col("family").is_in(FAMILIES)
            & (pl.col("score") >= line)
        )
        framed[name], cost[name] = {}, {}
        for family in (*FAMILIES, "any family"):
            mine = over if family == "any family" else over.filter(pl.col("family") == family)
            cheapest = mine.group_by("target").agg(pl.col("budget").min())["budget"].to_numpy()
            framed[name][family] = {
                BUDGET_LABEL[b]: (float((cheapest <= b).sum()) / n if n else None) for b in BUDGETS
            }
            costs = np.full(n, np.inf)
            costs[: len(cheapest)] = cheapest
            median = float(np.median(costs)) if n else np.inf
            cost[name][family] = NOT_REACHED if np.isinf(median) else median
    return {"targets_below_line": below_counts, "framed_share": framed, "median_cost_usdt": cost}


def meter(
    feats: pl.DataFrame, models: dict[str, Any], specs: dict[str, tuple[str, list[str]]]
) -> dict[str, list[float]]:
    """Scene 7's meter: per version, the median score of all the drawn targets after 0, 1, ...
    METER_PAYMENTS planted payments of SMALL_USDT. A median over the targets, so no target's own
    score leaves this module."""
    out: dict[str, list[float]] = {}
    for name, (version, cols) in specs.items():
        part = feats.filter(
            (pl.col("version") == version) & pl.col("family").is_in(["none", METER])
        )
        scored = part.select("budget").with_columns(
            pl.Series("score", _score(models[name], part, cols))
        )
        out[name] = [
            float(scored.filter(pl.col("budget") == SMALL_USDT * k)["score"].median())
            for k in range(METER_PAYMENTS + 1)
        ]
    return out


def summary(result: dict[str, Any], recall: dict[str, float | None]) -> dict[str, Any]:
    """The plan's test of success, as numbers: how much Clean and Owner-only cut the share framed
    at 100 USDT by any family, beside the recall each keeps at its line."""
    shares = {
        v: result["framed_share"][v]["any family"]["100 USDT"] for v in result["framed_share"]
    }
    full = shares.get("Full")
    out = {}
    for v in ("Clean", "Owner-only"):
        cut = None if not full or shares.get(v) is None else 1 - shares[v] / full
        loss = (
            None
            if recall.get("Full") is None or recall.get(v) is None
            else recall["Full"] - recall[v]
        )
        out[v] = {
            "cut_at_100_usdt": cut,
            "halved": None if cut is None else cut >= 0.5,
            "recall_loss": loss,
        }
    return out


def run(
    learn: dict[str, pl.DataFrame],
    tune: dict[str, pl.DataFrame],
    transfers: pl.DataFrame,
    facts: pl.DataFrame,
    fit: Fit,
    full_line: float,
    feature_set: str = "with_balance",
    n_targets: int = 200,
    seed: int = 42,
) -> dict[str, Any]:
    specs = version_specs(feature_set)
    models = fit_versions(learn, specs, fit)
    lines = equal_workload_lines(models, specs, tune, full_line)
    recall = {
        name: recall_at_line(models[name], tune[version], cols, lines[name]["line"])
        for name, (version, cols) in specs.items()
    }
    targets = draw_targets(tune["full"], n_targets, seed)
    feats = scenario_features(targets, transfers, facts)
    result = cost_to_frame(feats, models, specs, lines)
    return {
        "moment": MOMENT,
        "targets_drawn": targets.height,
        "versions": {
            name: {
                "data": version,
                "features": len(cols),
                **lines[name],
                "recall_at_line": recall[name],
                "targets_below_line": result["targets_below_line"][name],
            }
            for name, (version, cols) in specs.items()
        },
        "framed_share": result["framed_share"],
        "median_cost_usdt": result["median_cost_usdt"],
        "success_test": summary(result, recall),
        "meter": {"payment_usdt": SMALL_USDT, "median_score": meter(feats, models, specs)},
        "rules": RULES,
    }


def _split(test: bool, lock: Path, progress: Path) -> str:
    if test and not build.lock_recorded(lock, progress):
        raise StepRefused(
            "Test months stay shut until the analysis lock is recorded (plan 6.6); "
            "run without --test"
        )
    return "test" if test else "tune"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.evaluate.framing")
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--targets", type=int, default=200)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    split = _split(args.test, build.LOCK, build.PROGRESS)
    from frostline import kg
    from frostline.registry import locked

    # The Test months read the registry and evidence graph as locked (plan 6.6).
    registry = locked.ensure() if args.test else build.REGISTRY
    edges = locked.edges() if args.test else kg.load_edges()
    fit, kept = kept_fit()
    learn = {v: data.table("learn", v, registry=registry) for v in ("full", "clean")}
    tune = {v: data.table(split, v, registry=registry) for v in ("full", "clean")}
    report = run(
        learn,
        tune,
        pl.read_parquet(clean.OUT / "transfers.parquet"),
        build.local_facts(edges),
        fit,
        kept["line"],
        kept["feature_set"],
        args.targets,
    )
    out = {f"cost_to_frame_{split}": report}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    old = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.is_file() else {}
    REPORT.write_text(json.dumps({**old, **out}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
