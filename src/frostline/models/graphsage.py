"""P5, level 5 of plan 3.3: GraphSAGE, time-respecting, kept only if it helps.

    uv run python -m frostline.models.graphsage    # Learn and Tune, before the lock

Each scored observation (a wallet at its time t) is the centre of its own one-hop graph, cut at t:
the wallets it paid or was paid by in the 90 days before t, at most 25 of them (those that moved
the most USDT with it). A neighbour is described only by what was public at t (plan 3.7): the USDT
and transfers it sent the centre and received from it, the days since their last transfer, how
many of its transfers to the centre were planted at their own time (2.4), and whether its own
freeze was public by t. The centre carries the kept model's feature set (with balance, full
version; P4). One GraphSAGE layer (PyTorch Geometric's SAGEConv, mean aggregation) reads the
neighbours into the centre, and a small head scores it. Every graph is cut at its own t, so no
transfer, neighbour or freeze from after t reaches a score.

The rule (3.3): on Tune, at seven days, its AUPRC must beat LightGBM's (the Tune report's settings,
fitted on Learn), with the lower bound of the paired batch bootstrap (6.4) above zero. Otherwise it
is reported as tested and dropped. The step is refused once the analysis lock is recorded, since
the lock fixes the kept model (6.6). It runs on the CPU, or on a GPU when there is one (Colab,
plan 9.6). reports/p5_graphsage.json holds aggregates only; no wallet and no score of one leaves
this module, and the fitted networks are not kept.

Choices the plan does not fix (session log, 3 December 2026): one layer over one hop; the 90-day
window; 25 neighbours by USDT moved; the neighbour features above; 32 hidden units; the MLP's
preparation, five seeds and 15 passes (zoo.MLP).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from frostline import kg
from frostline.clean import transfers as clean
from frostline.config import ROOT
from frostline.evaluate import bootstrap
from frostline.features import build
from frostline.models import data, zoo

REPORT = ROOT / "reports" / "p5_graphsage.json"
TUNE_REPORT = ROOT / "reports" / "p5_tune.json"
MOMENT = "7d"
FEATURE_SET = "with_balance"
VERSION = "full"
WINDOW_DAYS = 90
NEIGHBOURS = 25
HIDDEN = 32
NEIGHBOUR_COLS = (
    "usdt_in",
    "usdt_out",
    "transfers_in",
    "transfers_out",
    "days_since",
    "planted",
    "frozen_by_t",
)
RULE = (
    "On Tune, at seven days, GraphSAGE's AUPRC must beat LightGBM's, with the lower bound of the "
    "paired batch bootstrap above zero (plan 3.3). Otherwise it is reported as tested and dropped."
)


# --- the graphs ---------------------------------------------------------------------------------


def neighbours(
    obs: pl.DataFrame,
    sides: pl.DataFrame,
    frozen: pl.DataFrame,
    days: int = WINDOW_DAYS,
    cap: int = NEIGHBOURS,
    chunk: int = 2_000,
) -> pl.DataFrame:
    """Each observation's one-hop graph, cut at its own t: obs_id and NEIGHBOUR_COLS for at most
    `cap` neighbours, those that moved the most USDT with the centre in the `days` before t.

    obs: obs_id, wallet, t. sides: clean.sides of the cleaned transfers. frozen: wallet, frozen_ms
    (build.local_facts). Neighbours are counted, never named: no address leaves this function."""
    marked = sides.select(
        "wallet",
        "cp",
        "ts",
        "amount_micro",
        "inbound",
        (pl.col("inbound") & clean.planted_at(pl.col("ts"))).alias("planted"),
    )
    if not marked["wallet"].is_sorted():
        marked = marked.sort("wallet", maintain_order=True)
    key = marked["wallet"]
    frozen = frozen.select("wallet", "frozen_ms").filter(pl.col("frozen_ms").is_not_null())
    wallets = obs["wallet"].unique().sort()
    parts = []
    for i in range(0, len(wallets), chunk):
        some = wallets[i : i + chunk]
        lo = key.search_sorted(some[0], side="left")
        hi = key.search_sorted(some[-1], side="right")
        o = obs.filter(pl.col("wallet").is_in(some.implode())).select("obs_id", "wallet", "t")
        rows = o.join(marked.slice(lo, hi - lo), on="wallet").filter(
            (pl.col("ts") < pl.col("t")) & (pl.col("ts") >= pl.col("t") - pl.duration(days=days))
        )
        inbound = pl.col("inbound")
        parts.append(
            rows.group_by("obs_id", "cp")
            .agg(
                (pl.col("amount_micro").filter(inbound).sum() / clean.MICRO).alias("usdt_in"),
                (pl.col("amount_micro").filter(~inbound).sum() / clean.MICRO).alias("usdt_out"),
                inbound.sum().alias("transfers_in"),
                (~inbound).sum().alias("transfers_out"),
                ((pl.col("t").first() - pl.col("ts").max()).dt.total_seconds() / 86_400).alias(
                    "days_since"
                ),
                pl.col("planted").sum().alias("planted"),
                pl.col("t").first(),
            )
            .with_columns((pl.col("usdt_in") + pl.col("usdt_out")).alias("moved"))
            .sort(["obs_id", "moved", "cp"], descending=[False, True, False])
            .group_by("obs_id", maintain_order=True)
            .head(cap)
            .join(frozen, left_on="cp", right_on="wallet", how="left")
            .with_columns(
                (
                    pl.col("frozen_ms").is_not_null()
                    & (pl.col("frozen_ms") <= pl.col("t").dt.timestamp("ms"))
                ).alias("frozen_by_t")
            )
            .select("obs_id", *[pl.col(c).cast(pl.Float64) for c in NEIGHBOUR_COLS])
        )
    schema = {"obs_id": pl.Int64, **dict.fromkeys(NEIGHBOUR_COLS, pl.Float64)}
    if not parts:
        return pl.DataFrame(schema=schema)
    return pl.concat(parts).cast(schema).sort("obs_id", maintain_order=True)


@dataclass
class Graphs:
    """The graphs of a table's rows, in its order: row i's neighbours are x[ptr[i]:ptr[i + 1]]."""

    ptr: np.ndarray
    x: np.ndarray


def graphs(table: pl.DataFrame, nb: pl.DataFrame) -> Graphs:
    position = pl.DataFrame(
        {"obs_id": table["obs_id"], "_row": np.arange(table.height, dtype=np.int64)}
    )
    mine = nb.join(position, on="obs_id").sort("_row", maintain_order=True)
    counts = np.bincount(mine["_row"].to_numpy(), minlength=table.height)
    ptr = np.concatenate([[0], np.cumsum(counts)]).astype(np.int64)
    x = mine.select(NEIGHBOUR_COLS).to_numpy().astype(np.float64)
    return Graphs(ptr=ptr, x=x.reshape(-1, len(NEIGHBOUR_COLS)))


def _batch(ptr: np.ndarray, idx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For the rows idx: the neighbour rows they read, and, for each, the batch row it feeds."""
    starts, counts = ptr[idx], ptr[idx + 1] - ptr[idx]
    total = int(counts.sum())
    first = np.repeat(np.cumsum(counts) - counts, counts)
    rows = np.repeat(starts, counts) + (np.arange(total) - first)
    return rows, np.repeat(np.arange(len(idx)), counts)


