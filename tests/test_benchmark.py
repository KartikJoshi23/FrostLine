"""P2: the Zenodo benchmark (plan 6.1 steps 1 and 2) and the bootstrap over batches (6.4), on
made-up files shaped like the Zenodo 24031003 download. No address here is a real wallet. The
last test reads the real download where it is on the laptop, and is skipped where it is not."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import polars as pl
import pytest
from sklearn.metrics import roc_auc_score

from frostline.evaluate import benchmark, bootstrap
from frostline.tron import bigquery_form, is_address
from p4world import addr, utc

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}")
TS = pl.Datetime("ns", "UTC")


# --- The bootstrap over batches ----------------------------------------------------------------


def test_rows_of_one_batch_share_a_unit_and_other_rows_have_their_own():
    assert bootstrap.unit_ids([None, 5, 5, None, 7, 5]).tolist() == [0, 1, 1, 2, 3, 1]


def test_weights_from_unit_counts_equal_drawing_the_rows_that_often():
    rng = np.random.default_rng(1)
    y, p, w = rng.integers(0, 2, 300), rng.random(300), rng.integers(0, 4, 300)
    for fn in bootstrap.METRICS.values():
        assert fn(y, p, sample_weight=w) == pytest.approx(fn(np.repeat(y, w), np.repeat(p, w)))


def test_the_paired_bootstrap():
    rng = np.random.default_rng(2)
    y = rng.integers(0, 2, 400)
    good, weak = y + rng.random(400), rng.random(400)
    units = bootstrap.unit_ids([i // 4 if i % 2 else None for i in range(400)])
    models = {"good": good, "same": good.copy(), "weak": weak}
    r = bootstrap.paired(y, models, units, n=200)
    assert (r["resamples"], r["rows"], r["units"]) == (200, 400, 300)
    assert r["changes"]["same"]["auroc"] == {"value": 0.0, "low": 0.0, "high": 0.0}
    assert r["changes"]["weak"]["auroc"]["high"] < 0
    for model in models:
        for m in bootstrap.METRICS:
            v = r["models"][model][m]
            assert v["low"] <= v["value"] <= v["high"]
    assert r == bootstrap.paired(y, models, units, n=200)  # the same resamples every run
    with pytest.raises(ValueError):
        bootstrap.paired(np.ones(10), {"one": rng.random(10)}, np.arange(10), n=5)


def test_the_number_of_resamples_comes_from_the_plan():
    assert bootstrap.resamples() == 1000


# --- Made-up files shaped like the download ----------------------------------------------------


def made_up_table(n_frozen: int = 150, n_normal: int = 200, seed: int = 7) -> pl.DataFrame:
    """26 columns in the download's order. Frozen wallets as 'T...' text and normals in the '0x'
    form, as in the download (L10)."""
    rng = np.random.default_rng(seed)
    label = np.r_[np.ones(n_frozen, dtype=np.int64), np.zeros(n_normal, dtype=np.int64)]
    n = len(label)
    seconds = rng.uniform(utc(2025, 1, 1).timestamp(), utc(2026, 10, 1).timestamp(), n)
    in_value = rng.lognormal(8 + 1.5 * label, 1.5)
    passthrough = rng.uniform(0, 1.1, n) * np.where(label == 1, 0.6, 1.0)
    out_value = in_value * passthrough
    n_in, n_out = rng.integers(1, 60, n), rng.integers(0, 60, n)
    n_tx = n_in + n_out
    dust_in = rng.integers(0, 5, n)
    balance = in_value - out_value
    released = (label == 1) & (rng.random(n) < 0.1)
    address = [addr(10_000 + i) for i in range(n_frozen)] + [
        bigquery_form(addr(20_000 + i)) for i in range(n_normal)
    ]
    return pl.DataFrame(
        {
            "address": address,
            "in_value": in_value,
            "out_value": out_value,
            "balance_at_freeze": balance,
            "passthrough": passthrough,
            "n_tx": n_tx,
            "n_in": n_in,
            "n_out": n_out,
            "n_senders": rng.integers(1, 30, n),
            "n_receivers": rng.integers(0, 30, n),
            "mean_tx": (in_value + out_value) / n_tx,
            "median_tx": rng.lognormal(6 + label, 1),
            "max_tx": rng.lognormal(9 + label, 1),
            "std_tx": rng.lognormal(7, 1, n),
            "active_days": rng.uniform(0, 600, n),
            "tx_per_day": rng.uniform(0, 5, n),
            "hours_last_tx_to_freeze": rng.uniform(0, 2000, n),
            "dust_in": dust_in,
            "n_in_all": n_in + dust_in,
            "dust_in_frac": dust_in / (n_in + dust_in),
            "round_frac": rng.uniform(0, 0.5, n) + 0.2 * label,
            "later_unfrozen": released.astype(np.int64),
            "balance_reliable": balance >= -1,
            "balance_at_freeze_clipped": np.clip(balance, 0, None),
            "frozen_time": (seconds * 1e9).astype(np.int64),
            "label": label,
        }
    ).with_columns(pl.col("frozen_time").cast(pl.Datetime("ns")).dt.replace_time_zone("UTC"))


def write_checksums(folder: Path, path: Path) -> None:
    lines = [
        f"{hashlib.md5((folder / f).read_bytes()).hexdigest()}  data/raw/{folder.name}/{f}"
        for f in benchmark.FILES.values()
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture(scope="module")
def zenodo(tmp_path_factory) -> SimpleNamespace:
    """A made-up download whose claims and saved scores are the rebuilt model's own, so that
    every comparison should agree."""
    root = tmp_path_factory.mktemp("zenodo")
    folder = root / "zenodo_24031003"
    folder.mkdir()
    table = made_up_table()
    table.write_parquet(folder / benchmark.FILES["table"])
    loaded, features = benchmark.load(folder)
    train, test = benchmark.split(loaded)
    got, behavioral, _ = benchmark.rebuild(train, test, benchmark.feature_sets(features))
    saved = (test["label"] == 1) & test["balance_reliable"]
    test.filter(saved).select("address", "frozen_time").with_columns(
        pl.Series("score", behavioral[saved.to_numpy()]),
        pl.lit(1.0).alias("recoverable"),
    ).write_parquet(folder / benchmark.FILES["scores"])
    summary = {
        "dataset": {
            "total": table.height,
            "illicit": int(table["label"].sum()),
            "normal": int((table["label"] == 0).sum()),
        },
        "temporal_split": {"cutoff": "2026-01-01", "train": train.height, "test": test.height},
        "detection": {name: round(value, 3) for name, value in got.items()},
    }
    (folder / benchmark.FILES["summary"]).write_text(json.dumps(summary), encoding="utf-8")
    checksums = root / "checksums.md5"
    write_checksums(folder, checksums)
    frozen = table.filter(pl.col("label") == 1)["address"].to_list()
    registry = root / "wallets.parquet"
    pl.DataFrame(
        {"wallet": frozen, "batch_id": [i // 3 if i < 90 else None for i in range(len(frozen))]},
        schema={"wallet": pl.String, "batch_id": pl.Int64},
    ).write_parquet(registry)
    report = benchmark.run(folder, checksums, registry, resamples=50)
    return SimpleNamespace(
        root=root, folder=folder, checksums=checksums, registry=registry, report=report
    )


# --- The benchmark -----------------------------------------------------------------------------


def test_the_files_must_be_the_published_download(zenodo, tmp_path):
    sha = benchmark.verify(zenodo.folder, zenodo.checksums)
    assert set(sha) == set(benchmark.FILES.values()) and all(len(v) == 64 for v in sha.values())
    changed = tmp_path / "zenodo_24031003"
    changed.mkdir()
    for f in benchmark.FILES.values():
        (changed / f).write_bytes((zenodo.folder / f).read_bytes())
    (changed / benchmark.FILES["summary"]).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="differs"):
        benchmark.verify(changed, zenodo.checksums)
    partial = tmp_path / "checksums.md5"
    kept = [s for s in zenodo.checksums.read_text().splitlines() if "recoverable" not in s]
    partial.write_text("\n".join(kept), encoding="utf-8")
    with pytest.raises(ValueError, match="no published checksum"):
        benchmark.verify(zenodo.folder, partial)


def test_step_2_removes_exactly_the_features_that_rebuild_the_balance(zenodo):
    table, features = benchmark.load(zenodo.folder)
    sets = benchmark.feature_sets(features)
    assert [len(sets[k]) for k in ("full", "behavioral", "without_balance_rebuild")] == [21, 18, 15]
    assert set(sets["behavioral"]) - set(sets["without_balance_rebuild"]) == set(benchmark.REBUILD)
    assert not set(benchmark.AT_FREEZE) & set(sets["behavioral"])
    assert not set(benchmark.NOT_FEATURES) & set(sets["full"])
    # Addresses are read in one format and never used as a feature (L10).
    assert table["address"].map_elements(is_address, return_dtype=pl.Boolean).all()


def test_the_split_and_the_counts(zenodo):
    s = zenodo.report["split"]
    assert s["matches_summary"] and s["reference_time_before"] == "2026-01-01"
    assert s["train"]["rows"] + s["test"]["rows"] == 350
    assert s["train"]["frozen"] + s["test"]["frozen"] == 150


def test_the_claims_and_the_saved_scores_are_compared(zenodo):
    step_1 = zenodo.report["step_1"]
    assert [c["name"] for c in step_1["claims"]] == list(benchmark.CLAIMS)
    assert all(c["same_to_three_decimals"] for c in step_1["claims"])
    saved = step_1["authors_saved_scores"]
    assert saved["matched_rows"] == saved["saved_rows"] > 0
    assert saved["max_abs_difference"] == 0 and saved["spearman"] == 1
    assert all(n["saved"] == n["rebuilt"] for n in saved["at_or_above"].values())
    assert benchmark.reproduced(zenodo.report)


def test_only_the_reported_aucs_decide_whether_the_benchmark_was_rebuilt(zenodo):
    report = copy.deepcopy(zenodo.report)
    f1 = next(c for c in report["step_1"]["claims"] if c["name"] == "behavioral_f1")
    f1["same_to_three_decimals"] = False
    assert benchmark.reproduced(report)
    auc = next(c for c in report["step_1"]["claims"] if c["name"] == "behavioral_auc")
    auc["same_to_three_decimals"] = False
    assert not benchmark.reproduced(report)


def test_both_steps_carry_batch_bootstrap_intervals(zenodo):
    r = zenodo.report
    b = r["bootstrap"]
    assert b["resamples"] == 50 and b["frozen_test_rows_in_a_batch"] > 0
    # Frozen wallets of one batch share a unit; every other test row is a unit of its own.
    assert b["units"] == b["batches"] + b["rows"] - b["frozen_test_rows_in_a_batch"]
    for step in ("step_1", "step_2"):
        for m in ("auroc", "auprc"):
            assert r[step][m]["low"] <= r[step][m]["value"] <= r[step][m]["high"]
    assert r["step_2"]["removed"] == list(benchmark.REBUILD)
    change = r["step_2"]["change_from_step_1"]["auroc"]
    assert change["value"] == pytest.approx(
        r["step_2"]["auroc"]["value"] - r["step_1"]["auroc"]["value"], abs=1e-6
    )


def test_the_report_holds_no_address_and_is_the_same_every_run(zenodo, tmp_path):
    path = tmp_path / "p2_benchmark.json"
    benchmark.write_report(zenodo.report, path)
    assert b"\r\n" not in path.read_bytes()  # the same bytes on every laptop, as git stores it
    assert not ADDRESS.search(path.read_text(encoding="utf-8"))
    assert benchmark.read_report(path) == zenodo.report
    again = benchmark.run(zenodo.folder, zenodo.checksums, zenodo.registry, resamples=50)
    assert again == zenodo.report


# --- The real download, where it is on this laptop ---------------------------------------------


@pytest.mark.skipif(
    not (benchmark.FOLDER / benchmark.FILES["table"]).is_file(),
    reason="the Zenodo 24031003 files are not on this laptop",
)
def test_the_reported_auc_is_rebuilt_from_the_download():
    benchmark.verify()
    table, features = benchmark.load()
    train, test = benchmark.split(table)
    assert (train.height, test.height) == (7878, 8583)
    behavioral = benchmark.feature_sets(features)["behavioral"]
    p = benchmark.scores(benchmark.gradient_boosting(), train, test, behavioral)
    assert round(roc_auc_score(test["label"].to_numpy(), p), 3) == 0.965
