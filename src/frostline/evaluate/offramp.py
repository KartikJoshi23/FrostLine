"""P8: exchange list F and the off-ramp range (plan 2.1; RQ5).

    uv run python -m frostline.evaluate.offramp [--test]

List F (plan 2.1) is built by hand, not by this code: named exchange hot wallets, bridges and swap
contracts from exchange proof-of-reserve pages and protocol documentation, each with one public
link, from a source whose terms were checked before use. It is read from data/raw/list_f.csv with
the columns wallet, service, kind, link and terms_checked, and refused if any row lacks a link or
a terms check, or names a wallet twice.

RQ5: the real outflows of each later-frozen wallet before its public vote minus one hour, at one
hop, and at two hops through deposit-like wallets. A deposit-like wallet sends at least 90% of a
month's inflow to one wallet in that month; the main pull's recipient summaries (plan 2.3) hold
each recipient's monthly inflow and its largest onward payee.

- lower bound: outflow reaching a named service, directly or through a deposit-like wallet;
- upper bound: the lower bound plus outflow to deposit-like wallets whose onward wallet is not
  named;
- unlabelled: the rest.

Both by value and by wallet, with the ten largest wallets by pre-vote outflow apart, since they
dominate the totals. What the chain cannot say: country, owner, payout, or whether a deposit was
paid out; no cross-border claim is made (RQ5). Learn and Tune before the analysis lock; Test after.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import polars as pl

from frostline.clean import transfers as clean
from frostline.config import RAW, ROOT
from frostline.evaluate.networks import StepRefused, _splits, cuts
from frostline.features import build
from frostline.tron import is_address

LIST_F = RAW / "list_f.csv"
REPORT = ROOT / "reports" / "p8_offramp.json"
LIST_F_COLUMNS = ("wallet", "service", "kind", "link", "terms_checked")
KINDS = ("exchange", "bridge", "swap")
DEPOSIT_SHARE = 0.9
LARGEST = 10


class ListFRefused(ValueError):
    """List F is missing what plan 2.1 asks of every entry."""


def load_list_f(path: Path = LIST_F) -> pl.DataFrame:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if set(reader.fieldnames or ()) != set(LIST_F_COLUMNS):
            raise ListFRefused(f"list F needs exactly the columns {', '.join(LIST_F_COLUMNS)}")
        rows = [{k: (r[k] or "").strip() for k in LIST_F_COLUMNS} for r in reader]
    problems = []
    for i, r in enumerate(rows, start=2):
        if not is_address(r["wallet"]):
            problems.append(f"line {i}: not a TRON address")
        if not r["link"].startswith("https://"):
            problems.append(f"line {i}: no public https link")
        if not r["terms_checked"]:
            problems.append(f"line {i}: the source's terms were not checked")
        if r["kind"] not in KINDS:
            problems.append(f"line {i}: kind must be one of {', '.join(KINDS)}")
    wallets = [r["wallet"] for r in rows]
    if len(set(wallets)) != len(wallets):
        problems.append("a wallet appears twice")
    if problems:
        raise ListFRefused("; ".join(problems[:10]))
    return pl.DataFrame(rows, schema=dict.fromkeys(LIST_F_COLUMNS, pl.String))


def read_recipients(pull_dir: Path = clean.PULL_DIR) -> pl.DataFrame:
    """month, wallet, in_micro, top_recipient, top_recipient_micro, in 'T...' form (L10)."""
    files = sorted(p for p in pull_dir.glob("*.parquet") if clean._MONTH.match(p.stem))
    cols = ["month", "wallet", "in_micro", "top_recipient", "top_recipient_micro"]
    raw = pl.concat(
        [
            pl.scan_parquet(p).filter(pl.col("part") == "recipient_summary").select(cols)
            for p in files
        ]
    ).collect()
    amap = clean.address_map(
        [*raw["wallet"].drop_nulls().to_list(), *raw["top_recipient"].drop_nulls().to_list()]
    )
    return clean._convert(raw, ["wallet", "top_recipient"], amap)


def deposit_like(recipients: pl.DataFrame) -> pl.DataFrame:
    """month, wallet, onward: recipients that sent at least 90% of a month's inflow to one
    wallet that month."""
    return recipients.filter(
        (pl.col("in_micro") > 0)
        & pl.col("top_recipient").is_not_null()
        & (pl.col("top_recipient_micro") >= DEPOSIT_SHARE * pl.col("in_micro"))
    ).select("month", "wallet", pl.col("top_recipient").alias("onward"))


def pre_vote_outflows(transfers: pl.DataFrame, registry: pl.DataFrame, split: str) -> pl.DataFrame:
    """wallet, dst, month, usdt: the real outflows of the split's later-frozen wallets before
    their vote minus one hour (planted records are inbound only, so every outflow is real)."""
    frozen = cuts(registry, split).select("wallet", "cut")
    return (
        transfers.join(frozen, left_on="src", right_on="wallet")
        .filter(pl.col("ts") < pl.col("cut"))
        .select(
            pl.col("src").alias("wallet"),
            "dst",
            pl.col("ts").dt.date().dt.truncate("1mo").alias("month"),
            (pl.col("amount_micro") / clean.MICRO).alias("usdt"),
        )
    )


def classify(outflows: pl.DataFrame, deposits: pl.DataFrame, named: pl.DataFrame) -> pl.DataFrame:
    """Each outflow's reach: named, named through a deposit-like wallet, deposit-like (onward
    not named), or unlabelled."""
    names = named.select("wallet").unique()
    return (
        outflows.join(
            deposits.rename({"wallet": "dst"}),
            on=["dst", "month"],
            how="left",
            maintain_order="left",
        )
        .with_columns(
            pl.col("dst").is_in(names["wallet"].implode()).alias("_named"),
            pl.col("onward")
            .is_in(names["wallet"].implode())
            .fill_null(False)
            .alias("_onward_named"),
        )
        .with_columns(
            pl.when(pl.col("_named"))
            .then(pl.lit("named"))
            .when(pl.col("_onward_named"))
            .then(pl.lit("named through a deposit-like wallet"))
            .when(pl.col("onward").is_not_null())
            .then(pl.lit("deposit-like, onward not named"))
            .otherwise(pl.lit("unlabelled"))
            .alias("reach")
        )
        .drop("_named", "_onward_named")
    )


LOWER = ("named", "named through a deposit-like wallet")
UPPER = (*LOWER, "deposit-like, onward not named")


def bounds(reached: pl.DataFrame) -> dict[str, Any]:
    """Lower and upper bounds and the unlabelled share, by value and by wallet."""
    total = reached["usdt"].sum()
    wallets = reached["wallet"].n_unique()
    by_reach = dict(reached.group_by("reach").agg(pl.col("usdt").sum()).iter_rows())

    def value(keys) -> float | None:
        return sum(by_reach.get(k, 0.0) for k in keys) / total if total else None

    def share(keys) -> float | None:
        hit = reached.filter(pl.col("reach").is_in(list(keys)))["wallet"].n_unique()
        return hit / wallets if wallets else None

    return {
        "wallets": wallets,
        "usdt": float(total),
        "by_value": {
            "lower": value(LOWER),
            "upper": value(UPPER),
            "unlabelled": value(["unlabelled"]),
        },
        "by_wallet": {"lower": share(LOWER), "upper": share(UPPER)},
    }


def offramp_range(
    outflows: pl.DataFrame, deposits: pl.DataFrame, named: pl.DataFrame
) -> dict[str, Any]:
    reached = classify(outflows, deposits, named)
    totals = reached.group_by("wallet").agg(pl.col("usdt").sum()).sort("usdt", descending=True)
    largest = totals.head(LARGEST)["wallet"].implode()
    return {
        "all": bounds(reached),
        "ten_largest": bounds(reached.filter(pl.col("wallet").is_in(largest))),
        "the_rest": bounds(reached.filter(~pl.col("wallet").is_in(largest))),
        "named_entries": named.height,
        "named_by_kind": dict(named.group_by("kind").len().sort("kind").iter_rows()),
        "cannot_say": "country, owner, payout, or whether a deposit was paid out",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.evaluate.offramp")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    splits = _splits(args.test, build.LOCK, build.PROGRESS)
    if not LIST_F.is_file():
        raise SystemExit(
            f"no list F at {LIST_F}: it is built by hand from public pages, with each source's "
            "terms checked first (plan 2.1); until then only the upper bound's deposit-like part "
            "could be reported"
        )
    named = load_list_f()
    from frostline.registry import locked

    # The Test months read the registry as locked (plan 6.6); the daily list refreshes its own.
    transfers = pl.read_parquet(clean.OUT / "transfers.parquet")
    registry = pl.read_parquet(locked.ensure() if args.test else build.REGISTRY)
    deposits = deposit_like(read_recipients())
    report = {
        split: offramp_range(pre_vote_outflows(transfers, registry, split), deposits, named)
        for split in splits
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    old = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.is_file() else {}
    REPORT.write_text(
        json.dumps({**old, **report}, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(report, indent=1))
    return 0


__all__ = ["StepRefused", "load_list_f", "offramp_range", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
