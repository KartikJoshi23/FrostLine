"""P3: the main pull of USDT transfers from BigQuery (plan 2.3; 9.2, P3).

    uv run python -m frostline.pull.transfers verify-hash  # the hash rule, BigQuery against Python
    uv run python -m frostline.pull.transfers dry-run      # bytes per month (dry runs are free)
    uv run python -m frostline.pull.transfers run --approved-bytes N [--months 2024-01:2026-10]

One query per month reads the USDT Transfer events of decoded_events once and returns four
parts in one result:

- transfer: every transfer that touches a picked wallet, which is a seed wallet (the list fixed
  before the pull) or one of the 1-in-200 hash sample (SHA-256 of the 'T...' text, first 4 bytes,
  modulo 200 is 0), unless every picked side of it is a wallet-month over the output guard;
- guard_summary: one row per picked wallet-month over the output guard (5,000 transfers);
- recipient_summary: one row per direct recipient of a frozen wallet's non-zero outflow in the
  month: totals in and out, the inflow from frozen wallets, and the largest recipient of its
  outflow;
- month_total: counts for the quality checks (plan 2.8).

BigQuery keeps addresses as '0x' + 40 lowercase hex (P0, 2 December 2026). The hash rule is defined
on the 'T...' text, so the query builds it with tron_t() (verified by verify-hash). The raw files
keep BigQuery's form; addresses are converted on load (plan 2.6, L10).

The run is gated: it needs the approved total of the dry runs typed on the command line (plan 2.3),
the seed list whose SHA-256 is fixed in config/settings.toml, and Kartik's decision on where the
pull runs (progress.md, section 9). Data from 1 November 2026 onward are never read here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from frostline.bq import DATASET, GuardedClient, QueryRefused, check_window
from frostline.config import FINAL, INTERIM, RAW, load_env, settings
from frostline.jsonl import append_jsonl
from frostline.tron import bigquery_form, hash_bucket, hex_to_base58, is_address

SEEDS = FINAL / "seed_wallets.csv"
REGISTRY = INTERIM / "registry" / "wallets.parquet"
PULL_DIR = RAW / "bigquery" / "pull"
TRANSFER = "Transfer(address,address,uint256)"

UDF_SQL = r'''
CREATE TEMP FUNCTION b58(h STRING) RETURNS STRING LANGUAGE js AS r"""
  const A = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';
  let n = BigInt('0x' + h);
  let s = '';
  while (n > 0n) { s = A[Number(n % 58n)] + s; n = n / 58n; }
  for (let i = 0; i + 1 < h.length && h.substr(i, 2) === '00'; i += 2) s = '1' + s;
  return s;
