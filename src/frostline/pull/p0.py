"""P0 checks of the BigQuery TRON tables (plan 8.6 steps 5 and 7, 2.3, 2.8, 6.7, App. B).

    uv run python -m frostline.pull.p0 metadata          # free metadata, plus one minute of 2024
    uv run python -m frostline.pull.p0 delay             # timestamps only: how far BigQuery lags
    uv run python -m frostline.pull.p0 sizing [YYYY-MM]  # one month, September 2025 by default

Found on 2 December 2026: the dataset is a linked dataset whose tables are views on
another project's tables; addresses are '0x' + 40 lowercase hex; a USDT transfer is
event_signature 'Transfer(address,address,uint256)' with args [from, to, value].

Results are aggregates in data/interim/bigquery/ (git-ignored). No address is printed
or stored: sample values are described by their format only, and the download test
keeps a hashed key, never the address.
"""

from __future__ import annotations

import json
import string
import sys
import time
from datetime import UTC, date, datetime, timedelta
from typing import Any

from frostline.bq import DATASET, GuardedClient, check_window
from frostline.config import INTERIM, RAW, load_env, settings
from frostline.jsonl import append_jsonl
from frostline.tron import bigquery_form

OUT = INTERIM / "bigquery"
TABLES = ("blocks", "transactions", "logs", "receipts", "decoded_events")
TRANSFER = "Transfer(address,address,uint256)"
REGISTRY_SIGNATURES = {
    "freeze": "AddedBlackList(address)",
    "release": "RemovedBlackList(address)",
    "destroy": "DestroyedBlackFunds(address,uint256)",
}
PULL_MONTHS = 34  # January 2024 to October 2026 (plan 2.3)
HEX = set(string.hexdigits)
BASE58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")

# Timestamps only: the one read allowed to look at recent, held-out days (bq.check_window).
DELAY_SQL = "SELECT MAX(block_timestamp) AS latest FROM `{table}` WHERE block_timestamp >= @since"

FORMAT_SQL = """
SELECT
  COUNT(*) AS rows_in_minute,
  COUNTIF(address = @usdt) AS usdt_rows,
  ARRAY_AGG(DISTINCT event_signature IGNORE NULLS LIMIT 20) AS signatures,
  ARRAY_AGG(IF(event_signature = @transfer, STRUCT(address, TO_JSON_STRING(args) AS args), NULL)
            IGNORE NULLS LIMIT 2) AS transfer_rows
FROM `{dataset}.decoded_events`
WHERE block_timestamp >= TIMESTAMP('2024-01-01 00:00:00')
  AND block_timestamp < TIMESTAMP('2024-01-01 00:01:00')
"""

SIZING_SQL = """
WITH ev AS (
  SELECT block_timestamp AS ts, event_signature AS sig, args
  FROM `{dataset}.decoded_events`
  WHERE address = @usdt AND block_timestamp >= @start AND block_timestamp < @end
),
t AS (
  SELECT ts,
         JSON_VALUE(args, '$[0]') AS sender,
         JSON_VALUE(args, '$[1]') AS receiver,
         SAFE_CAST(JSON_VALUE(args, '$[2]') AS BIGNUMERIC) AS value
  FROM ev
  WHERE sig = @transfer
),
w AS (
  SELECT wallet, COUNT(*) AS n
  FROM t, UNNEST([sender, receiver]) AS wallet
  WHERE wallet IS NOT NULL
  GROUP BY wallet
)
SELECT
  (SELECT ARRAY_AGG(STRUCT(sig, n) ORDER BY n DESC)
     FROM (SELECT sig, COUNT(*) AS n FROM ev GROUP BY sig)) AS by_signature,
  (SELECT COUNT(*) FROM t) AS transfers,
  (SELECT COUNTIF(value = 0) FROM t) AS zero_value,
  (SELECT COUNTIF(value IS NULL) FROM t) AS unreadable_value,
  (SELECT CAST(SUM(value) / 1000000 AS FLOAT64) FROM t) AS usdt_moved,
  (SELECT COUNT(DISTINCT sender) FROM t WHERE value > 0) AS senders_nonzero,
  (SELECT COUNT(*) FROM w) AS active_wallets,
  (SELECT COUNTIF(n > @guard) FROM w) AS wallets_over_guard,
  (SELECT SUM(n) FROM w) AS wallet_rows_before_guard,
  (SELECT SUM(IF(n > @guard, 1, n)) FROM w) AS wallet_rows_after_guard,
  (SELECT ARRAY_AGG(STRUCT(bucket, wallets, wallet_rows) ORDER BY lo)
     FROM (SELECT CASE WHEN n = 1 THEN '1' WHEN n <= 10 THEN '2-10' WHEN n <= 100 THEN '11-100'
                       WHEN n <= 1000 THEN '101-1000' WHEN n <= @guard THEN '1001-guard'
                       ELSE 'over guard' END AS bucket,
                  MIN(n) AS lo, COUNT(*) AS wallets, SUM(n) AS wallet_rows
           FROM w GROUP BY bucket)) AS histogram,
  (SELECT ARRAY_AGG(STRUCT(day, n) ORDER BY day)
     FROM (SELECT DATE(ts) AS day, COUNT(*) AS n FROM t GROUP BY day)) AS per_day
"""

