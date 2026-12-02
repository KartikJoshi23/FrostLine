"""P4: load the main pull and mark planted transfers (plan 2.4; 2.6, L10).

    uv run python -m frostline.clean.transfers

Reads the main pull's monthly files (data/raw/bigquery/pull/YYYY-MM.parquet, written in P3) and
writes data/interim/transfers/:

- transfers.parquet: every non-zero USDT transfer once (ts, tx, log_index, src, dst,
  amount_micro), with the three marks of the planted-transfer rule at the main line (below);
- zero_value.parquet: the zero-value records. They are removed from features, edges and
  balances and only counted (plan 2.4);
- guarded.parquet: wallet-months over the output guard, which the pull returns as summaries only;
- addresses.parquet: BigQuery's '0x' form against 'T...';
- summary.json: counts and file fingerprints only, no address.

Every address is converted to 'T...' on load and the pull's helper columns are dropped (L10).
Data from 1 November 2026 onward are refused (plan 2.7, 6.9). Other tokens never arrive: the pull
reads only the USDT contract (plan 2.3).

The planted-transfer rule (plan 2.4) is judged at the moment t of each observation, not today, so
each transfer carries moments that are later compared with t:

- small: an inbound transfer of at most the line (10 USDT; repeated at 1 and 100). Outflows are
  signed by the wallet itself and are never small in this sense;
- planted_until: the first moment at which the sender had sent more than the line, or the
  receiver had paid the sender, whichever is first; null if neither happens in the data. A small
  transfer counts as planted at every t <= planted_until: by t, its sender had never sent more
  than the line and had not been paid by the wallet. Planted transfers are left out of the
  "clean" version and kept in the "full" one;
- lookalike_from: the first moment at which the receiver had a real counterparty whose address
  the sender's copies (the two characters after T and the last four). A real counterparty is one
  the receiver has paid, or one that has paid it more than the line. A planted transfer is also
  "lookalike" at t when lookalike_from < t.

These moments may lie after t. They are only ever compared with t and are never features; the
leakage checks (frostline.features.leakage) hold the features to that. "By time t" is judged on
what the pull shows: every transfer of a seed or hash-sample wallet, and the transfers of other
wallets only where they touch one.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

from frostline.config import INTERIM, RAW, settings
from frostline.tron import hex_to_base58

PULL_DIR = RAW / "bigquery" / "pull"
OUT = INTERIM / "transfers"
MICRO = 1_000_000
COLUMNS = ("ts", "tx", "log_index", "src", "dst", "amount_micro")
MARKS = ("small", "planted_until", "lookalike_from")
TS = pl.Datetime("us", "UTC")
_MONTH = re.compile(r"^\d{4}-\d{2}$")


def _utc(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def line_micro(usdt: float | None = None) -> int:
    """The planted-transfer line in micro-USDT. The main line comes from config (plan 2.4)."""
    value = settings()["rules"]["junk_usdt"] if usdt is None else usdt
    return round(value * MICRO)


def lookalike_key(address: pl.Expr) -> pl.Expr:
    """The two characters after T and the last four (plan 2.4)."""
    return address.str.slice(1, 2) + address.str.slice(-4)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def address_map(values: Iterable[str]) -> pl.DataFrame:
    """BigQuery's '0x' form against 'T...', one row per distinct address (L10)."""
    hexes = sorted(set(values))
    return pl.DataFrame(
        {"hex": hexes, "wallet": [hex_to_base58(v) for v in hexes]},
        schema={"hex": pl.String, "wallet": pl.String},
    )


def _convert(frame: pl.DataFrame, columns: Iterable[str], amap: pl.DataFrame) -> pl.DataFrame:
    for col in columns:
        frame = (
            frame.join(
                amap.rename({"hex": col, "wallet": "_t"}), on=col, how="left", maintain_order="left"
            )
            .drop(col)
            .rename({"_t": col})
        )
    return frame


def read_pull(pull_dir: Path = PULL_DIR) -> tuple[pl.DataFrame, pl.DataFrame, dict[str, str]]:
    """Transfer rows and guard rows of every monthly file, still in BigQuery's form, and the
    SHA-256 of each file. Only the columns these parts use are read (L10)."""
    files = sorted(p for p in pull_dir.glob("*.parquet") if _MONTH.match(p.stem))
    if not files:
        raise FileNotFoundError(f"no monthly files in {pull_dir}: the main pull (P3) has not run")
    sha = {p.stem: _sha256(p) for p in files}
    transfers = pl.concat(
        [pl.scan_parquet(p).filter(pl.col("part") == "transfer").select(COLUMNS) for p in files]
    ).collect()
    guard = pl.concat(
        [
            pl.scan_parquet(p).filter(pl.col("part") == "guard_summary").select("wallet", "month")
            for p in files
        ]
    ).collect()
    return transfers, guard, sha