""";
CREATE TEMP FUNCTION tron_t(a STRING) AS (
  b58(TO_HEX(CONCAT(FROM_HEX(CONCAT('41', SUBSTR(a, 3))),
                    SUBSTR(SHA256(SHA256(FROM_HEX(CONCAT('41', SUBSTR(a, 3))))), 1, 4))))
);
CREATE TEMP FUNCTION bucket(t STRING) AS (
  MOD(CAST(CONCAT('0x', TO_HEX(SUBSTR(SHA256(t), 1, 4))) AS INT64), 200)
);
'''

WITH_SQL = """
WITH t AS (
  SELECT block_timestamp AS ts, transaction_hash AS tx, log_index,
         JSON_VALUE(args, '$[0]') AS src,
         JSON_VALUE(args, '$[1]') AS dst,
         SAFE_CAST(JSON_VALUE(args, '$[2]') AS INT64) AS amount_micro
  FROM `{dataset}.decoded_events`
  WHERE address = @usdt AND event_signature = @transfer
    AND block_timestamp >= @start AND block_timestamp < @end
),
seeds AS (SELECT DISTINCT w AS wallet FROM UNNEST(@seeds) AS w),
frozen AS (SELECT DISTINCT w AS wallet FROM UNNEST(@frozen) AS w),
sides AS (
  SELECT t.tx, t.log_index, t.amount_micro, x.side, x.wallet, x.other
  FROM t, UNNEST([STRUCT('out' AS side, t.src AS wallet, t.dst AS other),
                  STRUCT('in' AS side, t.dst AS wallet, t.src AS other)]) AS x
  WHERE x.wallet IS NOT NULL
),
wallets AS (
  SELECT d.wallet, bucket(tron_t(d.wallet)) = 0 AS sampled, s.wallet IS NOT NULL AS seed
  FROM (SELECT DISTINCT wallet FROM sides) AS d
  LEFT JOIN seeds AS s USING (wallet)
),
wm AS (
  SELECT x.wallet, COUNT(*) AS n,
         COUNTIF(x.side = 'in') AS n_in, COUNTIF(x.side = 'out') AS n_out,
         SUM(IF(x.side = 'in', x.amount_micro, 0)) AS in_micro,
         SUM(IF(x.side = 'out', x.amount_micro, 0)) AS out_micro
  FROM sides AS x JOIN wallets AS p USING (wallet)
  WHERE p.sampled OR p.seed
  GROUP BY x.wallet
),
keep AS (
  SELECT DISTINCT x.tx, x.log_index
  FROM sides AS x JOIN wm USING (wallet)
  WHERE wm.n <= @guard
),
rcp AS (
  SELECT DISTINCT t.dst AS wallet
  FROM t JOIN frozen AS f ON t.src = f.wallet
  WHERE t.amount_micro > 0 AND t.dst IS NOT NULL
),
rflow AS (
  SELECT x.tx, x.amount_micro, x.side, x.wallet, x.other, f.wallet IS NOT NULL AS other_frozen
  FROM sides AS x JOIN rcp USING (wallet)
  LEFT JOIN frozen AS f ON x.other = f.wallet
),
rsum AS (
  SELECT wallet,
         COUNTIF(side = 'in') AS n_in, COUNTIF(side = 'out') AS n_out,
         SUM(IF(side = 'in', amount_micro, 0)) AS in_micro,
         SUM(IF(side = 'out', amount_micro, 0)) AS out_micro,
         SUM(IF(side = 'in' AND other_frozen, amount_micro, 0)) AS from_frozen_micro
  FROM rflow GROUP BY wallet
),
rtop AS (
  SELECT wallet, other AS top_recipient, amt AS top_recipient_micro
  FROM (
    SELECT wallet, other, SUM(amount_micro) AS amt,
           ROW_NUMBER() OVER (PARTITION BY wallet ORDER BY SUM(amount_micro) DESC, other) AS rk
    FROM rflow WHERE side = 'out' AND other IS NOT NULL
    GROUP BY wallet, other
  )
  WHERE rk = 1
)
"""

COLUMNS = [
    ("part", "STRING"),
    ("month", "DATE"),
    ("ts", "TIMESTAMP"),
    ("tx", "STRING"),
    ("log_index", "INT64"),
    ("src", "STRING"),
    ("dst", "STRING"),
    ("amount_micro", "INT64"),
    ("wallet", "STRING"),
    ("n_in", "INT64"),
    ("n_out", "INT64"),
    ("in_micro", "INT64"),
    ("out_micro", "INT64"),
    ("from_frozen_micro", "INT64"),
    ("top_recipient", "STRING"),
    ("top_recipient_micro", "INT64"),
    ("transfers", "INT64"),
    ("zero_value", "INT64"),
    ("unreadable_amount", "INT64"),
    ("active_wallets", "INT64"),
    ("sampled_wallets", "INT64"),
    ("seed_wallets", "INT64"),
    ("guarded_wallets", "INT64"),
    ("kept_transfers", "INT64"),
]


def select_part(part: str, source: str, values: dict[str, str]) -> str:
    """One SELECT of the union, with every column in COLUMNS order and typed NULLs elsewhere."""
    unknown = set(values) - {name for name, _ in COLUMNS[2:]}
    if unknown:
        raise ValueError(f"unknown columns: {sorted(unknown)}")
    cols = [f"'{part}' AS part", "DATE(@start) AS month"]
    for name, kind in COLUMNS[2:]:
        expr = values.get(name, f"CAST(NULL AS {kind})")
        cols.append(f"{expr} AS {name}")
    return "SELECT " + ", ".join(cols) + (f" FROM {source}" if source else "")


PARTS = [
    select_part(
        "transfer",
        "t JOIN keep USING (tx, log_index)",
        {
            "ts": "ts",
            "tx": "tx",
            "log_index": "log_index",
            "src": "src",
            "dst": "dst",
            "amount_micro": "amount_micro",
        },
    ),
    select_part(
        "guard_summary",
        "wm WHERE n > @guard",
        {
            "wallet": "wallet",
            "n_in": "n_in",
            "n_out": "n_out",
            "in_micro": "in_micro",
            "out_micro": "out_micro",
        },
    ),
    select_part(
        "recipient_summary",
        "rsum LEFT JOIN rtop USING (wallet)",
        {
            "wallet": "wallet",
            "n_in": "n_in",
            "n_out": "n_out",
            "in_micro": "in_micro",
            "out_micro": "out_micro",
            "from_frozen_micro": "from_frozen_micro",
            "top_recipient": "top_recipient",
            "top_recipient_micro": "top_recipient_micro",
        },
    ),
    select_part(
        "month_total",
        "",
        {
            "transfers": "(SELECT COUNT(*) FROM t)",
            "zero_value": "(SELECT COUNTIF(amount_micro = 0) FROM t)",
            "unreadable_amount": "(SELECT COUNTIF(amount_micro IS NULL) FROM t)",
            "active_wallets": "(SELECT COUNT(*) FROM wallets)",
            "sampled_wallets": "(SELECT COUNTIF(sampled) FROM wallets)",
            "seed_wallets": "(SELECT COUNTIF(seed) FROM wallets)",
            "guarded_wallets": "(SELECT COUNTIF(n > @guard) FROM wm)",
            "kept_transfers": "(SELECT COUNT(*) FROM keep)",
        },
    ),
]

PULL_SQL = UDF_SQL + WITH_SQL.format(dataset=DATASET) + "\nUNION ALL\n".join(PARTS)


def months() -> list[tuple[date, date]]:
    """Every whole month from data_start to the day before held_out_from (plan 2.3, 2.7)."""
    splits = settings()["splits"]
    out, start = [], splits["data_start"]
    while start < splits["held_out_from"]:
        end = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
        check_window(start, end)
        out.append((start, end))
        start = end
    return out


def load_seeds(path: Path = SEEDS) -> tuple[list[str], str]:
    """Seed wallets in BigQuery's form, and the SHA-256 of the file (plan 2.3)."""
    import polars as pl

    raw = path.read_bytes()
    wallets = pl.read_csv(path)["wallet"].to_list()
    bad = [w for w in wallets if not is_address(w)]
    if bad:
        raise ValueError(f"{len(bad)} seed rows are not TRON addresses")
    return sorted({bigquery_form(w) for w in wallets}), hashlib.sha256(raw).hexdigest()