# --- the model ----------------------------------------------------------------------------------


class _Side(zoo._Prepared):
    """The MLP's preparation (signed log, Learn medians, standardised on Learn), for one side."""


def _network(centre: int, neighbour: int, hidden: int):
    import torch
    from torch_geometric.nn import SAGEConv

    class Network(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.centre = torch.nn.Linear(centre, hidden)
            self.neighbour = torch.nn.Linear(neighbour, hidden)
            self.sage = SAGEConv((hidden, hidden), hidden, aggr="mean")
            self.head = torch.nn.Sequential(
                torch.nn.ReLU(), torch.nn.Dropout(0.1), torch.nn.Linear(hidden, 1)
            )

        def forward(self, xc, xn, edge_index):
            hc = torch.relu(self.centre(xc))
            hn = torch.relu(self.neighbour(xn))
            return self.head(self.sage((hn, hc), edge_index)).squeeze(1)

    return Network()


class GraphSAGE:
    """One GraphSAGE layer (mean) over each row's one-hop graph, then a small head. Five seeds,
    scores averaged; 15 passes over the rows, and at least MIN_STEPS steps when they are few."""

    name = "graphsage"
    MIN_STEPS = 1500

    def __init__(
        self,
        hidden: int = HIDDEN,
        epochs: int = 15,
        batch: int = 1024,
        weight_decay: float = 1e-4,
    ):
        self.hidden, self.epochs, self.batch = hidden, epochs, batch
        self.weight_decay = weight_decay

    def _tensors(self, X: np.ndarray, g: Graphs, fit: bool):
        import torch

        xc = self.centre_side._prepare(X, fit=fit)
        xn = (
            self.neighbour_side._prepare(g.x, fit=fit)
            if len(g.x)
            else np.zeros((0, len(NEIGHBOUR_COLS)))
        )
        if fit and not len(g.x):
            self.neighbour_side.median = np.zeros(len(NEIGHBOUR_COLS))
            self.neighbour_side.mean = np.zeros(len(NEIGHBOUR_COLS))
            self.neighbour_side.sd = np.ones(len(NEIGHBOUR_COLS))
        f32 = torch.float32
        return torch.tensor(xc, dtype=f32), torch.tensor(xn, dtype=f32)

    def _forward(self, net, xc, xn, ptr, idx, device):
        import torch

        rows, feeds = _batch(ptr, idx)
        edge_index = torch.tensor(np.vstack([np.arange(len(rows)), feeds]), dtype=torch.long)
        return net(xc[idx].to(device), xn[rows].to(device), edge_index.to(device))

    def fit(self, X: np.ndarray, g: Graphs, y: np.ndarray, w: np.ndarray) -> GraphSAGE:
        import torch

        self.centre_side, self.neighbour_side = _Side(), _Side()
        xc, xn = self._tensors(X, g, fit=True)
        target = torch.tensor(np.asarray(y), dtype=torch.float32)
        weight = torch.tensor(np.asarray(w), dtype=torch.float32)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        per_epoch = -(-len(xc) // self.batch)
        epochs = max(self.epochs, -(-self.MIN_STEPS // per_epoch))
        self.nets = []
        for seed in zoo.SEEDS:
            torch.manual_seed(seed)
            net = _network(xc.shape[1], xn.shape[1], self.hidden).to(self.device)
            opt = torch.optim.Adam(net.parameters(), lr=1e-3, weight_decay=self.weight_decay)
            loss_fn = torch.nn.BCEWithLogitsLoss(reduction="none")
            order = torch.Generator().manual_seed(seed)
            net.train()
            for _ in range(epochs):
                for idx in torch.randperm(len(xc), generator=order).split(self.batch):
                    i = idx.numpy()
                    opt.zero_grad()
                    out = self._forward(net, xc, xn, g.ptr, i, self.device)
                    loss = loss_fn(out, target[idx].to(self.device)) * weight[idx].to(self.device)
                    loss.mean().backward()
                    opt.step()
            net.eval()
            self.nets.append(net)
        return self

    def score(self, X: np.ndarray, g: Graphs) -> np.ndarray:
        import torch

        xc, xn = self._tensors(X, g, fit=False)
        out = np.zeros(len(xc))
        with torch.no_grad():
            for net in self.nets:
                for start in range(0, len(xc), 8192):
                    i = np.arange(start, min(start + 8192, len(xc)))
                    logits = self._forward(net, xc, xn, g.ptr, i, self.device)
                    out[i] += torch.sigmoid(logits).cpu().numpy()
        return out / len(self.nets)


# --- the rule -----------------------------------------------------------------------------------


def _graph_summary(g: Graphs) -> dict[str, float]:
    counts = np.diff(g.ptr)
    return {
        "mean_neighbours": round(float(counts.mean()), 3) if len(counts) else 0.0,
        "share_without_neighbours": round(float((counts == 0).mean()), 4) if len(counts) else 0.0,
    }


def tune(
    out_dir: Path = build.OUT,
    transfers_dir: Path | None = None,
    registry_path: Path = build.REGISTRY,
    edges: pl.DataFrame | None = None,
    tune_report: Path | None = None,
    lock: Path = build.LOCK,
    progress: Path = build.PROGRESS,
    n: int | None = None,
) -> dict[str, Any]:
    """GraphSAGE on Learn, measured against LightGBM on Tune at seven days under the rule of 3.3.
    Refused once the analysis lock is recorded. Returns the report; writes nothing."""
    if build.lock_recorded(lock, progress):
        raise PermissionError(
            "the analysis lock is recorded and fixes the kept model; GraphSAGE is tried before it "
            "(plan 3.3, 6.6)"
        )
    tuned = json.loads((tune_report or TUNE_REPORT).read_text(encoding="utf-8"))
    params = tuned["settings"][FEATURE_SET]["lightgbm"]["params"]
    learn = data.table("learn", VERSION, out_dir, registry_path)
    tune_t = data.table("tune", VERSION, out_dir, registry_path)
    cols = data.columns(FEATURE_SET)
    obs = pl.concat([t.select("obs_id", "wallet", "t") for t in (learn, tune_t)])
    folder = transfers_dir or clean.OUT
    sides = clean.sides(pl.read_parquet(folder / "transfers.parquet"), obs["wallet"].unique())
    facts = build.local_facts(kg.load_edges() if edges is None else edges)
    nb = neighbours(obs, sides, facts)

    g_learn = graphs(learn, nb)
    y, w = learn["label"].to_numpy(), learn["learn_weight"].to_numpy()
    sage = GraphSAGE().fit(data.matrix(learn, cols), g_learn, y, w)
    lightgbm = zoo.LightGBM(**params).fit(data.matrix(learn, cols), y, w, cols)

    part = tune_t.filter(pl.col("moment") == MOMENT)
    g_part = graphs(part, nb)
    X = data.matrix(part, cols)
    boot = bootstrap.paired(
        part["label"].to_numpy(),
        {"lightgbm": lightgbm.score(X), "graphsage": sage.score(X, g_part)},
        part["unit"].to_numpy(),
        n,
    )
    change = boot["changes"]["graphsage"]["auprc"]
    kept = bool(change["low"] > 0)
    from frostline.models.p5 import _code_version

    return {
        "rule": RULE,
        "moment": MOMENT,
        "feature_set": FEATURE_SET,
        "version": VERSION,
        "graph": {
            "hops": 1,
            "window_days": WINDOW_DAYS,
            "neighbours_at_most": NEIGHBOURS,
            "neighbour_features": list(NEIGHBOUR_COLS),
            "learn": _graph_summary(g_learn),
            "tune_7d": _graph_summary(g_part),
        },
        "settings": {
            "layers": 1,
            "aggregation": "mean",
            "hidden": HIDDEN,
            "seeds": list(zoo.SEEDS),
            "passes": GraphSAGE().epochs,
            "min_steps": GraphSAGE.MIN_STEPS,
        },
        "lightgbm_params": params,
        "tune_7d": {
            "rows": part.height,
            "frozen_rows": int(part["label"].sum()),
            "auprc": {m: boot["models"][m]["auprc"] for m in ("lightgbm", "graphsage")},
            "auroc": {m: boot["models"][m]["auroc"] for m in ("lightgbm", "graphsage")},
            "auprc_change": change,
            "resamples": boot["resamples"],
            "units": boot["units"],
        },
        "kept": kept,
        "result": (
            "kept: it beats LightGBM under the rule"
            if kept
            else "tested and dropped: it does not beat LightGBM under the rule"
        ),
        "code_version": _code_version(),
    }


def write_report(report: dict, path: Path | None = None) -> None:
    target = path or REPORT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8", newline="\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.models.graphsage")
    parser.parse_args(sys.argv[1:] if argv is None else argv)
    report = tune()
    write_report(report)
    print(json.dumps({"kept": report["kept"], "tune_7d": report["tune_7d"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
