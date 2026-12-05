"""The evidence graph (plan 3.7): dated facts in two tables.

Every fact carries known_from, the first moment it was public, and its source.
Facts without a date are kept for description only and never pass the as-of filter.

    uv run python -m frostline.kg            # base facts from P1: votes, freezes, lists, labels
    uv run python -m frostline.kg transfers  # P4: facts from the cleaned main pull

The transfer facts (P4) cover the transfers that touch a registry wallet, that is, frozen
wallets plus one hop: "paid" and "paid_by_stranger" as daily totals, and "looks_like". A daily
total is known from its last transfer, so it is never known before all of it happened.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from datetime import UTC, datetime, time
from pathlib import Path

import polars as pl

from frostline.clean import transfers as clean
from frostline.config import INTERIM

REGISTRY = INTERIM / "registry"
LISTS = INTERIM / "lists"
OUT = INTERIM / "kg"
TRANSFER_EDGES = OUT / "transfer_edges.parquet"
EDGE_SCHEMA = {
    "src": pl.String,
    "dst": pl.String,
    "relation": pl.String,
    "known_from": pl.Datetime("us", "UTC"),
    "source": pl.String,
}


def known_at(known_from: pl.Expr, t: pl.Expr | datetime | int) -> pl.Expr:
    """The one as-of rule (plan 3.7): a fact counts at t only if it has a date that is not after
    t. Undated facts never count. facts_as_of and the local-network features both use it."""
    return known_from.is_not_null() & (known_from <= t)


def facts_as_of(edges: pl.DataFrame, node: str, t: datetime) -> pl.DataFrame:
    """The one as-of filter (plan 3.7): facts about a node that were public at time t."""
    return edges.filter(
        ((pl.col("src") == node) | (pl.col("dst") == node)) & known_at(pl.col("known_from"), t)
    )


def load_edges(base: Path = OUT / "edges.parquet", transfer: Path = TRANSFER_EDGES) -> pl.DataFrame:
    """All facts: the P1 base facts, and the P4 transfer facts once they are built."""
    frames = [pl.read_parquet(base)]
    if transfer.is_file():
        frames.append(pl.read_parquet(transfer))
    return pl.concat(frames, how="diagonal_relaxed")


def _wallet(col: str) -> pl.Expr:
    return pl.col(col).str.strip_prefix("wallet:")


def frozen_from(edges: pl.DataFrame) -> pl.DataFrame:
    """wallet, frozen_from: when each wallet's first freeze became public."""
    return (
        edges.filter((pl.col("relation") == "froze") & pl.col("known_from").is_not_null())
        .group_by("dst")
        .agg(pl.col("known_from").min().alias("frozen_from"))
        .select(_wallet("dst").alias("wallet"), "frozen_from")
    )


def funded_frozen_from(edges: pl.DataFrame) -> pl.DataFrame:
    """wallet, funded_frozen_from: the first moment at which it was public both that the wallet
    had paid some wallet and that this wallet was frozen ("shared funders", plan 3.1)."""
    paid = (
        edges.filter((pl.col("relation") == "paid") & pl.col("known_from").is_not_null())
        .group_by("src", "dst")
        .agg(pl.col("known_from").min().alias("paid_from"))
        .select(_wallet("src").alias("wallet"), _wallet("dst").alias("payee"), "paid_from")
    )
    return (
        paid.join(frozen_from(edges).rename({"wallet": "payee"}), on="payee")
        .group_by("wallet")
        .agg(pl.max_horizontal("paid_from", "frozen_from").min().alias("funded_frozen_from"))
    )


def transfer_edges(
    transfers: pl.DataFrame,
    registry_wallets: Iterable[str],
    file_sha256: dict[str, str],
    run_id: str,
    line: int | None = None,
) -> pl.DataFrame:
    """Facts from the cleaned transfers that touch a registry wallet (plan 3.7). Zero-value
    records never become facts (plan 2.4). A transfer planted at its own time (2.4) is
    "paid_by_stranger" and kept apart from "paid"."""
    line = clean.line_micro() if line is None else line
    has_marks = set(clean.MARKS) <= set(transfers.columns)
    marked = (
        transfers if has_marks and line == clean.line_micro() else clean.classify(transfers, line)
    )
    registry = list(registry_wallets)
    reg = pl.Series(registry, dtype=pl.String).implode()
    touch = marked.filter(pl.col("src").is_in(reg) | pl.col("dst").is_in(reg))
    sources = pl.DataFrame(
        {"_month": list(file_sha256), "_sha": list(file_sha256.values())},
        schema={"_month": pl.String, "_sha": pl.String},
    )
    paid = (
        touch.with_columns(
            pl.when(clean.planted_at(pl.col("ts")))
            .then(pl.lit("paid_by_stranger"))
            .otherwise(pl.lit("paid"))
            .alias("relation"),
            pl.col("ts").dt.date().alias("_day"),
            pl.col("ts").dt.strftime("%Y-%m").alias("_month"),
        )
        .group_by("src", "dst", "relation", "_day", "_month")
        .agg(
            pl.col("ts").max().alias("known_from"),
            pl.col("amount_micro").sum(),
            pl.len().alias("transfers"),
        )
        .join(sources, on="_month", how="left")
        .select(
            (pl.lit("wallet:") + pl.col("src")).alias("src"),
            (pl.lit("wallet:") + pl.col("dst")).alias("dst"),
            "relation",
            "known_from",
            pl.format("main pull {} (sha256 {})", "_month", "_sha").alias("source"),
            "amount_micro",
            "transfers",
        )
    )
    looks = clean.lookalike_pairs(transfers.select(clean.COLUMNS), line, receivers=registry).select(
        (pl.lit("wallet:") + pl.col("sender")).alias("src"),
        (pl.lit("wallet:") + pl.col("copied")).alias("dst"),
        pl.lit("looks_like").alias("relation"),
        "known_from",
        pl.lit("lookalike rule (plan 2.4) on the main pull").alias("source"),
    )
    return (
        pl.concat([paid, looks], how="diagonal_relaxed")
        .with_columns(pl.lit(run_id).alias("run_id"))
        .sort("known_from", "src", "dst", "relation")
    )