# Download-route test (plan 8.6 step 7). A stand-in 1-in-200 sample by FARM_FINGERPRINT,
# not the official hash rule (that needs the 'T...' text, P3); only a hashed key leaves BigQuery.
DOWNLOAD_SQL = """
WITH t AS (
  SELECT JSON_VALUE(args, '$[0]') AS sender,
         JSON_VALUE(args, '$[1]') AS receiver,
         SAFE_CAST(JSON_VALUE(args, '$[2]') AS BIGNUMERIC) AS value
  FROM `{dataset}.decoded_events`
  WHERE address = @usdt AND event_signature = @transfer
    AND block_timestamp >= @start AND block_timestamp < @end
)
SELECT FARM_FINGERPRINT(s.wallet) AS wallet_key, s.side, COUNT(*) AS n,
       CAST(SUM(t.value) / 1000000 AS FLOAT64) AS usdt
FROM t, UNNEST([STRUCT(t.sender AS wallet, 'out' AS side),
                STRUCT(t.receiver AS wallet, 'in' AS side)]) AS s
WHERE MOD(FARM_FINGERPRINT(s.wallet), 200) = 0
GROUP BY wallet_key, s.side
"""


def shape(value: Any) -> dict:
    """Describe a value's format without repeating it, so no address is ever printed."""
    if isinstance(value, dict):
        return {
            "type": "record",
            "keys": sorted(value),
            "fields": {k: shape(v) for k, v in value.items()},
        }
    if isinstance(value, list):
        return {"type": "list", "length": len(value), "items": [shape(v) for v in value[:2]]}
    if isinstance(value, str):
        text = value.strip()
        if text[:1] in "{[":
            try:
                parsed = json.loads(text)
            except ValueError:
                parsed = None
            if isinstance(parsed, dict):
                return {
                    "type": "json",
                    "json_keys": sorted(parsed),
                    "fields": {k: shape(v) for k, v in parsed.items()},
                }
            if isinstance(parsed, list):
                return {"type": "json_list", "items": [shape(v) for v in parsed]}
        body = value[2:] if value.startswith("0x") else value
        letters = [c for c in body if c.isalpha()]
        if body and set(body) <= HEX:
            charset = "hex"
        elif body and set(body) <= BASE58:
            charset = "base58"
        else:
            charset = "other"
        case = "none"
        if letters:
            if all(c.islower() for c in letters):
                case = "lower"
            elif all(c.isupper() for c in letters):
                case = "upper"
            else:
                case = "mixed"
        return {
            "type": "string",
            "length": len(value),
            "prefix": value[:2],
            "charset": charset,
            "case": case,
        }
    return {"type": type(value).__name__}


def describe_field(field: Any) -> dict:
    return {
        "name": field.name,
        "type": field.field_type,
        "mode": field.mode,
        "fields": [describe_field(f) for f in field.fields],
    }


def _params(**values: Any) -> list:
    from google.cloud import bigquery

    kinds = {str: "STRING", int: "INT64", datetime: "TIMESTAMP"}
    return [bigquery.ScalarQueryParameter(k, kinds[type(v)], v) for k, v in values.items()]