def load(pull_dir: Path = PULL_DIR) -> dict:
    """The pull in one address format: non-zero transfers, zero-value records, guarded
    wallet-months, the address map and counts. Refuses rows outside the window or twice."""
    raw, guard_raw, sha = read_pull(pull_dir)
    s = settings()["splits"]
    start, held = _utc(s["data_start"]), _utc(s["held_out_from"])
    outside = raw.filter((pl.col("ts") < start) | (pl.col("ts") >= held)).height
    if outside:
        raise ValueError(
            f"{outside} transfers lie outside 1 January 2024 to 31 October 2026; nothing from "
            "the held-out period is read (plan 2.7)"
        )
    empty = raw.filter(pl.any_horizontal(pl.col(c).is_null() for c in COLUMNS[:-1])).height
    if empty:
        raise ValueError(f"{empty} transfer rows have an empty time, hash, index or address")
    twice = raw.height - raw.select("tx", "log_index").n_unique()
    if twice:
        raise ValueError(f"{twice} transfers appear twice; run the P3 quality checks first")
    amap = address_map(
        pl.concat([raw["src"], raw["dst"], guard_raw["wallet"].drop_nulls()]).unique().to_list()
    )
    amount = pl.col("amount_micro")
    unreadable = raw.filter(amount.is_null() | (amount < 0)).height
    transfers = (
        _convert(raw.filter(amount > 0), ("src", "dst"), amap)
        .select(COLUMNS)
        .sort("ts", "tx", "log_index")
    )
    zero = _convert(raw.filter(amount == 0), ("src", "dst"), amap).select(COLUMNS[:-1]).sort("ts")
    guarded = (
        _convert(guard_raw, ("wallet",), amap).select("wallet", "month").unique().sort("month")
    )
    counts = {
        "months": len(sha),
        "transfers": transfers.height,
        "zero_value": zero.height,
        "unreadable_amount": unreadable,
        "guarded_wallet_months": guarded.height,
        "addresses": amap.height,
    }
    return {
        "transfers": transfers,
        "zero_value": zero,
        "guarded": guarded,
        "addresses": amap,
        "file_sha256": sha,
        "counts": counts,
    }


def real_pairs(transfers: pl.DataFrame, line: int) -> pl.DataFrame:
    """wallet, cp, real_from: when cp first became a real counterparty of the wallet, that is,
    when the wallet first paid cp, or cp first paid it more than the line."""
    paid = transfers.group_by(pl.col("src").alias("wallet"), pl.col("dst").alias("cp")).agg(
        pl.col("ts").min().alias("real_from")
    )
    paid_in = (
        transfers.filter(pl.col("amount_micro") > line)
        .group_by(pl.col("dst").alias("wallet"), pl.col("src").alias("cp"))
        .agg(pl.col("ts").min().alias("real_from"))
    )
    return pl.concat([paid, paid_in]).group_by("wallet", "cp").agg(pl.col("real_from").min())


def classify(transfers: pl.DataFrame, line: int | None = None) -> pl.DataFrame:
    """Add small, planted_until and lookalike_from for one line (see the module notes)."""
    line = line_micro() if line is None else line
    base = transfers.drop(MARKS, strict=False)
    first_big = (
        base.filter(pl.col("amount_micro") > line)
        .group_by("src")
        .agg(pl.col("ts").min().alias("_big"))
    )
    paid_back = (
        base.group_by("src", "dst")
        .agg(pl.col("ts").min().alias("_back"))
        .rename({"src": "dst", "dst": "src"})
    )
    small = pl.col("amount_micro") <= line
    marked = (
        base.join(first_big, on="src", how="left", maintain_order="left")
        .join(paid_back, on=["src", "dst"], how="left", maintain_order="left")
        .with_columns(
            small.alias("small"),
            pl.when(small).then(pl.min_horizontal("_big", "_back")).alias("planted_until"),
        )
        .drop("_big", "_back")
    )
    looks = (
        marked.filter(pl.col("small"))
        .select("tx", "log_index", "src", "dst", lookalike_key(pl.col("src")).alias("_key"))
        .join(
            real_pairs(base, line).with_columns(lookalike_key(pl.col("cp")).alias("_key")),
            left_on=["dst", "_key"],
            right_on=["wallet", "_key"],
        )
        .filter(pl.col("cp") != pl.col("src"))
        .group_by("tx", "log_index")
        .agg(pl.col("real_from").min().alias("lookalike_from"))
    )
    return marked.join(looks, on=["tx", "log_index"], how="left", maintain_order="left").select(
        *COLUMNS, *MARKS
    )


