"""P8: clusters of later-frozen wallets, and the 2-D map (plan 3.5).

    uv run python -m frostline.evaluate.clusters [--test]

- The later-frozen wallets of a split at seven days before the vote, their features standardised
  (signed log, then z-scores; missing values at the median).
- k-means, with k from 2 to 8 chosen by silhouette, and HDBSCAN, both from scikit-learn; each with
  its stability: the mean adjusted Rand index between the clustering of all rows and clusterings
  of resamples, on the rows they share.
- Each cluster gets a plain behavioural description: the three features furthest from the mean
  of all later-frozen wallets, in the words of features/columns.py. Never a crime label.
- Clusters against freeze types (D2), when the types are given.
- The 2-D map for the dashboard (scene 6): UMAP when it imports, t-SNE otherwise. The map is a
  picture, never an input to a result.

Learn and Tune before the analysis lock; Test only after it. The report holds counts, descriptions
and map coordinates with cluster and type labels; no wallet is named.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import numpy as np
import polars as pl
from sklearn.cluster import HDBSCAN, KMeans
from sklearn.manifold import TSNE
from sklearn.metrics import adjusted_rand_score, silhouette_score

from frostline.config import ROOT
from frostline.evaluate.networks import _splits
from frostline.features import build
from frostline.features.columns import FEATURES
from frostline.models import data

REPORT = ROOT / "reports" / "p8_clusters.json"
MOMENT = "7d"
K_RANGE = range(2, 9)
RESAMPLES = 100
SEED = 42


def standardise(frame: pl.DataFrame, cols: list[str]) -> np.ndarray:
    x = data.matrix(frame, cols)
    z = np.sign(x) * np.log1p(np.abs(x))
    median = np.nanmedian(z, axis=0)
    median = np.where(np.isnan(median), 0.0, median)
    z = np.where(np.isnan(z), median, z)
    sd = z.std(axis=0)
    return (z - z.mean(axis=0)) / np.where(sd > 0, sd, 1.0)


def kmeans(z: np.ndarray, seed: int = SEED) -> tuple[np.ndarray, int, float | None]:
    best: tuple[np.ndarray, int, float | None] = (np.zeros(len(z), dtype=int), 1, None)
    for k in K_RANGE:
        if k >= len(z):
            break
        labels = KMeans(n_clusters=k, n_init=10, random_state=seed).fit_predict(z)
        if len(np.unique(labels)) < 2:
            continue
        s = float(silhouette_score(z, labels))
        if best[2] is None or s > best[2]:
            best = (labels, k, s)
    return best


def hdbscan(z: np.ndarray) -> np.ndarray:
    size = max(5, len(z) // 50)
    return HDBSCAN(min_cluster_size=min(size, max(2, len(z) - 1)), copy=True).fit_predict(z)


def stability(
    z: np.ndarray, cluster, labels: np.ndarray, resamples: int, seed: int = SEED
) -> float | None:
    """Mean adjusted Rand index between the full clustering and resampled ones, on shared rows."""
    if len(np.unique(labels)) < 2:
        return None
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(resamples):
        pick = np.unique(rng.choice(len(z), size=len(z)))
        if len(pick) < 3:
            continue
        scores.append(adjusted_rand_score(labels[pick], cluster(z[pick])))
    return float(np.mean(scores)) if scores else None


def describe(z: np.ndarray, labels: np.ndarray, cols: list[str], top: int = 3) -> dict[str, Any]:
    """Each cluster's size and its features furthest from the mean of all rows, in plain words."""
    out = {}
    for c in sorted(np.unique(labels)):
        mask = labels == c
        mean = z[mask].mean(axis=0)
        order = np.argsort(-np.abs(mean))[:top]
        name = "unclustered" if c == -1 else f"cluster {int(c) + 1}"
        out[name] = {
            "wallets": int(mask.sum()),
            "stands_out_by": [
                f"{'higher' if mean[j] > 0 else 'lower'} than usual: {FEATURES[cols[j]].text}"
                for j in order
            ],
        }
    return out


