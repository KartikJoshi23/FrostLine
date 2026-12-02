"""P5: models on Learn, tuning, the warning line and the screen on Tune (plan 3.3, 6.6, 6.7, 6.9).

    uv run python -m frostline.models.p5 tune    # Learn and Tune, before the lock
    uv run python -m frostline.models.p5 test    # refused until the analysis lock is recorded

Tune, before the lock:
1. Every candidate (logistic regression, LightGBM, the network) and baseline is fitted on Learn
   rows with their learning weights, for each feature set (with balance; without it, in its near
   and early forms; plan 3.2), in the main version ("full").
2. Each candidate's settings (zoo.GRID) are tuned on Tune: the highest AUPRC on the sample at
   seven days before S (L9).
3. Every model is measured on Tune at each moment (evaluate.metrics).
4. The calendar replay of the Tune days (evaluate.replay) sets each candidate's line for 1,000
   warnings a month and counts its right warnings. The kept model is the candidate with the most
   (agreed 25 November 2026), its line is the warning line, and the screen (6.9) is the screen
   number that keeps the most of its right warnings within 3,000 wallets a day. Daily scoring
   knows no moment, so the replay uses the early form of a feature set.
5. reports/p5_tune.json holds aggregates only; the fitted models go to data/final/models/ with
   their SHA-256 (never committed); each fit is recorded in MLflow (data/mlflow).

These are the inputs the group writes into the analysis lock (6.6). The Test step reads Test
features only through build.read_features, which refuses until the lock is recorded (L14).

Choices the plan does not fix, for the team before the lock: one model pooled over the eight
moments; "full" as the main version, with "clean" and the set without balance features as the
variants of check 4; tuning by AUPRC at seven days; the screen numbers in replay.SCREEN.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import joblib
import numpy as np
import polars as pl

from frostline import kg
from frostline.clean import transfers as clean
from frostline.config import DATA, FINAL, INTERIM, ROOT
from frostline.evaluate import checks, metrics, replay, rq1
from frostline.features import build
from frostline.models import data, zoo

MODELS = FINAL / "models"
MLFLOW = DATA / "mlflow"
LISTS = INTERIM / "lists" / "list_entries.parquet"
REPORT = ROOT / "reports" / "p5_tune.json"
TEST_REPORT = ROOT / "reports" / "p5_test.json"
STATEMENT = (
    "A freeze is an issuer decision. This score measures resemblance to wallets frozen in the "
    "past. It is not evidence of wrongdoing."
)
MAIN_VERSION = "full"
TUNE_MOMENT = "7d"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _code_version() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT)
        return out.stdout.strip() or None
    except OSError:
        return None


def fit(name: str, params: dict, table: pl.DataFrame, feature_set: str):
    cols = data.columns(feature_set)
    model = {**zoo.CANDIDATES, **zoo.BASELINES}[name](**params)
    return model.fit(
        data.matrix(table, cols),
        table["label"].to_numpy(),
        table["learn_weight"].to_numpy(),
        cols,
    )


def scores(model, table: pl.DataFrame, feature_set: str) -> np.ndarray:
    return model.score(data.matrix(table, data.columns(feature_set)))


def _at(table: pl.DataFrame, moment: str) -> pl.DataFrame:
    return table.filter(pl.col("moment") == moment)


def tune_auprc(model, tune: pl.DataFrame, feature_set: str) -> float | None:
    rows = _at(tune, TUNE_MOMENT)
    if rows["label"].n_unique() < 2:
        return None
    return metrics.auprc(rows["label"].to_numpy(), scores(model, rows, feature_set))


def fit_all(learn: pl.DataFrame, tune: pl.DataFrame, log=None) -> dict:
    """{feature_set: {name: (model, params, tune_auprc)}}: candidates tuned on Tune, baselines."""
    out: dict = {}
    for feature_set in data.SETS:
        out[feature_set] = {}
        for name, grid in zoo.GRID.items():
            best = None
            for params in grid:
                model = fit(name, params, learn, feature_set)
                score = tune_auprc(model, tune, feature_set)
                if log:
                    log(name, feature_set, params, {"tune_auprc_7d": score})
                if best is None or (score or -1) > (best[2] or -1):
                    best = (model, params, score)
            out[feature_set][name] = best
        for name in zoo.BASELINES:
            model = fit(name, {}, learn, feature_set)
            out[feature_set][name] = (model, {}, tune_auprc(model, tune, feature_set))
    return out


def by_moment(models: dict, table: pl.DataFrame) -> dict:
    """Per-moment measures of each model with balance, and without it (near and early forms)."""
    out = {"with_balance": {}, "without_balance": {}}
    for name in models["with_balance"]:
        out["with_balance"][name] = metrics.by_moment(
            table, scores(models["with_balance"][name][0], table, "with_balance")
        )
        combined = {}
        for form in ("without_balance_near", "without_balance_early"):
            near = form.endswith("near")
            part = table.filter(
                pl.col("moment").map_elements(data.near, return_dtype=pl.Boolean) == near
            )
            if part.height:
                combined |= metrics.by_moment(part, scores(models[form][name][0], part, form))
        out["without_balance"][name] = combined
    return out


class _Mlflow:
    """A local MLflow store (plan 7.1): every fit with its settings, data and code version."""

    def __init__(self, folder: Path, data_sha: dict):
        import os

        os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
        import mlflow

        folder.mkdir(parents=True, exist_ok=True)
        mlflow.set_tracking_uri(f"sqlite:///{(folder / 'mlflow.db').as_posix()}")
        if mlflow.get_experiment_by_name("p5") is None:
            mlflow.create_experiment("p5", artifact_location=(folder / "artifacts").as_uri())
        mlflow.set_experiment("p5")
        self.mlflow, self.tags = (
            mlflow,
            {"code_version": _code_version() or "unknown"}
            | {f"sha256_{k}": v for k, v in data_sha.items()},
        )

    def __call__(self, name, feature_set, params, values):
        with self.mlflow.start_run(run_name=f"{name} {feature_set}"):
            self.mlflow.set_tags(self.tags | {"model": name, "feature_set": feature_set})
            self.mlflow.log_params(params)
            self.mlflow.log_metrics({k: v for k, v in values.items() if v is not None})


def tune(
    out_dir: Path = build.OUT,
    transfers_dir: Path | None = None,
    registry_path: Path = build.REGISTRY,
    edges: pl.DataFrame | None = None,
    models_dir: Path = MODELS,
    mlflow_dir: Path | None = MLFLOW,
) -> dict:
    """Steps 1 to 4 of the module notes. Returns the report; writes the models."""
    folder = transfers_dir or clean.OUT
    data_files = {
        "observations": out_dir / "observations.parquet",
        "features_learn": out_dir / "features-learn.parquet",
        "features_tune": out_dir / "features-tune.parquet",
        "transfers": folder / "transfers.parquet",
    }
    data_sha = {k: _sha256(p) for k, p in data_files.items()}
    learn = data.table("learn", MAIN_VERSION, out_dir, registry_path)
    tune_t = data.table("tune", MAIN_VERSION, out_dir, registry_path)
    log = _Mlflow(mlflow_dir, data_sha) if mlflow_dir else None
    models = fit_all(learn, tune_t, log)
    measured = by_moment(models, tune_t)

    registry = pl.read_parquet(registry_path)
    transfers = pl.read_parquet(folder / "transfers.parquet")
    guarded = pl.read_parquet(folder / "guarded.parquet")
    edges = kg.load_edges() if edges is None else edges
    days = replay.split_days("tune")
    early = "without_balance_early"
    chosen = {
        f"{name}": (models["with_balance"][name][0], "with_balance")
        for name in models["with_balance"]
    }
    chosen |= {
        f"{name} without balance": (models[early][name][0], early) for name in zoo.CANDIDATES
    }
    rows = replay.score(
        days, transfers, registry, guarded, build.local_facts(edges), "tune", chosen
    )
    judged, warnings = {}, {}
    for column in chosen:
        _, warnings[column], judged[column] = replay.run(rows, column, registry, days)
    kept = max(
        zoo.CANDIDATES, key=lambda n: (judged[n]["right"], models["with_balance"][n][2] or -1)
    )
    screen = replay.screen(rows, warnings[kept], registry)

    models_dir.mkdir(parents=True, exist_ok=True)
    fingerprints = {}
    for feature_set, group in models.items():
        for name in group:
            path = models_dir / f"{name}-{feature_set}.joblib"
            joblib.dump(group[name][0], path)
            fingerprints[path.name] = _sha256(path)
    report = {
        "rules": replay.rules(),
        "main_version": MAIN_VERSION,
        "tuned_on": f"AUPRC on the sample at {TUNE_MOMENT}",
        "settings": {
            fs: {n: {"params": m[1], "tune_auprc_7d": m[2]} for n, m in group.items()}
            for fs, group in models.items()
        },
        "single_number": {fs: group["single_number"][0].feature for fs, group in models.items()},
        "tune_by_moment": measured,
        "tune_replay": judged,
        "kept_model": {
            "name": kept,
            "feature_set": "with_balance",
            "params": models["with_balance"][kept][1],
            "line": judged[kept]["line"],
            "file_sha256": fingerprints[f"{kept}-with_balance.joblib"],
        },
        "screen": {"choice": replay.best_screen(screen), "by_number": screen},
        "replay_rows": {
            "wallet_days": rows.height,
            "scored": int((rows["status"] == "scored").sum()) if rows.height else 0,
        },
        "data_sha256": data_sha,
        "model_sha256": fingerprints,
        "code_version": _code_version(),
    }
    return report


def write_report(report: dict, path: Path | None = None) -> None:
    target = path or REPORT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8")


def _quarter(when: pl.Expr) -> pl.Expr:
    return pl.format("Q{}", (when.dt.month() - 1) // 3 + 1)


def _excluded(registry: pl.DataFrame, lists_path: Path) -> dict[str, set[str]]:
    """Wallets left out by the variants of check 4: released, listed, in the largest batches."""
    released = set()
    if "first_release_at" in registry.columns:
        released = set(registry.filter(pl.col("first_release_at").is_not_null())["wallet"])
    listed = set()
    if lists_path.is_file():
        listed = set(pl.read_parquet(lists_path, columns=["wallet"])["wallet"])
    sizes = registry.filter(pl.col("batch_id").is_not_null()).group_by("batch_id").len("size")
    big = registry.join(sizes, on="batch_id").filter(pl.col("size") > checks.LARGEST_BATCH)
    return {
        "without_released_wallets": released,
        "without_listed_wallets": listed,
        "without_the_largest_batches": set(big["wallet"]),
    }


def test(
    out_dir: Path = build.OUT,
    transfers_dir: Path | None = None,
    registry_path: Path = build.REGISTRY,
    edges: pl.DataFrame | None = None,
    models_dir: Path = MODELS,
    tune_report: Path | None = None,
    lists_path: Path = LISTS,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
    n: int | None = None,
    permutations: int | None = None,
) -> dict:
    """Test scoring, the four checks, the verdict, RQ1 and the lead-time tables (6.7, RQ1, RQ2).
    Refused before the analysis lock (6.6, L14). Every other method is compared at the kept
    model's own monthly workload on Test (check 2)."""
    if not build.lock_recorded(lock, progress):
        raise PermissionError(
            "Test scoring waits for the analysis lock: commit docs/analysis-lock.md, record its "
            "SHA-256 in progress.md, then run this again (plan 6.6)"
        )
    tuned = json.loads((tune_report or REPORT).read_text(encoding="utf-8"))
    kept, line = tuned["kept_model"]["name"], tuned["kept_model"]["line"]
    early = "without_balance_early"
    names = [kept, "checklist", "single_number"]
    models = {
        fs: {nm: joblib.load(models_dir / f"{nm}-{fs}.joblib") for nm in names} for fs in data.SETS
    }
    test_full = data.table("test", "full", out_dir, registry_path, lock, progress)
    test_clean = data.table("test", "clean", out_dir, registry_path, lock, progress)
    learn_clean = data.table("learn", "clean", out_dir, registry_path)
    clean_models = {
        kept: fit(kept, tuned["kept_model"]["params"], learn_clean, "with_balance"),
        "checklist": fit("checklist", {}, learn_clean, "with_balance"),
        "single_number": fit("single_number", {}, learn_clean, "with_balance"),
    }
    set_b = pl.read_parquet(out_dir / "set_b.parquet")
    registry = pl.read_parquet(registry_path)
    wallet_of = test_full.select("obs_id", "wallet", "s_at")

    def real_at(table, group, fs, moment="7d", keep=None):
        sets = checks.matched_sets(table, set_b, moment)
        cases = wallet_of.rename({"obs_id": "set_id"})
        sets = sets.join(cases, on="set_id", how="left", maintain_order="left")
        if keep is not None:
            sets = sets.filter(keep)
        if sets["label"].n_unique() < 2:
            return {"passed": False, "matched_sets": int(sets["label"].sum())}
        rows_ = sets.select("obs_id").join(table, on="obs_id", how="left", maintain_order="left")
        X = data.matrix(rows_, data.columns(fs))
        return checks.real(
            sets.drop("wallet", "s_at"),
            group[kept].score(X),
            group["single_number"].score(X),
            n,
            permutations,
        )

    real_by_moment = {
        m: real_at(test_full, models[data.set_for(True, m)], "with_balance", m)
        for m in test_full["moment"].unique().sort().to_list()
    }

    folder = transfers_dir or clean.OUT
    transfers = pl.read_parquet(folder / "transfers.parquet")
    guarded = pl.read_parquet(folder / "guarded.parquet")
    facts = build.local_facts(kg.load_edges() if edges is None else edges)
    days = replay.split_days("test")
    full_cols = {
        f"{nm}|{fs}": (models[fs][nm], fs) for fs in ("with_balance", early) for nm in names
    }
    rows = replay.score(days, transfers, registry, guarded, facts, "test", full_cols)
    rows_clean = replay.score(
        days,
        transfers,
        registry,
        guarded,
        facts,
        "test",
        {f"{nm}|clean": (m, "with_balance") for nm, m in clean_models.items()},
        version="clean",
    )
    main = f"{kept}|with_balance"
    main_warnings = replay.warn(rows, main, line)
    budget = replay.per_month(main_warnings, days)

    def outcomes(frame, fs_tag, keep=None):
        out = {}
        for nm, key in (
            (kept, "model"),
            ("checklist", "checklist"),
            ("single_number", "single_number"),
        ):
            col = f"{nm}|{fs_tag}"
            ln = line if col == main else replay.line_for(frame, col, days, budget)
            o = replay.vote_outcomes(replay.warn(frame, col, ln), frame, registry, days)
            out[key] = o if keep is None else o.filter(keep)
        return out

    better = checks.better(outcomes(rows, "with_balance"), n=n)
    judged = replay.judged_warnings(main_warnings, registry, days)
    scored = float(rows.filter(pl.col("status") == "scored")["weight"].sum())
    useful = checks.useful(judged, registry, scored, n)

    variants = {}
    for name, wallets in _excluded(registry, lists_path).items():
        keep = ~pl.col("wallet").is_in(sorted(wallets))
        variants[name] = {
            "real": real_at(test_full, models["with_balance"], "with_balance", keep=keep),
            "better": checks.better(outcomes(rows, "with_balance", keep), n=n),
        }
    variants["without_balance_features"] = {
        "real": real_at(test_full, models[early], early),
        "better": checks.better(outcomes(rows, early), n=n),
    }
    variants["clean_version"] = {
        "real": real_at(test_clean, clean_models, "with_balance"),
        "better": checks.better(outcomes(rows_clean, "clean"), n=n),
    }
    quarters = {}
    for q in ("Q1", "Q2", "Q3", "Q4"):
        keep = _quarter(pl.col("s_at")) == q
        quarters[q] = {
            "real": real_at(test_full, models["with_balance"], "with_balance", keep=keep),
            "better": checks.better(outcomes(rows, "with_balance", keep), n=n),
        }
    strong = checks.strong(variants, quarters)
    result = checks.verdict(
        {m: r["passed"] for m, r in real_by_moment.items()},
        better["passed"],
        useful["passed"],
        strong,
    )

    differences = {}
    for m in test_full["moment"].unique().sort().to_list():
        sets = checks.matched_sets(test_full, set_b, m)
        rows_ = sets.join(test_full.drop("label", "unit"), on="obs_id", how="left")
        differences[m] = rq1.differences(rows_, data.columns("with_balance"), n)
    lead = {}
    frozen_rows = test_full.filter(pl.col("label") == 1)
    above = frozen_rows.select("wallet", "moment").with_columns(
        pl.Series(
            "above",
            models["with_balance"][kept].score(
                data.matrix(frozen_rows, data.columns("with_balance"))
            )
            >= line,
        )
    )
    cohort = set(above.filter(pl.col("moment") == "90d")["wallet"])
    for (m,), part in above.group_by(["moment"], maintain_order=True):
        fixed = part.filter(pl.col("wallet").is_in(sorted(cohort)))
        lead[m] = {
            "later_frozen": part.height,
            "at_or_above_line": int(part["above"].sum()),
            "cohort_seen_at_90d": fixed.height,
            "cohort_at_or_above_line": int(fixed["above"].sum()),
        }
    return {
        "kept_model": tuned["kept_model"],
        "test_by_moment": by_moment_test(models, clean_models, test_full, kept),
        "check_1_real_by_moment": real_by_moment,
        "check_2_better": better,
        "check_3_useful": useful,
        "check_4_strong": {"result": strong, "variants": variants, "quarters": quarters},
        "verdict": result,
        "test_replay": {
            "per_month": budget,
            **replay.judge(main_warnings, rows, registry, days),
        },
        "rq1_against_set_b": differences,
        "rq2_at_or_above_line_by_moment": lead,
        "statement": STATEMENT,
    }


def by_moment_test(models: dict, clean_models: dict, table: pl.DataFrame, kept: str) -> dict:
    """Per-moment measures on Test for the kept model and the two baselines of check 2."""
    out = {}
    for nm in (kept, "checklist", "single_number"):
        out[nm] = metrics.by_moment(
            table, scores(models["with_balance"][nm], table, "with_balance")
        )
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args == ["tune"]:
        report = tune()
        write_report(report)
        k = report["kept_model"]
        print(
            f"kept model: {k['name']} (line {k['line']:.6f}); screen: {report['screen']['choice']}"
        )
        return 0
    if args == ["test"]:
        report = test()
        write_report(report, TEST_REPORT)
        print(f"verdict: {report['verdict']}")
        return 0
    print("usage: python -m frostline.models.p5 tune|test")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