def planted_at(t: pl.Expr) -> pl.Expr:
    """True for a small inbound transfer that counts as planted at t (plan 2.4)."""
    return pl.col("small") & (pl.col("planted_until").is_null() | (t <= pl.col("planted_until")))


def lookalike_pairs(
    transfers: pl.DataFrame, line: int | None = None, receivers: Iterable[str] | None = None
) -> pl.DataFrame:
    """sender, copied, known_from: a planted transfer whose sender copies a real counterparty of
    its receiver, judged at the transfer's own time (for the evidence graph, plan 3.7)."""
    line = line_micro() if line is None else line
    marked = classify(transfers, line)
    planted = marked.filter(planted_at(pl.col("ts")))
    if receivers is not None:
        planted = planted.filter(
            pl.col("dst").is_in(pl.Series(list(receivers), dtype=pl.String).implode())
        )
    return (
        planted.select("ts", "src", "dst", lookalike_key(pl.col("src")).alias("_key"))
        .join(
            real_pairs(transfers.select(COLUMNS), line).with_columns(
                lookalike_key(pl.col("cp")).alias("_key")
            ),
            left_on=["dst", "_key"],
            right_on=["wallet", "_key"],
        )
        .filter((pl.col("cp") != pl.col("src")) & (pl.col("real_from") < pl.col("ts")))
        .group_by(pl.col("src").alias("sender"), pl.col("cp").alias("copied"))
        .agg(pl.col("ts").min().alias("known_from"))
        .sort("known_from", "sender", "copied")
    )


def sides(transfers: pl.DataFrame, wallets: Iterable[str] | None = None) -> pl.DataFrame:
    """Each transfer as each of its sides sees it: wallet, cp, ts, amount_micro, inbound and the
    marks. Only inbound transfers can be small. Sorted by wallet and time, inflows first."""
    none = pl.lit(None, dtype=TS)
    out = transfers.select(
        pl.col("src").alias("wallet"),
        pl.col("dst").alias("cp"),
        "ts",
        "amount_micro",
        pl.lit(False).alias("inbound"),
        pl.lit(False).alias("small"),
        none.alias("planted_until"),
        none.alias("lookalike_from"),
    )
    inn = transfers.select(
        pl.col("dst").alias("wallet"),
        pl.col("src").alias("cp"),
        "ts",
        "amount_micro",
        pl.lit(True).alias("inbound"),
        "small",
        "planted_until",
        "lookalike_from",
    )
    both = pl.concat([out, inn])
    if wallets is not None:
        both = both.filter(
            pl.col("wallet").is_in(pl.Series(list(wallets), dtype=pl.String).implode())
        )
    return both.sort(["wallet", "ts", "inbound"], descending=[False, False, True])


def zero_sides(zero: pl.DataFrame, wallets: Iterable[str] | None = None) -> pl.DataFrame:
    """Zero-value records as each side sees them: wallet, ts, inbound. Counted only (plan 2.4)."""
    both = pl.concat(
        [
            zero.select(pl.col("src").alias("wallet"), "ts", pl.lit(False).alias("inbound")),
            zero.select(pl.col("dst").alias("wallet"), "ts", pl.lit(True).alias("inbound")),
        ]
    )
    if wallets is not None:
        both = both.filter(
            pl.col("wallet").is_in(pl.Series(list(wallets), dtype=pl.String).implode())
        )
    return both.sort("wallet", "ts")


def build(pull_dir: Path = PULL_DIR, out_dir: Path = OUT) -> dict:
    loaded = load(pull_dir)
    line = line_micro()
    transfers = classify(loaded["transfers"], line)
    out_dir.mkdir(parents=True, exist_ok=True)
    transfers.write_parquet(out_dir / "transfers.parquet")
    loaded["zero_value"].write_parquet(out_dir / "zero_value.parquet")
    loaded["guarded"].write_parquet(out_dir / "guarded.parquet")
    loaded["addresses"].write_parquet(out_dir / "addresses.parquet")
    small = transfers.filter(pl.col("small"))
    summary = {
        **loaded["counts"],
        "line_usdt": line / MICRO,
        "small_inbound": small.height,
        "small_never_real_in_the_data": small.filter(pl.col("planted_until").is_null()).height,
        "small_with_lookalike_sender": small.filter(pl.col("lookalike_from").is_not_null()).height,
        "file_sha256": loaded["file_sha256"],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


def main() -> int:
    s = build()
    print(json.dumps({k: v for k, v in s.items() if k != "file_sha256"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
