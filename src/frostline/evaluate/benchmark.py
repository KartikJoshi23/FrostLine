"""P2: the Zenodo benchmark, steps 1 and 2 of the AUC waterfall (plan 6.1, 9.2).

    uv run python -m frostline.evaluate.benchmark

Reads the Early Detection files of Zenodo record 24031003 (CC BY 4.0) as downloaded, after
checking each against its published MD5 value in data/raw/checksums.md5:

- model_data.parquet: 16,461 wallets with 21 features built from their USDT transfers since
  2024, label 1 for the 7,212 wallets Tether froze and 0 for the 9,249 comparison wallets the
  authors chose ("normals"), each with a reference time;
- recoverable_analysis.parquet: the authors' own scores for 3,298 frozen test wallets;
- results_summary.json: their reported numbers. The notebook types this file by hand.

Step 1 rebuilds the authors' model and split exactly: scikit-learn's
HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, max_depth=6, random_state=42),
trained on the wallets with a reference time before 1 January 2026 and tested on the rest. It
recomputes each reported number: all 21 features ("full"); without the balance at freeze and the
hours from the last transfer to the freeze ("behavioral", the reported 0.965), with its F1 at
0.5; behavioral without frozen wallets that were later released ("clean labels"); and a scaled
logistic regression on the behavioral features. It also compares the behavioral model's scores
with the authors' saved ones, wallet by wallet.

Step 2 also removes the features that rebuild the balance (plan 3.2, 6.1). The balance is
in_value minus out_value, and passthrough (out over in) gives it with either of them, or with
mean_tx times n_tx, which is in plus out. Without these three, no exact route to it remains.

AUROC and AUPRC of both steps carry 95% intervals from the bootstrap over freeze batches, paired
for the change (plan 6.4, frostline.evaluate.bootstrap). A frozen wallet takes its batch from the
registry (P1); every other wallet is its own unit.

The address column is read only to find each frozen wallet's batch and to match the saved
scores, after conversion to 'T...' text (L10). It is never a feature, and the report
(reports/p2_benchmark.json) holds counts and metrics only. These are the authors' own split and
test rows, which reach into 2026; none of FrostLine's features, models or splits is used, and
plan 6.6 is about those.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import numpy as np
import polars as pl
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from frostline.config import INTERIM, RAW, ROOT
from frostline.evaluate import bootstrap
from frostline.tron import normalize

RECORD = "https://zenodo.org/records/24031003"
FOLDER = RAW / "zenodo_24031003"
FILES = {
    "table": "model_data.parquet",
    "scores": "recoverable_analysis.parquet",
    "summary": "results_summary.json",
}
CHECKSUMS = RAW / "checksums.md5"
REGISTRY = INTERIM / "registry" / "wallets.parquet"
REPORT = ROOT / "reports" / "p2_benchmark.json"
CUTOFF = datetime(2026, 1, 1, tzinfo=UTC)
NOT_FEATURES = ("address", "frozen_time", "label", "balance_reliable", "later_unfrozen")
AT_FREEZE = ("balance_at_freeze", "balance_at_freeze_clipped", "hours_last_tx_to_freeze")
REBUILD = ("in_value", "out_value", "passthrough")
GRADIENT_BOOSTING = {"max_iter": 300, "learning_rate": 0.08, "max_depth": 6, "random_state": 42}
LOGISTIC = {"max_iter": 2000, "class_weight": "balanced"}
THRESHOLD = 0.5
CLAIMS = ("full_auc", "behavioral_auc", "behavioral_f1", "auc_clean_labels", "logistic_auc")
SAVED_THRESHOLDS = (0.3, 0.5, 0.7, 0.9)  # the thresholds the notebook prints counts for


def _digest(path: Path, algorithm: str) -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify(folder: Path = FOLDER, checksums: Path = CHECKSUMS) -> dict[str, str]:
    """The SHA-256 of each file, once its MD5 matches the published value. Refuses a file that
    differs from the download or has no published value."""
    published = {}
    for line in checksums.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2:
            p = Path(parts[1])
            published[f"{p.parent.name}/{p.name}"] = parts[0].lower()
    out = {}
    for file in FILES.values():
        key = f"{folder.name}/{file}"
        if key not in published:
            raise ValueError(f"{key} has no published checksum in {checksums.name}")
        if _digest(folder / file, "md5") != published[key]:
            raise ValueError(f"{key} differs from the published file; P2 runs only on the download")
        out[file] = _digest(folder / file, "sha256")
    return out


def load(folder: Path = FOLDER) -> tuple[pl.DataFrame, list[str]]:
    """The table with each address as 'T...' text (L10), and its features in the file's order."""
    table = pl.read_parquet(folder / FILES["table"])
    missing = sorted(set(NOT_FEATURES) - set(table.columns))
    if missing:
        raise ValueError(f"the table lacks {missing}")
    features = [c for c in table.columns if c not in NOT_FEATURES]
    address = pl.col("address").map_elements(normalize, return_dtype=pl.String)
    return table.with_columns(address), features