def build_transfer_facts(
    transfers_dir: Path | None = None,
    registry_path: Path = REGISTRY / "wallets.parquet",
    out: Path = TRANSFER_EDGES,
) -> dict:
    """P4: write the transfer facts next to the base facts."""
    folder = transfers_dir or clean.OUT
    tr = pl.read_parquet(folder / "transfers.parquet")
    sha = json.loads((folder / "summary.json").read_text(encoding="utf-8"))["file_sha256"]
    registry = pl.read_parquet(registry_path, columns=["wallet"])["wallet"].to_list()
    run = datetime.now(UTC).isoformat(timespec="seconds")
    frame = transfer_edges(tr, registry, sha, run)
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(out)
    summary = {
        "run_id": run,
        "edges": frame.height,
        "edges_by_relation": dict(frame.group_by("relation").len().sort("relation").iter_rows()),
    }
    (out.parent / "transfer_summary.json").write_text(json.dumps(summary, indent=1), "utf-8")
    return summary


def build(registry: Path = REGISTRY, out: Path = OUT) -> dict:
    """The base facts from P1's registry folder (the daily list's refreshed one by default; the
    one the analysis lock fixed in frostline.registry.locked)."""
    wallets = pl.read_parquet(registry / "wallets.parquet")
    events = pl.read_parquet(registry / "events.parquet")
    props = pl.read_parquet(registry / "proposals.parquet")
    entries = pl.read_parquet(LISTS / "list_entries.parquet")
    court = pl.read_parquet(LISTS / "court_labels.parquet")
    run = datetime.now(UTC).isoformat(timespec="seconds")

    edges: list[dict] = []
    for pid, submitted, tx, function, target in props.select(
        "proposal_id", "submitted_at", "submit_tx", "function", "target"
    ).iter_rows():
        if function == "addBlackList" and target:
            edges.append(
                {
                    "src": f"vote:{pid}",
                    "dst": f"wallet:{target}",
                    "relation": "vote_to_freeze",
                    "known_from": submitted,
                    "source": f"TronGrid Submission {tx}",
                }
            )
    relation = {"freeze": "froze", "release": "released", "destroy": "destroyed_funds"}
    for kind, wallet, ts, tx in events.select("kind", "wallet", "ts", "tx").iter_rows():
        edges.append(
            {
                "src": "issuer:tether",
                "dst": f"wallet:{wallet}",
                "relation": relation[kind],
                "known_from": ts,
                "source": f"TronGrid {kind} {tx}",
            }
        )
    for wallet, batch, first_vote in (
        wallets.filter(pl.col("batch_id").is_not_null())
        .select("wallet", "batch_id", "first_vote_at")
        .iter_rows()
    ):
        edges.append(
            {
                "src": f"wallet:{wallet}",
                "dst": f"batch:{batch}",
                "relation": "in_batch",
                "known_from": first_vote,
                "source": "registry batch rule (plan 2.2)",
            }
        )
    for wallet, source, listed_on in entries.select("wallet", "source", "listed_on").iter_rows():
        edges.append(
            {
                "src": f"wallet:{wallet}",
                "dst": f"list:{source}",
                "relation": "listed_on",
                "known_from": datetime.combine(listed_on, time(), UTC) if listed_on else None,
                "source": f"{source} list file in data/raw",
            }
        )
    for wallet, role in court.iter_rows():
        edges.append(
            {
                "src": f"wallet:{wallet}",
                "dst": f"court:{role}",
                "relation": "labelled_as",
                "known_from": None,
                "source": "Taiwan court labels (Mendeley 62dmsngtfb v3)",
            }
        )
    frame = pl.DataFrame(edges, schema=EDGE_SCHEMA).with_columns(pl.lit(run).alias("run_id"))
    nodes = (
        pl.concat(
            [frame.select(pl.col("src").alias("node")), frame.select(pl.col("dst").alias("node"))]
        )
        .unique()
        .with_columns(pl.col("node").str.split(":").list.first().alias("kind"))
        .sort("node")
    )
    out.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(out / "edges.parquet")
    nodes.write_parquet(out / "nodes.parquet")
    summary = {
        "run_id": run,
        "nodes": nodes.height,
        "edges": frame.height,
        "edges_by_relation": dict(frame.group_by("relation").len().sort("relation").iter_rows()),
        "undated_edges": frame.filter(pl.col("known_from").is_null()).height,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args == ["transfers"]:
        print(json.dumps(build_transfer_facts(), indent=1))
    elif not args:
        print(json.dumps(build(), indent=1))
    else:
        print("usage: python -m frostline.kg [transfers]")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
