"""P5: models on Learn, tuning, the warning line and the screen on Tune (plan 3.3, 6.6, 6.7, 6.9).

    uv run python -m frostline.models.p5 tune    # Learn and Tune, before the lock
    uv run python -m frostline.models.p5 lines   # lines for 100 and 500 a month, before the lock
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
   knows no moment, so the replay uses the early form of a feature set. The kept model's lines for
   100 and 500 warnings a month (6.2, 6.7) are set on the same days the same way. `lines` adds them
   to a Tune report written before they were, scoring the Tune days with the kept model's saved
   file (nothing is refitted), and only if the main line comes out the same.
5. reports/p5_tune.json holds aggregates only; the fitted models go to data/final/models/ with
   their SHA-256 (never committed); each fit is recorded in MLflow (data/mlflow).

These are the inputs the group writes into the analysis lock (6.6). The Test step reads Test
features only through build.read_features, which refuses until the lock is recorded (L14). Before
it scores anything, it checks the nine model files it loads against their SHA-256 in the recorded
lock (section 2, "Model files") and stops on any difference (decided 3 December 2026).

Choices the plan does not fix, for the team before the lock: one model pooled over the eight
moments; "full" as the main version, with "clean" and the set without balance features as the
variants of check 4; tuning by AUPRC at seven days; the screen numbers in replay.SCREEN.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import joblib
import numpy as np
import polars as pl

from frostline import kg
from frostline.clean import transfers as clean
from frostline.config import DATA, FINAL, INTERIM, ROOT
from frostline.evaluate import bootstrap, checks, metrics, replay, rq1
from frostline.features import build
from frostline.models import data, zoo

MODELS = FINAL / "models"
MLFLOW = DATA / "mlflow"
LISTS = INTERIM / "lists" / "list_entries.parquet"
REPORT = ROOT / "reports" / "p5_tune.json"
TEST_REPORT = ROOT / "reports" / "p5_test.json"
TIME_MACHINE = FINAL / "p5_time_machine.json"  # scene 4's strip: kept with the data, not in git
STATEMENT = (
    "A freeze is an issuer decision. This score measures resemblance to wallets frozen in the "
    "past. It is not evidence of wrongdoing."
)
MAIN_VERSION = "full"
TUNE_MOMENT = "7d"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# A row of the lock's "Model files" table (section 2): | `name.joblib` (a note) | `sha256` |
LOCKED_MODEL = re.compile(r"^\|\s*`([\w.-]+\.joblib)`[^|\n]*\|\s*`([0-9a-f]{64})`\s*\|", re.M)


def locked_models(lock: Path) -> dict[str, str]:
    """Each model file's SHA-256 as the analysis lock gives it (section 2, "Model files")."""
    found: dict[str, str] = {}
    for name, digest in LOCKED_MODEL.findall(lock.read_text(encoding="utf-8")):
        if found.setdefault(name, digest) != digest:
            raise ValueError(f"the analysis lock gives two SHA-256 values for {name}")
    return found


def check_model_files(models_dir: Path, names: list[str], lock: Path) -> None:
    """Stops the Test step before it scores anything unless every model file it loads matches its
    SHA-256 in the recorded lock (6.6). Decided 3 December 2026; it replaces the manual check."""
    locked = locked_models(lock)
    unlisted = [n for n in names if n not in locked]
    if unlisted:
        raise ValueError(
            f"the analysis lock gives no SHA-256 for {', '.join(unlisted)}; nothing was scored"
        )
    differ = [
        n for n in names if not (models_dir / n).is_file() or _sha256(models_dir / n) != locked[n]
    ]
    if differ:
        raise ValueError(
            f"model files missing or not as in the analysis lock: {', '.join(differ)}; "
            "nothing was scored"
        )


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
    lines_by_budget = budget_lines(rows, kept, days)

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
            "lines": lines_by_budget,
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