def _midnight(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def metadata(gc: GuardedClient) -> dict:
    """Dataset and table metadata (free), plus the format of one minute of January 2024."""
    client = gc.client
    dataset = client.get_dataset(DATASET)
    tables = {}
    for name in TABLES:
        t = client.get_table(f"{DATASET}.{name}")
        tables[name] = {
            "type": t.table_type,
            "modified_utc": t.modified.isoformat() if t.modified else None,
            "schema": [describe_field(f) for f in t.schema],
        }
    check_window(date(2024, 1, 1), date(2024, 1, 2))
    usdt = bigquery_form(settings()["contracts"]["usdt"])
    job = gc.run(
        FORMAT_SQL.format(dataset=DATASET),
        purpose="p0-format",
        params=_params(usdt=usdt, transfer=TRANSFER),
        limit_bytes=1_000_000_000,
    )
    row = next(iter(job.result()))
    return {
        "checked_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset_location": dataset.location,
        "dataset_type": dataset._properties.get("type"),
        "tables": tables,
        "first_minute_2024": {
            "rows": row.rows_in_minute,
            "usdt_rows_with_0x_form": row.usdt_rows,
            "signatures": list(row.signatures),
            "transfer_row_shapes": [shape(dict(r)) for r in row.transfer_rows],
            "bytes_billed": int(job.total_bytes_billed or 0),
        },
    }


def delay_window(today: date, months_back: int = 0) -> tuple[date, date]:
    """From the first day of the current (or an earlier) month to tomorrow."""
    start = today.replace(day=1)
    for _ in range(months_back):
        start = (start - timedelta(days=1)).replace(day=1)
    return start, today + timedelta(days=1)


def delay(gc: GuardedClient) -> dict:
    """How far each table's newest row is behind now (plan 8.6 step 7, risk 27)."""
    started = datetime.now(UTC)
    result = {"checked_utc": started.isoformat(timespec="seconds"), "tables": {}}
    # decoded_events only, the table the daily screen reads. On 2 Dec 2026 its dry run said
    # 0.03 GB; for `blocks` the dry run said 0.71 GB (billed 10 MB) and it was as fresh.
    for name in ("decoded_events",):
        latest, billed, answered = None, 0, started
        for months_back in (0, 1):
            start, end = delay_window(started.date(), months_back)
            check_window(start, end, timestamps_only=True)
            job = gc.run(
                DELAY_SQL.format(table=f"{DATASET}.{name}"),
                purpose=f"p0-delay-{name}",
                params=_params(since=_midnight(start)),
                limit_bytes=5_000_000_000,
            )
            billed += int(job.total_bytes_billed or 0)
            latest = next(iter(job.result())).latest
            answered = datetime.now(UTC)
            if latest is not None:
                break
        # Measured when the answer arrived, so it is an upper bound that includes query time.
        behind = (answered - latest).total_seconds() if latest else None
        result["tables"][name] = {
            "latest_utc": latest.isoformat() if latest else None,
            "answered_utc": answered.isoformat(timespec="seconds"),
            "seconds_behind_at_most": round(behind, 1) if behind is not None else None,
            "bytes_billed": billed,
        }
    return result


def sizing_window(month: str) -> tuple[date, date]:
    """'YYYY-MM' -> [first day, first day of next month), refused if it reaches held-out days."""
    start = datetime.strptime(month, "%Y-%m").date()
    end = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    check_window(start, end)
    return start, end


def expected_sample(active_wallets: int, rows_before: int, rows_after: int, rate: float) -> dict:
    """What a 1-in-200 hash sample of this month would return (plan 2.3)."""
    return {
        "sampled_wallets_per_month": round(active_wallets * rate),
        "sample_rows_before_guard_per_month": round(rows_before * rate),
        "sample_rows_after_guard_per_month": round(rows_after * rate),
        "sample_rows_before_guard_34_months_if_alike": round(rows_before * rate * PULL_MONTHS),
    }


def _registry_counts(start: date, end: date) -> dict[str, int]:
    import polars as pl

    path = INTERIM / "registry" / "events.parquet"
    if not path.is_file():
        return {}
    events = pl.read_parquet(path).filter(
        (pl.col("ts") >= _midnight(start)) & (pl.col("ts") < _midnight(end))
    )
    return dict(events.group_by("kind").len().rows())


def download_test(gc: GuardedClient, day: date) -> dict:
    """Bring a realistic result down to the laptop: Storage Read API first, REST if refused."""
    import pyarrow.parquet as pq

    check_window(day, day + timedelta(days=1))
    job = gc.run(
        DOWNLOAD_SQL.format(dataset=DATASET),
        purpose="p0-download-test",
        params=_params(
            usdt=bigquery_form(settings()["contracts"]["usdt"]),
            transfer=TRANSFER,
            start=_midnight(day),
            end=_midnight(day + timedelta(days=1)),
        ),
        limit_bytes=3_000_000_000,
    )
    attempts = []
    for route, use_storage in (("storage_read_api", True), ("rest_api", False)):
        began = time.monotonic()
        try:
            table = job.to_arrow(create_bqstorage_client=use_storage)
        except Exception as exc:  # noqa: BLE001 - record why a route failed, then try the next
            attempts.append({"route": route, "error": str(exc).splitlines()[0][:300]})
            continue
        seconds = round(time.monotonic() - began, 1)
        OUT.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, OUT / "p0_download_test.parquet")
        attempts.append({"route": route, "rows": table.num_rows, "seconds": seconds})
        return {
            "day": day.isoformat(),
            "route_used": route,
            "rows": table.num_rows,
            "bytes_in_memory": table.nbytes,
            "seconds": seconds,
            "bytes_billed": int(job.total_bytes_billed or 0),
            "attempts": attempts,
        }
    return {"day": day.isoformat(), "route_used": None, "attempts": attempts}