def load_frozen(path: Path = REGISTRY) -> list[str]:
    """Registry wallets with a freeze, in BigQuery's form (for the recipient summaries)."""
    import polars as pl

    w = pl.read_parquet(path, columns=["wallet", "first_freeze_at"])
    frozen = w.filter(pl.col("first_freeze_at").is_not_null())["wallet"].to_list()
    return sorted({bigquery_form(x) for x in frozen})


def _params(start: date, end: date, seeds: Sequence[str], frozen: Sequence[str]) -> list:
    from google.cloud import bigquery

    s = settings()
    return [
        bigquery.ScalarQueryParameter("usdt", "STRING", bigquery_form(s["contracts"]["usdt"])),
        bigquery.ScalarQueryParameter("transfer", "STRING", TRANSFER),
        bigquery.ScalarQueryParameter(
            "start", "TIMESTAMP", datetime(*start.timetuple()[:3], tzinfo=UTC)
        ),
        bigquery.ScalarQueryParameter(
            "end", "TIMESTAMP", datetime(*end.timetuple()[:3], tzinfo=UTC)
        ),
        bigquery.ScalarQueryParameter("guard", "INT64", s["pull"]["output_guard_per_wallet_month"]),
        bigquery.ArrayQueryParameter("seeds", "STRING", list(seeds)),
        bigquery.ArrayQueryParameter("frozen", "STRING", list(frozen)),
    ]


def dry_run(
    gc: Any, windows: Sequence[tuple[date, date]], seeds: Sequence[str], frozen: Sequence[str]
) -> dict[str, int]:
    """Bytes each month's query would process. Dry runs read no rows and are not charged."""
    return {
        f"{a:%Y-%m}": gc.dry_run(
            PULL_SQL, purpose=f"p3-dry-{a:%Y-%m}", params=_params(a, b, seeds, frozen)
        )
        for a, b in windows
    }


def verify_cases(n: int = 500) -> list[tuple[str, str, int]]:
    """Made-up addresses, with their 'T...' text and their bucket as Python computes them."""
    cases = []
    for i in range(n):
        hex_form = f"0x{i * 7919 + 12345:040x}"
        t_text = hex_to_base58(hex_form)
        cases.append((hex_form, t_text, hash_bucket(t_text)))
    return cases


def verify_hash(gc: Any, n: int = 500) -> dict:
    """Run tron_t() and bucket() in BigQuery on made-up addresses and compare with Python."""
    from google.cloud import bigquery

    cases = verify_cases(n)
    job = gc.run(
        UDF_SQL + "SELECT a, tron_t(a) AS t, bucket(tron_t(a)) AS b FROM UNNEST(@addrs) AS a",
        purpose="p3-verify-hash",
        params=[bigquery.ArrayQueryParameter("addrs", "STRING", [c[0] for c in cases])],
        limit_bytes=10_000_000,
    )
    got = {r.a: (r.t, r.b) for r in job.result()}
    same_t = sum(got.get(h, (None, None))[0] == t for h, t, _ in cases)
    same_b = sum(got.get(h, (None, None))[1] == b for h, _, b in cases)
    return {
        "addresses": n,
        "same_t_text": same_t,
        "same_bucket": same_b,
        "bytes_billed": int(job.total_bytes_billed or 0),
    }


