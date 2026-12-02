"""P3 main pull (plan 2.3): query shape, seeds, months and the run's guards. No network."""

import hashlib
import re
from datetime import date

import polars as pl
import pyarrow as pa
import pytest

from frostline.bq import QueryRefused
from frostline.pull.transfers import (
    COLUMNS,
    PARTS,
    PULL_SQL,
    load_frozen,
    load_seeds,
    months,
    run,
)
from frostline.tron import hash_bucket, hex_to_base58


def made_up(i: int) -> str:
    return hex_to_base58(f"{i * 7919 + 12345:040x}")


def test_the_pull_covers_34_whole_months_and_never_the_held_out_period():
    ms = months()
    assert len(ms) == 34
    assert ms[0] == (date(2024, 1, 1), date(2024, 2, 1))
    assert ms[-1] == (date(2026, 10, 1), date(2026, 11, 1))
    assert all(a < b for a, b in ms)


def test_every_part_returns_the_same_columns_in_the_same_order():
    names = [c for c, _ in COLUMNS]
    for part in PARTS:
        # The alias closing each select item: followed by ", ", " FROM " or the end.
        assert re.findall(r" AS (\w+)(?=, | FROM |$)", part) == names


def test_the_query_reads_usdt_transfers_of_one_month_only():
    assert "address = @usdt AND event_signature = @transfer" in PULL_SQL
    assert "block_timestamp >= @start AND block_timestamp < @end" in PULL_SQL
    assert "removed" not in PULL_SQL


def test_the_hash_rule_in_sql_is_the_plan_rule_on_the_t_text():
    assert "MOD(CAST(CONCAT('0x', TO_HEX(SUBSTR(SHA256(t), 1, 4))) AS INT64), 200)" in PULL_SQL
    assert "bucket(tron_t(d.wallet)) = 0" in PULL_SQL


def test_seed_and_frozen_lists_are_joined_not_scanned_per_row():
    assert "IN UNNEST(@seeds)" not in PULL_SQL
    assert "IN UNNEST(@frozen)" not in PULL_SQL
    assert "FROM UNNEST(@seeds)" in PULL_SQL and "FROM UNNEST(@frozen)" in PULL_SQL


def test_the_output_guard_keeps_a_transfer_only_through_a_wallet_month_under_it():
    assert "WHERE wm.n <= @guard" in PULL_SQL
    assert "wm WHERE n > @guard" in PULL_SQL


def test_seeds_load_as_lowercase_0x_with_the_file_fingerprint(tmp_path):
    path = tmp_path / "seed_wallets.csv"
    path.write_text("wallet\n" + made_up(1) + "\n" + made_up(2) + "\n", encoding="utf-8")
    seeds, sha = load_seeds(path)
    assert seeds == sorted({"0x" + f"{i * 7919 + 12345:040x}" for i in (1, 2)})
    assert sha == hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_bad_seed_address_stops_the_load(tmp_path):
    path = tmp_path / "seed_wallets.csv"
    path.write_text("wallet\nTnotanaddress\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_seeds(path)


def test_frozen_wallets_are_those_with_a_freeze(tmp_path):
    path = tmp_path / "wallets.parquet"
    pl.DataFrame(
        {"wallet": [made_up(1), made_up(2)], "first_freeze_at": [1, None]},
        schema={"wallet": pl.Utf8, "first_freeze_at": pl.Int64},
    ).write_parquet(path)
    assert load_frozen(path) == ["0x" + f"{1 * 7919 + 12345:040x}"]


class FakeJob:
    def __init__(self, month: str):
        self.job_id = f"job-{month}"
        self.total_bytes_processed = 10
        self.total_bytes_billed = 10
        self.cache_hit = False
        self.month = month

    def result(self):
        return []

    def to_arrow(self, create_bqstorage_client=True):
        return pa.table({"part": ["transfer", "month_total"], "kept_transfers": [None, 1]})


class FakeClient:
    def __init__(self, per_month: int = 10):
        self.per_month = per_month
        self.ran = []

    def dry_run(self, sql, *, purpose, params=()):
        return self.per_month

    def run(self, sql, *, purpose, params=(), limit_bytes=None):
        self.ran.append(purpose)
        return FakeJob(purpose)


def seed_file(tmp_path):
    path = tmp_path / "seed_wallets.csv"
    path.write_text("wallet\n" + made_up(1) + "\n", encoding="utf-8")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_file(tmp_path):
    path = tmp_path / "wallets.parquet"
    pl.DataFrame({"wallet": [made_up(3)], "first_freeze_at": [1]}).write_parquet(path)
    return path


def test_the_run_refuses_a_seed_list_that_is_not_the_fixed_one(tmp_path):
    seeds, _ = seed_file(tmp_path)
    with pytest.raises(QueryRefused):
        run(
            FakeClient(),
            months()[:1],
            approved_bytes=10**12,
            seeds_path=seeds,
            registry_path=frozen_file(tmp_path),
            out_dir=tmp_path / "out",
            official_sha="0" * 64,
        )


def test_the_run_refuses_when_the_dry_runs_exceed_the_approved_bytes(tmp_path):
    seeds, sha = seed_file(tmp_path)
    client = FakeClient(per_month=600)
    with pytest.raises(QueryRefused):
        run(
            client,
            months()[:2],
            approved_bytes=1_000,
            seeds_path=seeds,
            registry_path=frozen_file(tmp_path),
            out_dir=tmp_path / "out",
            official_sha=sha,
        )
    assert client.ran == []


def test_the_run_writes_one_file_per_month_and_skips_months_already_pulled(tmp_path):
    seeds, sha = seed_file(tmp_path)
    out = tmp_path / "out"
    client = FakeClient()
    kwargs = dict(
        seeds_path=seeds, registry_path=frozen_file(tmp_path), out_dir=out, official_sha=sha
    )
    run(client, months()[:2], approved_bytes=1_000, **kwargs)
    assert sorted(p.name for p in out.glob("*.parquet")) == ["2024-01.parquet", "2024-02.parquet"]
    assert len(client.ran) == 2
    run(client, months()[:3], approved_bytes=1_000, **kwargs)
    assert len(client.ran) == 3


def test_the_verify_list_holds_made_up_addresses_and_their_python_buckets():
    from frostline.pull.transfers import verify_cases

    cases = verify_cases(50)
    assert len(cases) == 50
    for hex_form, t_text, bucket in cases:
        assert hex_to_base58(hex_form) == t_text
        assert hash_bucket(t_text) == bucket
