"""Exploratory, after the analysis lock: the published benchmark's method and FrostLine's locked
model scored on the same rows. Added 8 December 2026. It is not part of the locked plan, so it is
labelled exploratory wherever it is shown (plan 6.6).

The waterfall (plan 6.1) shows the Early Detection model falling from 0.965 to 0.871 under a fair
test, and the Test step gives FrostLine's model 0.851 against Set B at seven days, but the two
are measured on different rows. This puts both on the same rows:

- rows: the later-frozen wallets of the Early Detection table whose reference time is in 2026
  and whose seven-day observation is scored in FrostLine's Test split, each with its scored
  comparison wallets (Set B, and separately Set A), seven days before the vote;
- the benchmark's model learns as in waterfall step 7a (its rows before 1 January 2026, our
  cleaning, the batch cap) on the benchmark's 15 features;
- FrostLine's model is the locked LightGBM file (with balance), checked against its SHA-256 in
  the lock. It learned on the Learn months only, so it has seen none of these rows;
- AUROC on the identical rows, with paired 95% intervals from resampling bootstrap units (a
  freeze batch for frozen rows, a wallet otherwise).

Counts and metrics only leave this module.
"""

from __future__ import annotations

import json
import time
from datetime import timedelta

import joblib
import numpy as np
import polars as pl
from sklearn.metrics import roc_auc_score

from frostline.clean import transfers as clean
from frostline.evaluate import benchmark, waterfall
from frostline.features import build
from frostline.models import data, p5

REPORT = build.ROOT / "reports" / "p5_side_by_side.json"
MODEL = "lightgbm-with_balance.joblib"
MOMENT = "7d"
RESAMPLES = 1000
SEED = 20261208


def _interval(values: list[float], point: float) -> dict:
    low, high = np.percentile(values, [2.5, 97.5])
    return {"value": round(point, 6), "low": round(float(low), 6), "high": round(float(high), 6)}


def paired(y: np.ndarray, a: np.ndarray, b: np.ndarray, units: np.ndarray, n: int = RESAMPLES):
    """AUROC of scores a and of scores b on the same rows, and b minus a, each with a 95%
    interval from resampling bootstrap units with replacement."""
    rng = np.random.default_rng(SEED)
    _, idx = np.unique(units, return_inverse=True)
    order = np.argsort(idx, kind="stable")
    starts = np.searchsorted(idx[order], np.arange(idx.max() + 2))
    groups = [order[starts[k] : starts[k + 1]] for k in range(idx.max() + 1)]
    da, db, dd = [], [], []
    for _ in range(n):
        rows = np.concatenate([groups[k] for k in rng.integers(0, len(groups), len(groups))])
        yy = y[rows]
        if yy.min() == yy.max():
            continue
        va, vb = roc_auc_score(yy, a[rows]), roc_auc_score(yy, b[rows])
        da.append(va)
        db.append(vb)
        dd.append(vb - va)
    pa, pb = float(roc_auc_score(y, a)), float(roc_auc_score(y, b))
    return {
        "published_method": _interval(da, pa),
        "frostline": _interval(db, pb),
        "difference": _interval(dd, pb - pa),
        "resamples": len(dd),
    }


def compare(sd, positives, comparison, test, cases, members, ours) -> dict:
    """Both models on the cases and their members, the benchmark's model learning as in 7a."""
    pos = positives.with_columns((pl.col("s_at") - timedelta(days=7)).alias("cut_7d"))
    learn = waterfall.rows(sd, pos, comparison, "cut_7d", "clean").filter(
        pl.col("ref") < benchmark.CUTOFF
    )
    model = benchmark.gradient_boosting()
    model.fit(
        learn.select(waterfall.FEATURES).to_numpy(),
        learn["label"].to_numpy(),
        sample_weight=learn["learn_weight"].to_numpy(),
    )
    keep = members.select(pl.col("case_obs_id").unique().alias("obs_id"))
    rows = pl.concat(
        [cases.join(keep, on="obs_id", how="semi").select("obs_id"), members.select("obs_id")]
    ).unique(maintain_order=True)
    frame = (
        rows.join(test, on="obs_id", how="inner")
        .with_row_index("key")
        .with_columns(pl.col("t").alias("cut"))
    )
    theirs = [f"published_{f}" for f in waterfall.FEATURES]
    feats = waterfall.zenodo_features(sd, frame.select("key", "wallet", "cut"), "clean")
    frame = frame.join(
        feats.rename(dict(zip(waterfall.FEATURES, theirs, strict=True))), on="key", how="inner"
    )
    y = frame["label"].to_numpy()
    published = model.predict_proba(frame.select(theirs).to_numpy())[:, 1]
    frostline = ours.score(data.matrix(frame, data.columns("with_balance")))
    out = {
        "rows": frame.height,
        "frozen": int(y.sum()),
        "comparison": int((y == 0).sum()),
        "learn_rows_published_method": learn.height,
    }
    out.update(paired(y, published, frostline, frame["unit"].to_numpy()))
    return out


def main() -> int:
    if not build.lock_recorded():
        print("refused: this scores Test rows and waits for the analysis lock (plan 6.6)")
        return 1
    from frostline.registry import locked

    started = time.time()
    p5.check_model_files(p5.MODELS, [MODEL], build.LOCK)
    ours = joblib.load(p5.MODELS / MODEL)
    table, _ = benchmark.load()
    registry = pl.read_parquet(locked.ensure())
    obs = pl.read_parquet(build.OUT / "observations.parquet")
    pairs = pl.read_parquet(build.OUT / "set_b.parquet")
    positives, _, set_a, set_b = waterfall.assemble(table, registry, obs, pairs, (MOMENT,))
    test = data.table("test", p5.MAIN_VERSION)
    later = positives.filter(pl.col("ref") >= benchmark.CUTOFF).select("wallet")
    cases = test.filter((pl.col("label") == 1) & (pl.col("moment") == MOMENT)).join(
        later, on="wallet", how="semi"
    )
    ids = cases.select(pl.col("obs_id").alias("case_obs_id"))
    scored = test.select("obs_id")
    members_b = pairs.join(ids, on="case_obs_id").join(scored, on="obs_id", how="semi")
    members_a = (
        test.filter((pl.col("label") == 0) & (pl.col("moment") == MOMENT))
        .join(ids, on="case_obs_id", how="semi")
        .select("obs_id", "case_obs_id")
    )
    groups = [positives, set_a[MOMENT], set_b[MOMENT]]
    wallets = pl.concat([g["wallet"] for g in groups]).unique().to_list()
    sd = clean.sides(pl.read_parquet(clean.OUT / "transfers.parquet"), wallets)
    report = {
        "exploratory": "added after the analysis lock on 8 December 2026; not in the locked plan",
        "moment": MOMENT,
        "model_file": MODEL,
        "model_file_matches_lock": True,
        "set_b": compare(sd, positives, set_b[MOMENT], test, cases, members_b, ours),
        "set_a": compare(sd, positives, set_a[MOMENT], test, cases, members_a, ours),
        "seconds": round(time.time() - started),
    }
    REPORT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