def _download(job: Any) -> tuple[Any, str]:
    """The query result as an Arrow table: the Storage Read API first, the REST API if refused."""
    try:
        return job.to_arrow(create_bqstorage_client=True), "storage_read_api"
    except Exception:  # noqa: BLE001 - the REST route is the fallback, as tested in P0
        return job.to_arrow(create_bqstorage_client=False), "rest_api"


def run(
    gc: Any,
    windows: Sequence[tuple[date, date]],
    approved_bytes: int,
    *,
    seeds_path: Path = SEEDS,
    registry_path: Path = REGISTRY,
    out_dir: Path = PULL_DIR,
    official_sha: str | None = None,
) -> list[dict]:
    """⛔ The main pull (plan 2.3): one raw Parquet file per month; pulled months are kept."""
    import pyarrow.parquet as pq

    seeds, seed_sha = load_seeds(seeds_path)
    official = official_sha or settings()["pull"]["seed_sha256"]
    if seed_sha != official:
        raise QueryRefused(
            "this seed list is not the one fixed before the pull (plan 2.3; progress.md, 8): "
            f"its SHA-256 is {seed_sha[:12]}..., the fixed one is {official[:12]}..."
        )
    frozen = load_frozen(registry_path)
    todo = [(a, b) for a, b in windows if not (out_dir / f"{a:%Y-%m}.parquet").exists()]
    sizes = dry_run(gc, todo, seeds, frozen)
    total = sum(sizes.values())
    if total > approved_bytes:
        raise QueryRefused(
            f"the dry runs total {total / 1e9:.1f} GB, "
            f"above the approved {approved_bytes / 1e9:.1f} GB"
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    done = []
    for a, b in todo:
        month = f"{a:%Y-%m}"
        began = time.monotonic()
        job = gc.run(
            PULL_SQL,
            purpose=f"p3-pull-{month}",
            params=_params(a, b, seeds, frozen),
            limit_bytes=sizes[month],
        )
        table, route = _download(job)
        tmp = out_dir / f"{month}.parquet.tmp"
        pq.write_table(table, tmp)
        os.replace(tmp, out_dir / f"{month}.parquet")
        parts = {}
        for p in table.column("part").to_pylist():
            parts[p] = parts.get(p, 0) + 1
        row = {
            "month": month,
            "finished_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "job_id": job.job_id,
            "bytes_billed": int(job.total_bytes_billed or 0),
            "rows_by_part": parts,
            "route": route,
            "seconds": round(time.monotonic() - began, 1),
            "seed_sha256": seed_sha,
            "frozen_wallets": len(frozen),
        }
        append_jsonl(out_dir / "pulls.jsonl", [row])
        done.append(row)
    return done


def _month_windows(spec: str | None) -> list[tuple[date, date]]:
    all_months = months()
    if not spec:
        return all_months
    first, _, last = spec.partition(":")
    last = last or first
    return [(a, b) for a, b in all_months if first <= f"{a:%Y-%m}" <= last]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m frostline.pull.transfers")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify-hash")
    d = sub.add_parser("dry-run")
    d.add_argument("--months")
    r = sub.add_parser("run")
    r.add_argument("--approved-bytes", type=int, required=True)
    r.add_argument("--months")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    load_env()
    if args.cmd == "verify-hash":
        print(json.dumps(verify_hash(GuardedClient()), indent=1))
        return 0
    windows = _month_windows(args.months)
    if args.cmd == "dry-run":
        seeds, seed_sha = load_seeds()
        frozen = load_frozen()
        sizes = dry_run(GuardedClient(), windows, seeds, frozen)
        report = {
            "checked_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "seed_sha256": seed_sha,
            "seed_list_is_the_fixed_one": seed_sha == settings()["pull"]["seed_sha256"],
            "seed_wallets": len(seeds),
            "frozen_wallets": len(frozen),
            "bytes_by_month": sizes,
            "total_bytes": sum(sizes.values()),
        }
        out = INTERIM / "bigquery" / "p3_dry_run.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=1), encoding="utf-8")
        for month, n in sizes.items():
            print(f"{month}: {n / 1e9:7.2f} GB")
        print(
            f"total: {report['total_bytes'] / 1e9:.1f} GB over {len(sizes)} months; "
            f"written to {out}"
        )
        return 0
    # The approved bytes replace the per-query cap from .env for this command only (plan 2.3).
    gc = GuardedClient(max_bytes=args.approved_bytes)
    for row in run(gc, windows, args.approved_bytes):
        print(json.dumps(row))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