def budget_lines(rows: pl.DataFrame, column: str, days: list) -> dict:
    """The line for each workload of 6.2 and 6.7 (1,000 warnings a month, and 100 and 500), set on
    the replay's days, with the warnings a month it gives there."""
    r = replay.rules()
    out = {}
    for budget in sorted({*r["per_month_variants"], r["per_month"]}):
        line = replay.line_for(rows, column, days, budget)
        out[str(budget)] = {
            "line": line,
            "per_month": replay.per_month(replay.warn(rows, column, line), days),
        }
    return out


def lines(
    out_dir: Path = build.OUT,
    transfers_dir: Path | None = None,
    registry_path: Path = build.REGISTRY,
    edges: pl.DataFrame | None = None,
    models_dir: Path = MODELS,
    tune_report: Path | None = None,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
) -> dict:
    """The Tune report with the kept model's lines for every workload added (module notes, step 4).
    Refused once the analysis lock is recorded, which fixes the lines (6.6); refused too if the
    data or the kept model's file differ from the Tune run's, or if the main line does not come out
    the same. Returns the report; writes nothing."""
    if build.lock_recorded(lock, progress):
        raise PermissionError(
            "the analysis lock is recorded and fixes the warning lines; they are set before it "
            "(plan 6.6)"
        )
    report = json.loads((tune_report or REPORT).read_text(encoding="utf-8"))
    kept = report["kept_model"]
    folder = transfers_dir or clean.OUT
    data_files = {
        "observations": out_dir / "observations.parquet",
        "features_learn": out_dir / "features-learn.parquet",
        "features_tune": out_dir / "features-tune.parquet",
        "transfers": folder / "transfers.parquet",
    }
    changed = [k for k, p in data_files.items() if _sha256(p) != report["data_sha256"].get(k)]
    if changed:
        raise ValueError(f"the data differ from the Tune run's: {', '.join(changed)}")
    model_file = models_dir / f"{kept['name']}-{kept['feature_set']}.joblib"
    if _sha256(model_file) != kept["file_sha256"]:
        raise ValueError(f"{model_file.name} differs from the file the Tune report fingerprinted")
    registry = pl.read_parquet(registry_path)
    days = replay.split_days("tune")
    rows = replay.score(
        days,
        pl.read_parquet(folder / "transfers.parquet"),
        registry,
        pl.read_parquet(folder / "guarded.parquet"),
        build.local_facts(kg.load_edges() if edges is None else edges),
        "tune",
        {kept["name"]: (joblib.load(model_file), kept["feature_set"])},
    )
    got = budget_lines(rows, kept["name"], days)
    if got[str(replay.rules()["per_month"])]["line"] != kept["line"]:
        raise ValueError("the main line does not come out as in the Tune report; nothing is added")
    report["kept_model"]["lines"] = got
    return report


def write_report(report: dict, path: Path | None = None) -> None:
    target = path or REPORT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8", newline="\n"
    )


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
    Refused before the analysis lock (6.6, L14), and stopped before any scoring if one of the nine
    model files differs from its SHA-256 in the lock. Every other method is compared at the kept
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
    check_model_files(models_dir, [f"{nm}-{fs}.joblib" for fs in data.SETS for nm in names], lock)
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

    def checklist_at(table, group, fs, moment):
        """Scene 4's third lead-time curve: the checklist's AUROC against Set B on check 1's
        matched sets and resamples."""
        sets = checks.matched_sets(table, set_b, moment)
        if sets["label"].n_unique() < 2:
            return {"matched_sets": int(sets["label"].sum()), "auroc": None}
        rows_ = sets.select("obs_id").join(table, on="obs_id", how="left", maintain_order="left")
        y, units = sets["label"].to_numpy(), sets["unit"].to_numpy()
        scores = group["checklist"].score(data.matrix(rows_, data.columns(fs)))
        boot = bootstrap.paired(y, {"checklist": scores}, units, n)
        return {"matched_sets": int(y.sum()), "auroc": boot["models"]["checklist"]["auroc"]}

    checklist_by_moment = {
        m: checklist_at(test_full, models[data.set_for(True, m)], "with_balance", m)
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
    honest = honest_counts(rows, main, line, main_warnings, tuned, registry, days, n)
    strip = replay.time_machine(rows, main, time_machine_wallets(test_full, set_b, days), line)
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
        "honest_count": honest,
        "rq2_checklist_by_moment": checklist_by_moment,
        "time_machine": strip,  # main() writes it to data/final, never to reports/
        "rq1_against_set_b": differences,
        "rq2_at_or_above_line_by_moment": lead,
        "statement": STATEMENT,
    }