def sizing(gc: GuardedClient, month: str) -> dict:
    """One month of USDT activity: volume, active wallets and the sample size (plan 2.3)."""
    start, end = sizing_window(month)
    s = settings()
    guard = s["pull"]["output_guard_per_wallet_month"]
    job = gc.run(
        SIZING_SQL.format(dataset=DATASET),
        purpose="p0-sizing",
        params=_params(
            usdt=bigquery_form(s["contracts"]["usdt"]),
            transfer=TRANSFER,
            start=_midnight(start),
            end=_midnight(end),
            guard=guard,
        ),
    )
    r = next(iter(job.result()))
    by_sig = {x["sig"]: x["n"] for x in r.by_signature}
    registry = _registry_counts(start, end)
    return {
        "checked_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "month": month,
        "bytes_processed": int(job.total_bytes_processed or 0),
        "bytes_billed": int(job.total_bytes_billed or 0),
        "transfers": r.transfers,
        "zero_value_transfers": r.zero_value,
        "unreadable_values": r.unreadable_value,
        "usdt_moved": r.usdt_moved,
        "senders_with_nonzero_transfers": r.senders_nonzero,
        "active_wallets": r.active_wallets,
        "wallets_over_output_guard": r.wallets_over_guard,
        "output_guard": guard,
        "sample": expected_sample(
            r.active_wallets,
            r.wallet_rows_before_guard,
            r.wallet_rows_after_guard,
            s["rules"]["hash_rate"],
        ),
        "usdt_events_by_signature": by_sig,
        "registry_vs_bigquery": {
            kind: {"registry": registry.get(kind, 0), "bigquery": by_sig.get(sig, 0)}
            for kind, sig in REGISTRY_SIGNATURES.items()
        },
        "histogram": [dict(x) for x in r.histogram],
        "per_day": [{"day": x["day"].isoformat(), "n": x["n"]} for x in r.per_day],
        "download_test": download_test(gc, start + timedelta(days=14)),
    }


def _write(name: str, data: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"p0_{name}.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] not in ("metadata", "delay", "sizing") or len(args) > 2:
        print("usage: python -m frostline.pull.p0 metadata|delay|sizing [YYYY-MM]")
        return 2
    load_env()
    gc = GuardedClient()
    if args[0] == "metadata":
        data = metadata(gc)
        _write("metadata", data)
        for name, t in data["tables"].items():
            print(f"{name}: {t['type']}, {len(t['schema'])} columns, changed {t['modified_utc']}")
        print(json.dumps(data["first_minute_2024"], indent=1))
    elif args[0] == "delay":
        data = delay(gc)
        _write("delay", data)
        append_jsonl(RAW / "bigquery" / "delay.jsonl", [data])
        for name, t in data["tables"].items():
            print(
                f"{name}: newest row {t['latest_utc']}, at most "
                f"{t['seconds_behind_at_most']} s behind when the answer arrived"
            )
    else:
        data = sizing(gc, args[1] if len(args) == 2 else "2025-09")
        _write(f"sizing_{data['month']}", data)
        print(json.dumps({k: v for k, v in data.items() if k not in ("per_day",)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
