"""P5 end to end on the made-up world of tests/p4world.py: the Tune step before the lock, and the
Test step, which refuses until the lock is recorded. No address here is a real wallet."""

from __future__ import annotations

import hashlib
import json
import re
from types import SimpleNamespace

import pytest

from frostline.config import ROOT, settings
from frostline.evaluate import checks, replay, screen_losses
from frostline.models import data, p5, zoo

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


def test_the_tune_report_has_the_same_bytes_on_every_laptop(tuned):
    """Unix line endings, as git stores the file, so its SHA-256 in the lock holds on Windows."""
    assert b"\r\n" not in tuned.path.read_bytes()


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
    # The lines for 100 and 500 warnings a month are set on the same days the same way (6.2, 6.7).
    lines = kept["lines"]
    assert set(lines) == {"100", "500", "1000"} and lines["1000"]["line"] == kept["line"]
    assert lines["100"]["line"] >= lines["500"]["line"] >= lines["1000"]["line"]
    assert all(v["per_month"] <= int(budget) for budget, v in lines.items())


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


def test_the_time_machine_shows_frozen_wallets_with_90_test_days_and_their_set_b():
    import polars as pl

    from frostline.evaluate import replay
    from p4world import plain, utc

    f, g, c1, c2, c3 = plain(5, skip=1100)
    ts = pl.Datetime("us", "UTC")
    table = pl.DataFrame(
        [
            (1, f, 1, "90d", utc(2026, 6, 15, 10), 0),  # 90 Test days before its vote
            (2, c1, 0, "90d", None, 1),
            (3, c2, 0, "90d", None, 2),
            (4, g, 1, "90d", utc(2026, 2, 1, 10), 3),  # too early: its 90 days begin in Tune
            (5, c3, 0, "90d", None, 4),
        ],
        schema={
            "obs_id": pl.Int64,
            "wallet": pl.String,
            "label": pl.Int8,
            "moment": pl.String,
            "s_at": ts,
            "unit": pl.Int64,
        },
        orient="row",
    )
    set_b = pl.DataFrame({"case_obs_id": [1, 1, 4], "obs_id": [2, 3, 5]})
    days = replay.split_days("test")
    got = p5.time_machine_wallets(table, set_b, days)
    assert got.to_dicts() == [
        {"wallet": f, "s_at": utc(2026, 6, 15, 10), "later": True},
        *sorted(
            [{"wallet": w, "s_at": utc(2026, 6, 15, 10), "later": False} for w in (c1, c2)],
            key=lambda r: r["wallet"],
        ),
    ]
    assert p5.time_machine_wallets(table, set_b, days, cases=0).is_empty()


def recorded_lock(folder, tuned=None, wrong=(), leave_out=()):
    """A made-up lock, recorded in a made-up progress file. Given a Tune run, its table lists the
    nine model files the Test step loads, as section 2 of the real lock does; `wrong` gives some a
    SHA-256 that is not theirs and `leave_out` drops their rows."""
    rows = []
    if tuned is not None:
        for fs in data.SETS:
            for nm in (tuned.report["kept_model"]["name"], "checklist", "single_number"):
                name = f"{nm}-{fs}.joblib"
                digest = hashlib.sha256((tuned.root / "models" / name).read_bytes()).hexdigest()
                if name not in leave_out:
                    rows.append(f"| `{name}` | `{'0' * 64 if name in wrong else digest}` |")
    lock = folder / "analysis-lock.md"
    table = "| File | SHA-256 |\n|---|---|\n" + "".join(f"{r}\n" for r in rows)
    lock.write_text(f"# Analysis lock (made-up world)\n\n{table}", encoding="utf-8")
    progress = folder / "progress.md"
    progress.write_text(f"Lock {hashlib.sha256(lock.read_bytes()).hexdigest()}\n", encoding="utf-8")
    return lock, progress


def test_lines_adds_the_workload_lines_to_an_earlier_tune_report_before_the_lock(
    p4, tuned, tmp_path
):
    earlier = json.loads(tuned.path.read_text(encoding="utf-8"))
    del earlier["kept_model"]["lines"]  # a Tune report written before the lines were set
    path = tmp_path / "p5_tune.json"
    path.write_text(json.dumps(earlier), encoding="utf-8")
    models = tuned.root / "models"
    no_lock = {"lock": tmp_path / "no-lock.md", "progress": p4.progress}
    report = p5.lines(**common(p4), models_dir=models, tune_report=path, **no_lock)
    assert report["kept_model"]["lines"] == tuned.report["kept_model"]["lines"]
    assert {k: v for k, v in report.items() if k != "kept_model"} == {
        k: v for k, v in earlier.items() if k != "kept_model"
    }
    lock, progress = recorded_lock(tmp_path)
    with pytest.raises(PermissionError):
        p5.lines(**common(p4), models_dir=models, tune_report=path, lock=lock, progress=progress)
    earlier["kept_model"]["file_sha256"] = "0" * 64  # not the file the Tune run wrote
    path.write_text(json.dumps(earlier), encoding="utf-8")
    with pytest.raises(ValueError, match="differs"):
        p5.lines(**common(p4), models_dir=models, tune_report=path, **no_lock)


def test_the_test_step_waits_for_the_lock(p4, tuned, tmp_path):
    with pytest.raises(PermissionError):
        p5.test(
            **common(p4),
            models_dir=tuned.root / "models",
            tune_report=tuned.path,
            lock=tmp_path / "analysis-lock.md",
            progress=p4.progress,
        )