def feature_sets(features: list[str]) -> dict[str, list[str]]:
    behavioral = [f for f in features if f not in AT_FREEZE]
    return {
        "full": list(features),
        "behavioral": behavioral,
        "without_balance_rebuild": [f for f in behavioral if f not in REBUILD],
    }


def split(table: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    before = pl.col("frozen_time") < CUTOFF
    return table.filter(before), table.filter(~before)


def gradient_boosting() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(**GRADIENT_BOOSTING)


def logistic() -> Pipeline:
    return make_pipeline(StandardScaler(), LogisticRegression(**LOGISTIC))


def scores(model, train: pl.DataFrame, test: pl.DataFrame, features: list[str]) -> np.ndarray:
    """Fit on train, return the test rows' scores for label 1."""
    model.fit(train.select(features).to_numpy(), train["label"].to_numpy())
    return model.predict_proba(test.select(features).to_numpy())[:, 1]


def against_saved(test: pl.DataFrame, p: np.ndarray, folder: Path = FOLDER) -> dict:
    """The behavioral model's scores against the authors' saved ones, wallet by wallet, and how
    many of each are at or above the thresholds the notebook prints."""
    saved = pl.read_parquet(folder / FILES["scores"], columns=["address", "score"])
    saved = saved.with_columns(pl.col("address").map_elements(normalize, return_dtype=pl.String))
    ours = test.select("address").with_columns(pl.Series("rebuilt", p))
    m = saved.join(ours, on="address", how="inner")
    if m.is_empty():
        return {"saved_rows": saved.height, "matched_rows": 0}
    diff = (m["rebuilt"] - m["score"]).abs()
    return {
        "saved_rows": saved.height,
        "matched_rows": m.height,
        "spearman": round(m.select(pl.corr("rebuilt", "score", method="spearman")).item(), 4),
        "median_abs_difference": round(float(diff.median()), 4),
        "max_abs_difference": round(float(diff.max()), 4),
        "at_or_above": {
            str(t): {
                "saved": int((m["score"] >= t).sum()),
                "rebuilt": int((m["rebuilt"] >= t).sum()),
            }
            for t in SAVED_THRESHOLDS
        },
    }


def units(test: pl.DataFrame, registry: Path = REGISTRY) -> tuple[np.ndarray, dict]:
    """Bootstrap units for the test rows: a frozen wallet's freeze batch, else the row itself."""
    reg = pl.read_parquet(registry, columns=["wallet", "batch_id"]).filter(
        pl.col("batch_id").is_not_null()
    )
    rows = (
        test.select("address", "label")
        .with_row_index("i")
        .join(reg, left_on="address", right_on="wallet", how="left")
        .sort("i")
    )
    batch = rows.select(pl.when(pl.col("label") == 1).then(pl.col("batch_id"))).to_series()
    ids = bootstrap.unit_ids(batch.to_list())
    return ids, {
        "frozen_test_rows": int((rows["label"] == 1).sum()),
        "frozen_test_rows_in_a_batch": int(batch.is_not_null().sum()),
        "batches": int(batch.drop_nulls().n_unique()),
    }


def _counts(frame: pl.DataFrame) -> dict[str, int]:
    label = frame["label"]
    return {
        "rows": frame.height,
        "frozen": int((label == 1).sum()),
        "normal": int((label == 0).sum()),
    }


def reproduced(report: dict) -> bool:
    """P2's test (plan 9.2): every reported AUC rebuilt to three decimals."""
    aucs = [c for c in report["step_1"]["claims"] if "auc" in c["name"]]
    return bool(aucs) and all(c["same_to_three_decimals"] for c in aucs)


def rebuild(
    train: pl.DataFrame, test: pl.DataFrame, sets: dict[str, list[str]]
) -> tuple[dict[str, float], np.ndarray, np.ndarray]:
    """The five reported numbers, rebuilt, and the test scores of steps 1 and 2."""
    y = test["label"].to_numpy()
    behavioral = scores(gradient_boosting(), train, test, sets["behavioral"])
    step_2 = scores(gradient_boosting(), train, test, sets["without_balance_rebuild"])
    released = (pl.col("label") == 1) & (pl.col("later_unfrozen") == 1)
    kept_test = test.filter(~released)
    got = {
        "full_auc": roc_auc_score(y, scores(gradient_boosting(), train, test, sets["full"])),
        "behavioral_auc": roc_auc_score(y, behavioral),
        "behavioral_f1": f1_score(y, behavioral >= THRESHOLD),
        "auc_clean_labels": roc_auc_score(
            kept_test["label"].to_numpy(),
            scores(gradient_boosting(), train.filter(~released), kept_test, sets["behavioral"]),
        ),
        "logistic_auc": roc_auc_score(y, scores(logistic(), train, test, sets["behavioral"])),
    }
    return {k: float(v) for k, v in got.items()}, behavioral, step_2


def run(
    folder: Path = FOLDER,
    checksums: Path = CHECKSUMS,
    registry: Path = REGISTRY,
    resamples: int | None = None,
) -> dict:
    sha256 = verify(folder, checksums)
    summary = json.loads((folder / FILES["summary"]).read_text(encoding="utf-8"))
    table, features = load(folder)
    sets = feature_sets(features)
    train, test = split(table)
    y = test["label"].to_numpy()
    got, behavioral, step_2 = rebuild(train, test, sets)
    flagged = behavioral >= THRESHOLD
    detection = summary["detection"]
    claims = [
        {
            "name": name,
            "claimed": detection[name],
            "reproduced": round(float(got[name]), 4),
            "same_to_three_decimals": round(float(got[name]), 3) == round(detection[name], 3),
        }
        for name in CLAIMS
    ]
    ids, unit_info = units(test, registry)
    boot = bootstrap.paired(y, {"step_1": behavioral, "step_2": step_2}, ids, resamples)
    ds, ts = summary["dataset"], summary["temporal_split"]
    counts = (table.height, _counts(table)["frozen"], _counts(table)["normal"])
    return {
        "source": {
            "record": RECORD,
            "licence": "CC BY 4.0",
            "sha256": sha256,
            "md5_matches_published": True,
        },
        "libraries": {name: version(name) for name in ("scikit-learn", "numpy", "polars")},
        "split": {
            "reference_time_before": CUTOFF.date().isoformat(),
            "train": _counts(train),
            "test": _counts(test),
            "matches_summary": counts + (train.height, test.height)
            == (ds["total"], ds["illicit"], ds["normal"], ts["train"], ts["test"]),
        },
        "models": {
            "gradient_boosting": GRADIENT_BOOSTING,
            "logistic": {"scaler": "standard", **LOGISTIC},
            "threshold": THRESHOLD,
        },
        "features": sets,
        "step_1": {
            "features": "behavioral",
            "claims": claims,
            "authors_saved_scores": against_saved(test, behavioral, folder),
            "at_threshold": {
                "precision": round(float(precision_score(y, flagged)), 4),
                "recall": round(float(recall_score(y, flagged)), 4),
                "f1": round(float(got["behavioral_f1"]), 4),
            },
            **boot["models"]["step_1"],
        },
        "step_2": {
            "features": "without_balance_rebuild",
            "removed": list(REBUILD),
            **boot["models"]["step_2"],
            "change_from_step_1": boot["changes"]["step_2"],
        },
        "bootstrap": {k: boot[k] for k in ("resamples", "seed", "level", "units", "rows")}
        | unit_info,
    }


def write_report(report: dict, path: Path | None = None) -> None:
    target = path or REPORT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")


def read_report(path: Path | None = None) -> dict:
    return json.loads((path or REPORT).read_text(encoding="utf-8"))


def main() -> int:
    report = run()
    write_report(report)
    print("Step 1, the reported numbers:")
    for c in report["step_1"]["claims"]:
        same = "same" if c["same_to_three_decimals"] else "differs"
        print(f"  {c['name']:<17} claimed {c['claimed']:<6} rebuilt {c['reproduced']:.4f}  {same}")
    saved = report["step_1"]["authors_saved_scores"]
    print(
        f"  against the authors' saved scores ({saved['matched_rows']} of {saved['saved_rows']} "
        f"wallets): Spearman {saved.get('spearman')}, median difference "
        f"{saved.get('median_abs_difference')}, largest {saved.get('max_abs_difference')}"
    )
    for t, n in saved.get("at_or_above", {}).items():
        print(f"    at or above {t}: saved {n['saved']}, rebuilt {n['rebuilt']}")
    print(f"  reported AUCs rebuilt to three decimals: {reproduced(report)}")
    for step in ("step_1", "step_2"):
        r = report[step]
        print(
            f"{step}: AUROC {r['auroc']['value']:.4f} ({r['auroc']['low']:.4f} to "
            f"{r['auroc']['high']:.4f}), AUPRC {r['auprc']['value']:.4f}"
        )
    change = report["step_2"]["change_from_step_1"]["auroc"]
    print(
        f"change in AUROC: {change['value']:+.4f} ({change['low']:+.4f} to {change['high']:+.4f})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
