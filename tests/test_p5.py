"""P5 end to end on the made-up world of tests/p4world.py: the Tune step before the lock, and the
Test step, which refuses until the lock is recorded. No address here is a real wallet."""

from __future__ import annotations

import hashlib
import json
import re
from types import SimpleNamespace

import pytest

from frostline.config import settings
from frostline.evaluate import checks, replay
from frostline.models import p5, zoo

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}")


@pytest.fixture(scope="module")
def tuned(p4, tmp_path_factory):
    """One quick Tune run: one setting per candidate, one seed for the network."""
    root = tmp_path_factory.mktemp("p5")
    mp = pytest.MonkeyPatch()
    mp.setattr(
        zoo,
        "GRID",
        {
            "logistic": [{"C": 1.0}],
            "lightgbm": [{"num_leaves": 15}],
            "mlp": [{"weight_decay": 1e-4}],
        },
    )
    mp.setattr(zoo, "SEEDS", (0,))
    mp.setattr(zoo.MLP, "MIN_STEPS", 200)
    report = p5.tune(
        out_dir=p4.out,
        transfers_dir=p4.transfers_dir,
        registry_path=p4.registry_path,
        edges=p4.edges,
        models_dir=root / "models",
        mlflow_dir=root / "mlflow",
    )
    path = root / "p5_tune.json"
    p5.write_report(report, path)
    yield SimpleNamespace(root=root, report=report, path=path)
    mp.undo()


def common(p4) -> dict:
    return {
        "out_dir": p4.out,
        "transfers_dir": p4.transfers_dir,
        "registry_path": p4.registry_path,
        "edges": p4.edges,
    }


def test_tune_keeps_a_model_and_sets_its_line_and_the_screen(tuned):
    r = tuned.report
    kept = r["kept_model"]
    assert kept["name"] in zoo.CANDIDATES and kept["feature_set"] == "with_balance"
    assert isinstance(kept["line"], float)
    assert r["screen"]["choice"] in replay.SCREEN
    assert r["rules"]["per_month"] == settings()["warnings"]["per_month"]
    assert set(r["tune_replay"]) >= set(zoo.CANDIDATES) | set(zoo.BASELINES)
    # Each candidate's line gives at most 1,000 warnings a month, network-wide.
    assert all(v["per_month"] <= r["rules"]["per_month"] for v in r["tune_replay"].values())
    best = max(r["tune_replay"][n]["right"] for n in zoo.CANDIDATES)
    assert r["tune_replay"][kept["name"]]["right"] == best
    assert set(r["settings"]) == {"with_balance", "without_balance_near", "without_balance_early"}


def test_tune_writes_fingerprinted_models_and_no_address(tuned):
    for name, sha in tuned.report["model_sha256"].items():
        assert hashlib.sha256((tuned.root / "models" / name).read_bytes()).hexdigest() == sha
    assert not ADDRESS.search(tuned.path.read_text(encoding="utf-8"))


def test_mlflow_records_every_fit(tuned):
    import mlflow

    mlflow.set_tracking_uri(f"sqlite:///{(tuned.root / 'mlflow' / 'mlflow.db').as_posix()}")
    runs = mlflow.search_runs(experiment_names=["p5"])
    assert len(runs) == 3 * len(zoo.CANDIDATES)  # one setting each, in three feature sets
    assert {"tags.code_version", "tags.sha256_features_learn", "metrics.tune_auprc_7d"} <= set(
        runs.columns
    )


def test_the_test_step_waits_for_the_lock(p4, tuned, tmp_path):
    with pytest.raises(PermissionError):
        p5.test(
            **common(p4),
            models_dir=tuned.root / "models",
            tune_report=tuned.path,
            lock=tmp_path / "analysis-lock.md",
            progress=p4.progress,
        )


def test_the_test_step_after_the_lock(p4, tuned, tmp_path):
    lock = tmp_path / "analysis-lock.md"
    lock.write_text("# Analysis lock (made-up world)\n", encoding="utf-8")
    progress = tmp_path / "progress.md"
    progress.write_text(f"Lock {hashlib.sha256(lock.read_bytes()).hexdigest()}\n", encoding="utf-8")
    r = p5.test(
        **common(p4),
        models_dir=tuned.root / "models",
        tune_report=tuned.path,
        lists_path=tmp_path / "no_lists.parquet",
        lock=lock,
        progress=progress,
        n=50,
        permutations=50,
    )
    assert r["verdict"]["verdict"] in (*checks.VERDICTS, None)
    assert set(r["check_1_real_by_moment"]) <= {"1h", "1d", "3d", "7d", "14d", "30d", "60d", "90d"}
    assert {"checklist", "single_number"} <= set(r["check_2_better"])
    assert str(checks.yield_line()) in r["check_3_useful"]["by_threshold"]
    variants = r["check_4_strong"]["variants"]
    assert set(variants) == {
        "without_released_wallets",
        "without_listed_wallets",
        "without_the_largest_batches",
        "without_balance_features",
        "clean_version",
    }
    assert set(r["check_4_strong"]["quarters"]) == {"Q1", "Q2", "Q3", "Q4"}
    assert r["statement"].startswith("A freeze is an issuer decision.")
    assert not ADDRESS.search(json.dumps(r, default=str))
