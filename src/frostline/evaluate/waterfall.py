"""P5: steps 3 to 7 of the AUC waterfall (plan 6.1), after P2's steps 1 and 2.

    uv run python -m frostline.evaluate.waterfall    # refused until the analysis lock is recorded

The waterfall keeps the Zenodo benchmark's model and split (evaluate.benchmark: trained on
reference times before 1 January 2026, tested on the rest) and its features without those that
rebuild the balance (P2's step 2), but rebuilds the features from FrostLine's own cleaned pull so
that one thing can change at a time:

- step 2 on our pull: the authors' features at the authors' cut (the freeze), their 0.01 USDT
  dust rule, their frozen wallets and normals (the anchor; it differs from P2's step 2 only by
  the data source);
- step 3: cut at the public vote, S minus 1 hour (plan 2.6, L1);
- step 4: our cleaning (2.4) instead of the dust rule: planted transfers left out at t;
- step 5: the normals replaced by Set A at the same moment, then by Set B (2.5);
- step 6: each batch's learning weight capped at that of 25 wallets (2.7);
- step 7: moved to seven and to thirty days before S.

Each step is reported cumulatively and, because order matters, also alone on the anchor (6.1).

The test rows are 2026 rows, inside FrostLine's Test months, and steps 3 to 7 use our own pull, so
the run waits for the analysis lock like any other Test result (6.6, L14). Features follow the
authors' notebook (cell 15): sizes, counts, timing, dust and round amounts over every transfer
before the cut since 1 January 2024. Counts and metrics only leave this module.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import polars as pl
from sklearn.metrics import roc_auc_score

from frostline.clean import transfers as clean
from frostline.evaluate import benchmark
from frostline.features import build

DUST = 0.01
MICRO = clean.MICRO
FEATURES = (
    "n_tx",
    "n_in",
    "n_out",
    "n_senders",
    "n_receivers",
    "mean_tx",
    "median_tx",
    "max_tx",
    "std_tx",
    "active_days",
    "tx_per_day",
    "dust_in",
    "n_in_all",
    "dust_in_frac",
    "round_frac",
)


def zenodo_features(sd: pl.DataFrame, cuts: pl.DataFrame, rule: str = "dust") -> pl.DataFrame:
    """key plus the benchmark's 15 features without the balance (P2, step 2), for each row of
    cuts (key, wallet, cut), from every transfer of the wallet before its cut. rule "dust" leaves
    out transfers under 0.01 USDT from sizes and flows, as the authors did; "clean" leaves out the
    transfers that count as planted at the cut (2.4) instead."""
    rows = cuts.join(sd, on="wallet").filter(pl.col("ts") < pl.col("cut"))
    usdt = pl.col("amount_micro") / MICRO
    if rule == "dust":
        real = usdt >= DUST
    else:
        real = ~(pl.col("inbound") & clean.planted_at(pl.col("cut")))
    rows = rows.with_columns(usdt.alias("usdt"), real.alias("real"))
    r = pl.col("real")
    inbound = pl.col("inbound")
    agg = rows.group_by("key").agg(
        r.sum().alias("n_tx"),
        (r & inbound).sum().alias("n_in"),
        (r & ~inbound).sum().alias("n_out"),
        pl.col("cp").filter(r & inbound).n_unique().alias("n_senders"),
        pl.col("cp").filter(r & ~inbound).n_unique().alias("n_receivers"),
        pl.col("usdt").filter(r).mean().alias("mean_tx"),
        pl.col("usdt").filter(r).median().alias("median_tx"),
        pl.col("usdt").filter(r).max().alias("max_tx"),
        pl.col("usdt").filter(r).std().alias("std_tx"),
        (
            (pl.col("ts").filter(r).max() - pl.col("ts").filter(r).min()).dt.total_milliseconds()
            / 86_400_000
        ).alias("active_days"),
        (inbound & (pl.col("usdt") < DUST)).sum().alias("dust_in"),
        inbound.sum().alias("n_in_all"),
        ((pl.col("usdt") % 100 == 0) & r).sum().alias("_round"),
    )
    return (
        cuts.select("key")
        .join(agg, on="key", how="left")
        .with_columns(
            pl.when(pl.col("active_days") > 0)
            .then(pl.col("n_tx") / pl.col("active_days"))
            .alias("tx_per_day"),
            pl.when(pl.col("n_in_all") > 0)
            .then(pl.col("dust_in") / pl.col("n_in_all"))
            .alias("dust_in_frac"),
            pl.when(pl.col("n_tx") > 0).then(pl.col("_round") / pl.col("n_tx")).alias("round_frac"),
        )
        .select("key", *[pl.col(f).cast(pl.Float64).fill_null(0.0) for f in FEATURES])
    )


def auroc(frame: pl.DataFrame, weights: str | None = None) -> dict:
    """The benchmark's model on one step's rows (key, label, ref, features): trained on reference
    times before 1 January 2026, tested on the rest."""
    train = frame.filter(pl.col("ref") < benchmark.CUTOFF)
    test = frame.filter(pl.col("ref") >= benchmark.CUTOFF)
    if train["label"].n_unique() < 2 or test["label"].n_unique() < 2:
        return {"auroc": None, "train": train.height, "test": test.height}
    model = benchmark.gradient_boosting()
    w = train[weights].to_numpy() if weights else None
    model.fit(train.select(FEATURES).to_numpy(), train["label"].to_numpy(), sample_weight=w)
    p = model.predict_proba(test.select(FEATURES).to_numpy())[:, 1]
    return {
        "auroc": round(float(roc_auc_score(test["label"].to_numpy(), p)), 4),
        "train": train.height,
        "test": test.height,
        "frozen_test": int(test["label"].sum()),
    }


def _with(frame: pl.DataFrame, feats: pl.DataFrame) -> pl.DataFrame:
    return frame.join(feats, on="key", how="inner")


def rows(
    sd: pl.DataFrame,
    positives: pl.DataFrame,
    comparisons: pl.DataFrame,
    cut_column: str,
    rule: str,
) -> pl.DataFrame:
    """One step's table: positives (wallet, ref and the cut columns) and comparisons (wallet,
    ref, cut), with label, ref, batch weight and features."""
    pos = positives.select(
        "wallet", "ref", pl.col(cut_column).alias("cut"), "learn_weight"
    ).with_columns(pl.lit(1).alias("label"))
    neg = comparisons.select("wallet", "ref", "cut").with_columns(
        pl.lit(1.0).alias("learn_weight"), pl.lit(0).alias("label")
    )
    frame = pl.concat([pos, neg], how="vertical_relaxed").with_row_index("key")
    return _with(frame, zenodo_features(sd, frame.select("key", "wallet", "cut"), rule))


def run(
    sd: pl.DataFrame,
    positives: pl.DataFrame,
    normals: pl.DataFrame,
    set_a: dict[str, pl.DataFrame],
    set_b: dict[str, pl.DataFrame],
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> dict:
    """Steps 2 (on our pull) to 7, cumulative and alone.

    positives: wallet, ref (the authors' reference time), freeze (first freeze), s_at and
    learn_weight (batch cap, 2.7). normals: wallet, ref, cut (the authors' reference time).
    set_a and set_b map a moment ("1h", "7d", "30d") to comparison rows (wallet, ref, cut), where
    ref and cut are the moment t of their case."""
    if not build.lock_recorded(lock, progress):
        raise PermissionError(
            "waterfall steps 3 to 7 score 2026 rows of our own pull: they wait for the analysis "
            "lock (plan 6.6)"
        )
    hour = timedelta(hours=1)
    pos = positives.with_columns(
        (pl.col("s_at") - hour).alias("cut_1h"),
        (pl.col("s_at") - timedelta(days=7)).alias("cut_7d"),
        (pl.col("s_at") - timedelta(days=30)).alias("cut_30d"),
    )

    def step(cut="freeze", rule="dust", comparison=None, moment="1h", cap=False):
        comp = normals if comparison is None else comparison[moment]
        frame = rows(sd, pos, comp, cut, rule)
        return auroc(frame, "learn_weight" if cap else None)

    cumulative = {
        "2_on_our_pull": step(),
        "3_cut_at_the_vote": step("cut_1h"),
        "4_cleaning": step("cut_1h", "clean"),
        "5a_set_a": step("cut_1h", "clean", set_a),
        "5b_set_b": step("cut_1h", "clean", set_b),
        "6_batch_cap": step("cut_1h", "clean", set_b, cap=True),
        "7a_seven_days": step("cut_7d", "clean", set_b, "7d", cap=True),
        "7b_thirty_days": step("cut_30d", "clean", set_b, "30d", cap=True),
    }
    alone = {
        "3_cut_at_the_vote": cumulative["3_cut_at_the_vote"],
        "4_cleaning": step(rule="clean"),
        "5a_set_a": step(comparison=set_a),
        "5b_set_b": step(comparison=set_b),
        "6_batch_cap": step(cap=True),
    }
    return {"cumulative": cumulative, "alone": alone}


def assemble(
    table: pl.DataFrame,
    registry: pl.DataFrame,
    obs: pl.DataFrame,
    set_b_pairs: pl.DataFrame,
    moments=("1h", "7d", "30d"),
) -> tuple[pl.DataFrame, pl.DataFrame, dict, dict]:
    """positives, normals, set_a and set_b for run(), from the Zenodo table (benchmark.load),
    the registry and P4's observations and Set B pairs."""
    from frostline.config import settings

    cap = float(settings()["rules"]["batch_weight_cap"])
    sizes = registry.filter(pl.col("batch_id").is_not_null()).group_by("batch_id").len("size")
    positives = (
        table.filter(pl.col("label") == 1)
        .select(pl.col("address").alias("wallet"), pl.col("frozen_time").alias("ref"))
        .join(
            registry.select(
                "wallet",
                "batch_id",
                pl.col("first_freeze_at").alias("freeze"),
                pl.col("first_vote_at").alias("s_at"),
            ),
            on="wallet",
        )
        .join(sizes, on="batch_id", how="left")
        .filter(pl.col("s_at").is_not_null() & pl.col("freeze").is_not_null())
        .with_columns(
            pl.min_horizontal(pl.lit(1.0), cap / pl.col("size").fill_null(1)).alias("learn_weight")
        )
        .with_columns(pl.col("ref").cast(pl.Datetime("us", "UTC")))
    )
    normals = table.filter(pl.col("label") == 0).select(
        pl.col("address").alias("wallet"),
        pl.col("frozen_time").cast(pl.Datetime("us", "UTC")).alias("ref"),
        pl.col("frozen_time").cast(pl.Datetime("us", "UTC")).alias("cut"),
    )
    cases = obs.filter(pl.col("group") == "frozen").join(
        positives.select("wallet"), on="wallet", how="semi"
    )
    set_a, set_b = {}, {}
    for m in moments:
        ids = cases.filter(pl.col("moment") == m).select(pl.col("obs_id").alias("case_obs_id"))
        a = obs.filter(pl.col("group") == "set_a").join(ids, on="case_obs_id", how="semi")
        set_a[m] = a.select("wallet", pl.col("t").alias("ref"), pl.col("t").alias("cut"))
        b = set_b_pairs.join(ids, on="case_obs_id", how="semi").join(obs, on="obs_id")
        set_b[m] = b.select("wallet", pl.col("t").alias("ref"), pl.col("t").alias("cut"))
    return positives, normals, set_a, set_b


REPORT = build.ROOT / "reports" / "p5_waterfall.json"


def main() -> int:
    import json

    if not build.lock_recorded():
        print("refused: waterfall steps 3 to 7 wait for the analysis lock (plan 6.6)")
        return 1
    from frostline.registry import locked

    table, _ = benchmark.load()
    registry = pl.read_parquet(locked.ensure())  # as locked; the daily list refreshes its own
    obs = pl.read_parquet(build.OUT / "observations.parquet")
    pairs = pl.read_parquet(build.OUT / "set_b.parquet")
    positives, normals, set_a, set_b = assemble(table, registry, obs, pairs)
    groups = [positives, normals, *set_a.values(), *set_b.values()]
    wallets = pl.concat([g["wallet"] for g in groups]).unique().to_list()
    sd = clean.sides(pl.read_parquet(clean.OUT / "transfers.parquet"), wallets)
    report = run(sd, positives, normals, set_a, set_b)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report["cumulative"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