def test_the_lock_draft_lists_the_nine_model_files_the_test_step_loads():
    report = json.loads((ROOT / "reports" / "p5_tune.json").read_text(encoding="utf-8"))
    kept = report["kept_model"]
    names = (kept["name"], "checklist", "single_number")
    locked = p5.locked_models(ROOT / "docs" / "analysis-lock.md")
    assert set(locked) == {f"{nm}-{fs}.joblib" for fs in data.SETS for nm in names}
    assert locked[f"{kept['name']}-with_balance.joblib"] == kept["file_sha256"]


@pytest.mark.parametrize("change", ["wrong", "leave_out"])
def test_the_test_step_stops_before_scoring_on_a_model_file_unlike_the_lock(
    p4, tuned, tmp_path, monkeypatch, change
):
    name = "checklist-without_balance_near.joblib"
    lock, progress = recorded_lock(tmp_path, tuned, **{change: (name,)})

    def scored(*args, **kwargs):
        raise AssertionError("the Test step read Test rows before checking the model files")

    monkeypatch.setattr(p5.data, "table", scored)
    with pytest.raises(ValueError, match=re.escape(name)):
        p5.test(
            **common(p4),
            models_dir=tuned.root / "models",
            tune_report=tuned.path,
            lists_path=tmp_path / "no_lists.parquet",
            lock=lock,
            progress=progress,
        )


def test_the_test_step_after_the_lock(p4, tuned, tmp_path):
    lock, progress = recorded_lock(tmp_path, tuned)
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
    # Scene 5: right, early and wrong per 1,000 warnings at the three Tune lines (7.3.2).
    honest = r["honest_count"]
    assert set(honest) == {"100", "500", "1000"}
    for budget, v in honest.items():
        assert v["line"] == tuned.report["kept_model"]["lines"][budget]["line"]
        assert set(v) >= {"per_month", "warnings_judged", "right", "early", "wrong"}
    # Scene 4: the checklist's curve against Set B, and the time machine (kept out of reports/).
    assert set(r["rq2_checklist_by_moment"]) == set(r["check_1_real_by_moment"])
    for v in r["rq2_checklist_by_moment"].values():
        assert v["auroc"] is None or v["auroc"]["low"] <= v["auroc"]["value"] <= v["auroc"]["high"]
    strip = r["time_machine"]
    assert strip["line"] == tuned.report["kept_model"]["line"] and strip["days"] == 90
    assert strip["frozen_wallets"] == sum(p["later"] for p in strip["points"])
    assert all(
        len(p["path"]) == 91 and set(p) == {"id", "later", "x", "path"} for p in strip["points"]
    )
    assert not ADDRESS.search(json.dumps(r, default=str))


def test_the_screen_count_waits_for_the_lock(p4, tuned, tmp_path):
    with pytest.raises(PermissionError):
        screen_losses.losses(
            **common(p4),
            models_dir=tuned.root / "models",
            tune_report=tuned.path,
            test_report=tmp_path / "p5_test.json",
            lock=tmp_path / "analysis-lock.md",
            progress=p4.progress,
        )


def test_the_screen_count_stops_when_its_replay_differs_from_the_test_steps():
    theirs = {"per_month": 950.0, "votes": 3000, "caught": 120, "median_lead_days": 11.5}
    screen_losses.same_as_test_step(dict(theirs), theirs)  # the same counts: no error
    for key, value in (("caught", 121), ("per_month", 950.5), ("median_lead_days", None)):
        with pytest.raises(ValueError, match=f"{key}.*nothing written"):
            screen_losses.same_as_test_step(theirs | {key: value}, theirs)
    with pytest.raises(ValueError, match="right"):  # a count the Test step did not report
        screen_losses.same_as_test_step(theirs | {"right": 48.0}, theirs)


def test_the_screen_count_replays_the_test_step_and_counts_what_the_screen_keeps(
    p4, tuned, tmp_path
):
    """GS13 (lock, section 6): the Test replay, rebuilt with the kept model alone, is judged
    exactly as the Test step's was, and the locked screen's counts follow from it."""
    lock, progress = recorded_lock(tmp_path, tuned)
    tested = p5.test(
        **common(p4),
        models_dir=tuned.root / "models",
        tune_report=tuned.path,
        lists_path=tmp_path / "no_lists.parquet",
        lock=lock,
        progress=progress,
        n=50,
        permutations=50,
    )
    tested.pop("time_machine")
    test_report = tmp_path / "p5_test.json"
    p5.write_report(tested, test_report)
    r = screen_losses.losses(
        **common(p4),
        models_dir=tuned.root / "models",
        tune_report=tuned.path,
        test_report=test_report,
        lock=lock,
        progress=progress,
    )
    written = json.loads(test_report.read_text(encoding="utf-8"))["test_replay"]
    assert r["test_replay"] == written
    assert r["kept_model"]["line"] == tuned.report["kept_model"]["line"]
    assert r["screen_number"] == tuned.report["screen"]["choice"]
    assert r["screen_cap_per_day"] == replay.rules()["screen_max_per_day"]
    assert set(r["screen"]) == set(replay.SCREEN)
    assert r["screen"][r["screen_number"]]["warnings"] > 0  # the made-up world gives warnings
    for v in r["screen"].values():
        assert 0 <= v["warnings_kept"] <= v["warnings"]
        assert 0 <= v["right_kept"] <= v["right"] <= v["warnings"]
    assert r["statement"].startswith("A freeze is an issuer decision.")
    assert not ADDRESS.search(json.dumps(r, default=str))
