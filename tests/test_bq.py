"""The BigQuery guard (plan 2.3, 6.6, 6.9, 8.6 step 5). No network: a fake client stands in."""

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from frostline.bq import (
    MIB,
    GuardedClient,
    QueryRefused,
    billing_cap,
    check_window,
    max_bytes_from_env,
    project_from_env,
)
from frostline.config import settings

CAP = 25_000_000_000
HELD_OUT = settings()["splits"]["held_out_from"]


class FakeJob:
    def __init__(self, n: int, job_id: str = "job-1"):
        self.total_bytes_processed = n
        self.total_bytes_billed = n
        self.job_id = job_id
        self.cache_hit = False

    def result(self):
        return []


class FakeClient:
    """Records every job config; every query 'processes' the same number of bytes."""

    def __init__(self, n: int):
        self.n = n
        self.configs = []

    def query(self, sql, job_config=None, location=None):
        self.configs.append(job_config)
        return FakeJob(self.n)


def guarded(n: int, tmp_path, cap: int = CAP) -> tuple[GuardedClient, FakeClient]:
    fake = FakeClient(n)
    return GuardedClient(fake, max_bytes=cap, log_path=tmp_path / "queries.jsonl"), fake


def test_query_over_the_cap_is_refused_after_the_dry_run_only(tmp_path):
    client, fake = guarded(CAP + 1, tmp_path)
    with pytest.raises(QueryRefused):
        client.run("SELECT 1", purpose="test")
    assert len(fake.configs) == 1
    assert fake.configs[0].dry_run is True


def test_query_within_the_cap_runs_after_a_dry_run_and_with_the_cap_set(tmp_path):
    client, fake = guarded(1_000, tmp_path)
    client.run("SELECT 1", purpose="test")
    dry, real = fake.configs
    assert dry.dry_run is True
    assert not real.dry_run
    assert real.maximum_bytes_billed == billing_cap(CAP)


def test_a_lower_limit_wins_and_a_higher_one_never_lifts_the_cap(tmp_path):
    client, fake = guarded(1_000, tmp_path)
    client.run("SELECT 1", purpose="test", limit_bytes=5_000)
    assert fake.configs[-1].maximum_bytes_billed == billing_cap(5_000)
    client.run("SELECT 1", purpose="test", limit_bytes=CAP * 10)
    assert fake.configs[-1].maximum_bytes_billed == billing_cap(CAP)
    with pytest.raises(QueryRefused):
        client.run("SELECT 1", purpose="test", limit_bytes=999)


def test_billing_cap_is_what_bigquery_asked_for_in_the_first_pull_month():
    # 2 December 2026, 2024-01: "Query exceeded limit for bytes billed: 15002643957.
    # 15003025408 or higher required."
    assert billing_cap(15_002_643_957) == 15_003_025_408


@given(st.integers(min_value=1, max_value=10**13))
def test_billing_cap_rounds_up_to_whole_mib_and_adds_less_than_one_mib(limit):
    cap = billing_cap(limit)
    assert cap % MIB == 0
    assert limit <= cap < limit + MIB


def test_the_log_records_bytes_but_not_the_sql_text(tmp_path):
    client, _ = guarded(1_000, tmp_path)
    client.run("SELECT 'a secret-looking literal'", purpose="test")
    log = (tmp_path / "queries.jsonl").read_text(encoding="utf-8")
    assert '"kind":"dry_run"' in log
    assert '"kind":"run"' in log
    assert '"bytes_processed":1000' in log
    assert "secret-looking" not in log


def test_cap_and_project_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("BIGQUERY_MAX_BYTES_BILLED", "25000000000")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "some-project")
    assert max_bytes_from_env() == CAP
    assert project_from_env() == "some-project"


@pytest.mark.parametrize("value", ["", "25 GB", "0", "-5"])
def test_no_query_runs_without_a_valid_cap(monkeypatch, value):
    monkeypatch.setenv("BIGQUERY_MAX_BYTES_BILLED", value)
    with pytest.raises(QueryRefused):
        max_bytes_from_env()


def test_no_query_runs_without_a_project(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "")
    with pytest.raises(QueryRefused):
        project_from_env()


def test_the_last_month_before_the_held_out_period_is_allowed():
    check_window(date(2026, 10, 1), date(2026, 11, 1))


def test_any_held_out_day_is_refused():
    with pytest.raises(QueryRefused):
        check_window(date(2026, 10, 1), date(2026, 11, 2))
    with pytest.raises(QueryRefused):
        check_window(date(2026, 11, 1), date(2026, 12, 1))


def test_timestamps_only_reads_may_look_at_recent_days():
    check_window(date(2026, 12, 1), date(2026, 12, 3), timestamps_only=True)


def test_empty_or_reversed_windows_are_refused():
    with pytest.raises(QueryRefused):
        check_window(date(2026, 10, 1), date(2026, 10, 1))
    with pytest.raises(QueryRefused):
        check_window(date(2026, 10, 2), date(2026, 10, 1))


@given(
    start_offset=st.integers(min_value=0, max_value=1000),
    length=st.integers(min_value=1, max_value=400),
)
def test_no_window_that_reaches_held_out_data_is_ever_allowed(start_offset, length):
    start = settings()["splits"]["data_start"] + timedelta(days=start_offset)
    end = start + timedelta(days=length)
    if end > HELD_OUT:
        with pytest.raises(QueryRefused):
            check_window(start, end)
    else:
        check_window(start, end)
