"""Guarded BigQuery access (plan 2.3, 6.6, 6.9, 8.6 step 5).

Every query is dry-run first and runs only if the dry run fits the per-query cap
from .env (BIGQUERY_MAX_BYTES_BILLED). The real run carries the same cap as
maximum_bytes_billed, rounded up to whole MiB because BigQuery bills whole MiB, so
BigQuery itself refuses anything larger. Each dry run, run
and refusal is appended to data/raw/bigquery/queries.jsonl (bytes and a hash of the
SQL, never the SQL text) for the quota table in progress.md.

Data from held_out_from onward stay untouched until the analysis lock. Callers state
the dates a query reads with check_window(); only a timestamps-only read (the delay
check, which reads no wallet, amount or label) may look at recent days.
"""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from google.cloud import bigquery

from frostline.config import RAW, settings
from frostline.jsonl import append_jsonl, read_jsonl

DATASET = "bigquery-public-data.goog_blockchain_tron_mainnet_us"
LOCATION = "US"
QUERY_LOG = RAW / "bigquery" / "queries.jsonl"
MIB = 1024 * 1024
FREE_TIER_BYTES = 1024**4  # BigQuery's free tier: 1 TiB of queries a month


def month_billed(month: str, log_path: Path = QUERY_LOG) -> int:
    """Bytes billed in a UTC month ("YYYY-MM") by the queries this laptop ran, from its log.
    Each laptop has its own log and its own Google Cloud project."""
    return sum(
        int(row.get("bytes_billed") or 0)
        for row in read_jsonl(log_path)
        if row.get("kind") == "run" and str(row.get("utc", "")).startswith(month)
    )


def billing_cap(limit: int) -> int:
    """The maximum_bytes_billed that lets a query of exactly `limit` bytes run.

    BigQuery rounds the bytes it bills up to the next MiB, so a cap of exactly the
    dry-run bytes is refused (first month of the main pull, 2 December 2026:
    "15002643957. 15003025408 or higher required"). The dry run is still checked
    against the exact limit; this adds less than 1 MiB per query.
    """
    return -(-limit // MIB) * MIB


class QueryRefused(RuntimeError):
    """A query was stopped before it ran: no cap, no project, too large, or held-out dates."""


def max_bytes_from_env() -> int:
    raw = os.environ.get("BIGQUERY_MAX_BYTES_BILLED", "").strip()
    if not raw:
        raise QueryRefused("BIGQUERY_MAX_BYTES_BILLED is not set in .env; no query runs without it")
    try:
        value = int(raw)
    except ValueError as exc:
        raise QueryRefused("BIGQUERY_MAX_BYTES_BILLED must be a whole number of bytes") from exc
    if value <= 0:
        raise QueryRefused("BIGQUERY_MAX_BYTES_BILLED must be above zero")
    return value


def project_from_env() -> str:
    project = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    if not project:
        raise QueryRefused("GOOGLE_CLOUD_PROJECT is not set in .env (collaborator-setup.md, 4)")
    return project


def check_window(start: date, end: date, *, timestamps_only: bool = False) -> None:
    """Refuse a read of the days [start, end) that touches held-out data (plan 6.6, 6.9)."""
    if not start < end:
        raise QueryRefused(f"empty or reversed window: {start} to {end}")
    held_out = settings()["splits"]["held_out_from"]
    if end > held_out and not timestamps_only:
        raise QueryRefused(
            f"the window {start} to {end} reaches {held_out} or later: "
            "held-out data stay untouched until the analysis lock"
        )


def _label(purpose: str) -> str:
    return re.sub(r"[^a-z0-9_-]", "-", purpose.lower())[:63] or "query"


def _sha(sql: str) -> str:
    return hashlib.sha256(sql.encode("utf-8")).hexdigest()


class GuardedClient:
    """A BigQuery client that dry-runs, caps and logs every query."""

    def __init__(
        self,
        client: Any | None = None,
        *,
        max_bytes: int | None = None,
        log_path: Path = QUERY_LOG,
    ):
        self.max_bytes = max_bytes if max_bytes is not None else max_bytes_from_env()
        if client is None:
            client = bigquery.Client(project=project_from_env(), location=LOCATION)
        self.client = client
        self.log_path = log_path

    def _log(self, **row: Any) -> None:
        stamp = datetime.now(UTC).isoformat(timespec="seconds")
        append_jsonl(self.log_path, [{"utc": stamp, **row}])

    def dry_run(self, sql: str, *, purpose: str, params: Sequence[Any] = ()) -> int:
        """Bytes the query would process. Dry runs are not charged (plan 2.3)."""
        config = bigquery.QueryJobConfig(
            dry_run=True, use_query_cache=False, query_parameters=list(params)
        )
        job = self.client.query(sql, job_config=config, location=LOCATION)
        n = int(job.total_bytes_processed or 0)
        self._log(purpose=purpose, kind="dry_run", bytes_processed=n, sql_sha256=_sha(sql))
        return n

    def run(
        self,
        sql: str,
        *,
        purpose: str,
        params: Sequence[Any] = (),
        limit_bytes: int | None = None,
    ) -> Any:
        """Dry-run, then run with maximum_bytes_billed set. Returns the finished job."""
        limit = self.max_bytes if limit_bytes is None else min(limit_bytes, self.max_bytes)
        n = self.dry_run(sql, purpose=purpose, params=params)
        if n > limit:
            self._log(purpose=purpose, kind="refused", bytes_processed=n, limit=limit)
            raise QueryRefused(
                f"{purpose}: the dry run says {n / 1e9:.2f} GB, above the limit of "
                f"{limit / 1e9:.2f} GB; it did not run"
            )
        config = bigquery.QueryJobConfig(
            maximum_bytes_billed=billing_cap(limit),
            query_parameters=list(params),
            labels={"frostline": _label(purpose)},
        )
        job = self.client.query(sql, job_config=config, location=LOCATION)
        job.result()
        self._log(
            purpose=purpose,
            kind="run",
            job_id=job.job_id,
            bytes_processed=int(job.total_bytes_processed or 0),
            bytes_billed=int(job.total_bytes_billed or 0),
            cache_hit=bool(job.cache_hit),
            sql_sha256=_sha(sql),
        )
        return job