def time_machine_wallets(
    table: pl.DataFrame,
    set_b: pl.DataFrame,
    days: list,
    cases: int = replay.TIME_MACHINE_CASES,
    back: int = replay.TIME_MACHINE_DAYS,
    seed: int = bootstrap.SEED,
) -> pl.DataFrame:
    """wallet, s_at, later: up to `cases` frozen Test wallets whose `back` days before the vote
    all lie in the Test replay, drawn with a fixed seed, each with its Set B wallets at 90 days
    (the moment the strip starts from), which follow the frozen wallet's dates."""
    moment = f"{back}d"
    sets = checks.matched_sets(table, set_b, moment).join(
        table.select("obs_id", "wallet"), on="obs_id", how="left"
    )
    first = days[0]
    case = (
        sets.filter(pl.col("position") == 0)
        .join(table.select("obs_id", "s_at"), on="obs_id", how="left")
        .filter(pl.col("s_at").dt.truncate("1d") - pl.duration(days=back) >= pl.lit(first))
        .select("set_id", "s_at")
        .sort("set_id")
    )
    if case.height > cases:
        rng = np.random.default_rng(seed)
        case = case[np.sort(rng.choice(case.height, cases, replace=False)).tolist()]
    return (
        sets.join(case, on="set_id")
        .select("wallet", "s_at", (pl.col("position") == 0).alias("later"))
        .sort("later", "wallet", descending=[True, False])
    )


def honest_counts(rows, column, line, main_warnings, tuned, registry, days, n=None) -> dict:
    """Scene 5 on Test: the honest count (replay.honest_count) at the main line and at the lines
    for the other workloads that the Tune step set. A workload without a Tune line is None: its
    line is never set on Test."""
    r = replay.rules()
    tune_lines = tuned["kept_model"].get("lines") or {}
    out = {}
    for budget in sorted({*r["per_month_variants"], r["per_month"]}):
        key = str(budget)
        if budget == r["per_month"]:
            at, warnings = line, main_warnings
        elif key in tune_lines:
            at = tune_lines[key]["line"]
            warnings = replay.warn(rows, column, at)
        else:
            out[key] = None
            continue
        judged = replay.judged_warnings(warnings, registry, days)
        out[key] = {"line": at, "per_month": replay.per_month(warnings, days)} | (
            replay.honest_count(judged, registry, n)
        )
    return out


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
    if args == ["lines"]:
        report = lines()
        write_report(report)
        for budget, v in report["kept_model"]["lines"].items():
            print(f"{budget} warnings a month: line {v['line']:.6f}, {v['per_month']:.0f} a month")
        return 0
    if args == ["test"]:
        from frostline.registry import locked

        # The registry and evidence graph as locked; the daily list refreshes its own (plan 6.6).
        try:
            report = test(registry_path=locked.ensure(), edges=locked.edges())
        except locked.Refused as e:
            print(f"refused: {e}")
            return 1
        strip = report.pop("time_machine")
        write_report(report, TEST_REPORT)
        write_report(strip, TIME_MACHINE)
        print(f"verdict: {report['verdict']}")
        return 0
    print("usage: python -m frostline.models.p5 tune|lines|test")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