def against_types(labels: np.ndarray, types: list[str | None]) -> dict[str, dict[str, int]]:
    table: dict[str, dict[str, int]] = {}
    for c, t in zip(labels, types, strict=True):
        name = "unclustered" if c == -1 else f"cluster {int(c) + 1}"
        key = t or "no type"
        table.setdefault(name, {})
        table[name][key] = table[name].get(key, 0) + 1
    return dict(sorted(table.items()))


def map2d(z: np.ndarray, method: str = "umap", seed: int = SEED) -> tuple[np.ndarray, str]:
    """Two coordinates per row for the dashboard's map; UMAP when it imports, t-SNE otherwise."""
    if method == "umap":
        try:
            import umap

            return umap.UMAP(random_state=seed).fit_transform(z), "umap"
        except ImportError:
            pass
    perplexity = float(min(30, max(2, len(z) - 1) / 3))
    return TSNE(perplexity=perplexity, random_state=seed, init="pca").fit_transform(z), "t-sne"


def cluster_report(
    table: pl.DataFrame,
    feature_set: str = "with_balance",
    types: pl.DataFrame | None = None,
    method: str = "umap",
    resamples: int = RESAMPLES,
) -> dict[str, Any]:
    """table: one split's rows from models.data; types: wallet and a type column, or None."""
    rows = table.filter((pl.col("moment") == MOMENT) & (pl.col("label") == 1))
    cols = data.columns(feature_set)
    if rows.height < 4:
        return {"later_frozen_rows": rows.height, "note": "too few rows to cluster"}
    z = standardise(rows, cols)
    k_labels, k, silhouette = kmeans(z)
    h_labels = hdbscan(z)
    report: dict[str, Any] = {
        "later_frozen_rows": rows.height,
        "kmeans": {
            "k": k,
            "silhouette": silhouette,
            "stability": stability(
                z,
                lambda x: KMeans(n_clusters=k, n_init=10, random_state=SEED).fit_predict(x),
                k_labels,
                resamples,
            ),
            "clusters": describe(z, k_labels, cols),
        },
        "hdbscan": {
            "clusters": int(len(set(h_labels.tolist()) - {-1})),
            "unclustered": int((h_labels == -1).sum()),
            "stability": stability(z, hdbscan, h_labels, resamples),
            "groups": describe(z, h_labels, cols),
        },
    }
    kind = None
    if types is not None:
        column = next(c for c in types.columns if c != "wallet")
        lookup = dict(types.select("wallet", column).iter_rows())
        kind = [lookup.get(w) for w in rows["wallet"].to_list()]
        report["kmeans"]["against_types"] = against_types(k_labels, kind)
    xy, used = map2d(z, method)
    report["map"] = {
        "method": used,
        "points": [
            {
                "x": float(a),
                "y": float(b),
                "cluster": int(c) + 1,
                **({"type": kind[i]} if kind else {}),
            }
            for i, ((a, b), c) in enumerate(zip(xy, k_labels, strict=True))
        ],
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.evaluate.clusters")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    splits = _splits(args.test, build.LOCK, build.PROGRESS)
    from frostline.registry import locked

    # The Test months read the registry as locked (plan 6.6); the daily list refreshes its own.
    path = locked.ensure() if args.test else build.REGISTRY
    types = None
    try:  # freeze types come from P6 (frostline.evaluate.freeze_types), once it is merged
        from frostline.config import INTERIM
        from frostline.evaluate import freeze_types

        types = freeze_types.freeze_types(
            pl.read_parquet(path),
            pl.read_parquet(INTERIM / "lists" / "list_entries.parquet"),
        ).select("wallet", "origin")
    except ImportError:
        types = None
    report = {
        split: cluster_report(data.table(split, registry=path), types=types) for split in splits
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    old = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.is_file() else {}
    REPORT.write_text(
        json.dumps({**old, **report}, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        json.dumps(
            {s: {k: v for k, v in r.items() if k != "map"} for s, r in report.items()}, indent=1
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
