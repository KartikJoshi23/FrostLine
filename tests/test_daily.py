"""P12's daily list job (plan 6.9), steps 1 to 4, on made-up data.

No network: a stand-in TronGrid answers /v1/accounts/{address}/transactions/trc20 in pages, and a
stand-in BigQuery client only reports bytes. Every wallet is made up (tests/p4world.py), and the
scores of the stand-in model are never written or printed by the job.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import httpx
import joblib
import numpy as np
import polars as pl
import pytest
from opentimestamps.core.notary import BitcoinBlockHeaderAttestation, PendingAttestation
from opentimestamps.core.timestamp import Timestamp
from polars.testing import assert_frame_equal

from frostline import kg
from frostline.bq import FREE_TIER_BYTES, GuardedClient, QueryRefused
from frostline.clean import transfers as clean
from frostline.config import settings
from frostline.controls import sets as controls
from frostline.features import build
from frostline.live.quota import DailyQuota
from frostline.models import data
from frostline.trial import daily, lists, stamp
from frostline.trongrid import TronGrid
from p4world import plain, transfer_frame

USDT = settings()["contracts"]["usdt"]
DAY = date(2025, 12, 10)  # a Tune-month day: open before the analysis lock
T = datetime(2025, 12, 10, tzinfo=UTC)
W, X, Y, Z, S, P, FZ, A1, B1, C1, D1, *MORE = plain(40, skip=700)
ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}")


def before(days: float = 0, hours: float = 0) -> datetime:
    return T - timedelta(days=days, hours=hours)


def record(ts, src, dst, usdt, tx=None, kind="Transfer", token=USDT) -> dict:
    """One item as TronGrid's account endpoint returns it."""
    tx = tx or hashlib.sha256(f"{ts}{src}{dst}{usdt}".encode()).hexdigest()
    return {
        "transaction_id": tx,
        "token_info": {"symbol": "USDT", "address": token, "decimals": 6, "name": "Tether USD"},
        "block_timestamp": int(ts.timestamp() * 1000),
        "from": src,
        "to": dst,
        "type": kind,
        "value": str(round(usdt * 1_000_000)),
    }


def views_of(rows: list[tuple]) -> dict[str, list[dict]]:
    """Each wallet's view: the records that touch it, as the account endpoint lists them."""
    views: dict[str, list[dict]] = {}
    for ts, src, dst, usdt in rows:
        r = record(ts, src, dst, usdt)
        for w in {src, dst}:
            views.setdefault(w, []).append(r)
    return views


DAILY_USAGE = {"Error": "Exceed the user daily usage (3000000)"}  # TronGrid, 4 December 2026


class FakeTronGrid:
    """Serves each account's records newest first, per_page at a time, with links.next; after
    refuse_after requests it answers 429 as TronGrid does once a key's day is used up."""

    def __init__(
        self,
        views: dict[str, list[dict]],
        per_page: int = 3,
        refuse_after: int | None = None,
        crash_after: int | None = None,
    ):
        self.views, self.per_page, self.refuse_after = views, per_page, refuse_after
        self.crash_after = crash_after  # after that many requests the laptop falls asleep
        self.windows: dict[str, tuple[int, int]] = {}
        self.requests = 0
        self.client = TronGrid(api_key="", min_interval=0)
        self.client._http = httpx.Client(
            base_url="https://api.trongrid.io", transport=httpx.MockTransport(self.handler)
        )

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests += 1
        if self.crash_after is not None and self.requests > self.crash_after:
            raise RuntimeError("the laptop fell asleep")
        if self.refuse_after is not None and self.requests > self.refuse_after:
            return httpx.Response(429, json=DAILY_USAGE)
        wallet = re.match(r"/v1/accounts/(\w+)/transactions/trc20", request.url.path).group(1)
        q = request.url.params
        if "fingerprint" in q:
            start, (lo, hi) = int(q["fingerprint"]), self.windows[wallet]
        else:
            assert q["contract_address"] == USDT
            assert q["order_by"] == "block_timestamp,desc"
            assert q["only_confirmed"] == "true"
            start, lo, hi = 0, int(q["min_timestamp"]), int(q["max_timestamp"])
            self.windows[wallet] = (lo, hi)
        rows = sorted(
            (r for r in self.views.get(wallet, []) if lo <= r["block_timestamp"] <= hi),
            key=lambda r: -r["block_timestamp"],
        )
        page = rows[start : start + self.per_page]
        meta: dict = {"page_size": len(page)}
        nxt = start + self.per_page
        if nxt < len(rows):
            meta["fingerprint"] = str(nxt)
            meta["links"] = {
                "next": f"https://api.trongrid.io/v1/accounts/{wallet}/transactions/trc20"
                f"?fingerprint={nxt}"
            }
        return httpx.Response(200, json={"data": page, "success": True, "meta": meta})


def quota(tmp_path, cap: int = 20_000) -> DailyQuota:
    return DailyQuota(tmp_path / "quota.json", cap=cap, clock=lambda: T.timestamp() + 3600)


def choices(**kw) -> daily.Choices:
    return daily.Choices(**{"calls_per_run": 1000, "pages_per_wallet": 10, **kw})


def facts() -> pl.DataFrame:
    rows = [
        ("issuer:tether", f"wallet:{FZ}", "froze", before(40)),  # public before t
        (f"wallet:{A1}", f"wallet:{FZ}", "paid", before(50)),  # A1: a shared funder by t
    ]
    return build.local_facts(
        pl.DataFrame(
            [
                {"src": s, "dst": d, "relation": r, "known_from": k, "source": "made up"}
                for s, d, r, k in rows
            ],
            schema=kg.EDGE_SCHEMA,
        )
    )


# The made-up 180 days of W and X: every kind of transfer the features handle.
ROWS = [
    (before(170), A1, W, 120),
    (before(100), W, B1, 50),
    (before(60), B1, W, 300),
    (before(30), P, W, 2),  # planted: P never sends more than 10
    (before(20), W, FZ, 40),  # to a wallet whose freeze was public
    (before(10), A1, W, 5),  # small, but A1 had sent more than 10 before
    (before(25), D1, X, 400),
    (before(3), W, X, 70),  # seen from both sides
    (before(2), X, C1, 20),
    (before(1), D1, X, 15),
    (before(0, 5), X, W, 3),
]


# --- when the job may run ----------------------------------------------------------------------


def lock_files(tmp_path, recorded: bool):
    lock, progress = tmp_path / "analysis-lock.md", tmp_path / "progress.md"
    lock.write_text("the locked rules\n", encoding="utf-8")
    digest = hashlib.sha256(lock.read_bytes()).hexdigest()
    progress.write_text(f"lock: {digest if recorded else 'not yet'}\n", encoding="utf-8")
    return {"lock": lock, "progress": progress}


def test_held_out_days_stay_shut_until_the_lock(tmp_path):
    shut = lock_files(tmp_path, recorded=False)
    assert daily.check_run(DAY, rehearsal=True, **shut) == T
    assert daily.check_run(date(2026, 11, 1), rehearsal=True, **shut) == datetime(
        2026, 11, 1, tzinfo=UTC
    )  # the window ends at the held-out start, so it does not touch it
    with pytest.raises(daily.JobRefused, match="held-out"):
        daily.check_run(date(2026, 11, 2), rehearsal=True, **shut)
    with pytest.raises(daily.JobRefused, match="live list needs the analysis lock"):
        daily.check_run(DAY, rehearsal=False, **shut)
    opened = lock_files(tmp_path, recorded=True)
    assert daily.check_run(date(2026, 12, 5), rehearsal=False, **opened) == datetime(
        2026, 12, 5, tzinfo=UTC
    )


# --- step 1: the screen ------------------------------------------------------------------------


class FakeJob:
    def __init__(self, n: int, rows: list):
        self.total_bytes_processed = self.total_bytes_billed = n
        self.job_id, self.cache_hit, self.rows = "job-1", False, rows

    def result(self):
        return self.rows


class FakeBigQuery:
    def __init__(self, n: int, rows: list):
        self.n, self.rows, self.sql, self.configs = n, rows, [], []

    def query(self, sql, job_config=None, location=None):
        self.sql.append(sql)
        self.configs.append(job_config)
        return FakeJob(self.n, self.rows)


def test_the_screen_dry_runs_freely_and_runs_only_within_the_approved_bytes(tmp_path):
    rows = [SimpleNamespace(wallet=w, value=v, active=12_345) for w, v in [(W, 9e6), (X, 5e6)]]
    fake = FakeBigQuery(4_300_000_000, rows)
    client = GuardedClient(fake, max_bytes=10_000_000_000, log_path=tmp_path / "q.jsonl")
    store = tmp_path / "store"
    opened = lock_files(tmp_path, recorded=False)
    c = choices(screen_number="usdt_7d", screen_cap=2)

    dry = daily.screen(DAY, client, c, rehearsal=True, approved_bytes=None, store=store, **opened)
    assert dry["dry_run_bytes"] == 4_300_000_000 and not store.exists()
    sql = fake.sql[0]
    assert "usdt_7d AS value" in sql and "LIMIT @cap" in sql and "decoded_events" in sql
    params = {p.name: p.value for p in fake.configs[0].query_parameters}
    assert params["cap"] == 2 and params["end"] == T and params["start"] == T - timedelta(days=7)

    with pytest.raises(QueryRefused):
        daily.screen(DAY, client, c, rehearsal=True, approved_bytes=10**9, store=store, **opened)
    got = daily.screen(
        DAY, client, c, rehearsal=True, approved_bytes=5 * 10**9, store=store, **opened
    )
    assert got["screened"] == 2 and got["active_7d"] == 12_345
    folder = daily.day_store(DAY, rehearsal=True, store=store)
    assert pl.read_parquet(folder / "screen.parquet")["wallet"].to_list() == [W, X]
    assert not ADDRESS.search((folder / "funnel.json").read_text("utf-8"))
    with pytest.raises(daily.JobRefused, match="unknown screen number"):
        daily.screen_sql("score_7d")


# --- step 2: the history -----------------------------------------------------------------------


def test_history_follows_the_pages_and_keeps_usdt_transfers_only(tmp_path):
    tx = "ab" * 32
    view = [
        record(before(5), A1, W, 10, tx=tx),
        record(before(5), A1, W, 10, tx=tx),  # the same transfer twice in one transaction
        record(before(4), W, B1, 0),  # zero value: left out, counted
        record(before(3), W, B1, 7, kind="Approval"),  # not a transfer
        record(before(2), C1, W, 9, token=X),  # another token
        record(before(181), D1, W, 50),  # older than 180 days
        record(T, D1, W, 50),  # at the cut-off: not before t
        record(before(1), W, D1, 33),
    ]
    tron = FakeTronGrid({W: view}, per_page=3)
    q = quota(tmp_path)
    transfers, status, counts = daily.read_history([W], tron.client, q, T, choices())
    assert status.row(0) == (W, "read")
    assert transfers.height == 3 and transfers["log_index"].n_unique() == 3
    assert sorted(transfers["amount_micro"].to_list()) == [10_000_000, 10_000_000, 33_000_000]
    assert counts["zero_value_records"] == 1
    assert counts["calls"] == tron.requests == q.used() == 2  # 6 records in the window, 3 a page


def test_a_long_history_is_set_aside_and_the_budget_and_quota_hold(tmp_path):
    many = {
        w: [record(before(k + 1), A1, w, 20 + k) for k in range(n)] for w, n in [(W, 9), (X, 12)]
    }
    many[Y] = [record(before(1), A1, Y, 30)]
    tron = FakeTronGrid(many, per_page=3)
    _, status, counts = daily.read_history(
        [W, X, Y], tron.client, quota(tmp_path), T, choices(pages_per_wallet=3)
    )
    assert dict(status.iter_rows()) == {W: "read", X: "history_cut", Y: "read"}
    assert counts["calls"] == 3 + 3 + 1  # W fits its three pages exactly; X stops at three

    tron = FakeTronGrid(many, per_page=3)
    _, status, counts = daily.read_history(
        [W, X, Y], tron.client, quota(tmp_path / "b"), T, choices(calls_per_run=4)
    )
    assert dict(status.iter_rows()) == {W: "read", X: "not_read", Y: "not_read"}
    assert counts["calls"] == 4

    tight = quota(tmp_path / "c", cap=2)
    _, status, _ = daily.read_history([Y, W], FakeTronGrid(many).client, tight, T, choices())
    assert dict(status.iter_rows()) == {Y: "read", W: "not_read"}
    assert tight.used() == tight.cap == 2  # W began, then stopped at the cap; its part is dropped


def test_a_refusal_ends_the_reading_and_keeps_what_was_read(tmp_path, monkeypatch):
    monkeypatch.setattr(TronGrid._request.retry, "sleep", lambda seconds: None)
    many = {
        w: [record(before(k + 1), A1, w, 20 + k) for k in range(n)] for w, n in [(W, 2), (X, 5)]
    }
    many[Y] = [record(before(1), A1, Y, 30)]
    tron = FakeTronGrid(many, per_page=3, refuse_after=2)  # W's page, X's first page, then no
    q = quota(tmp_path)
    transfers, status, counts = daily.read_history([W, X, Y], tron.client, q, T, choices())
    assert dict(status.iter_rows()) == {W: "read", X: "not_read", Y: "not_read"}
    assert transfers.height == 2 and set(transfers["dst"]) == {W}  # X's part is dropped
    assert counts["calls"] == q.used() == 2  # refused calls are not counted as spent
    assert tron.requests == 2 + 7  # the client's seven tries, then the reading ends
    assert counts["stopped"].startswith("TronGrid answered 429: ")
    assert "Exceed the user daily usage (3000000)" in counts["stopped"]
    assert counts["history_not_read"] == 2

    # refused from the first call: nothing is kept, and the step can run again later that day
    tron = FakeTronGrid(many, refuse_after=0)
    with pytest.raises(daily.JobRefused, match="nothing was read, so run the same command later"):
        daily.read_history([W, X], tron.client, quota(tmp_path / "b"), T, choices())


def test_a_live_list_stops_reading_in_time_to_be_sealed_on_its_own_date(tmp_path):
    many = {w: [record(before(1), A1, w, 20 + k)] for k, w in enumerate([W, X, Y])}
    until = datetime(2026, 12, 5, 23, 30, tzinfo=UTC)
    ticks = iter([until - timedelta(minutes=2), until - timedelta(minutes=1), until])
    transfers, status, counts = daily.read_history(
        [W, X, Y],
        FakeTronGrid(many).client,
        quota(tmp_path),
        T,
        choices(),
        until=until,
        clock=lambda: next(ticks),
    )
    assert dict(status.iter_rows()) == {W: "read", X: "read", Y: "not_read"}
    assert counts["stopped"] == "its reading time ended at 23:30 UTC, to seal it on its own date"
    assert counts["history_not_read"] == 1 and set(transfers["dst"]) == {W, X}

    # started after 23:30: nothing is read, and the day stays without a list
    with pytest.raises(daily.JobRefused, match="a missed day stays without a list"):
        daily.read_history(
            [W],
            FakeTronGrid(many).client,
            quota(tmp_path / "b"),
            T,
            choices(),
            until=until,
            clock=lambda: until,
        )
    assert daily.read_until(date(2026, 12, 5), choices(), rehearsal=False) == until
    assert daily.read_until(date(2025, 12, 31), choices(), rehearsal=True) is None  # no end


def test_a_stopped_history_picks_up_where_it_stopped(tmp_path):
    many = {
        w: [record(before(k + 1), A1, w, 20 + k) for k in range(n)]
        for w, n in [(W, 2), (X, 5), (Y, 1)]
    }
    whole, whole_status, whole_counts = daily.read_history(
        [W, X, Y], FakeTronGrid(many).client, quota(tmp_path / "a"), T, choices()
    )
    parts, q = tmp_path / "parts", quota(tmp_path / "b")
    first = FakeTronGrid(many, crash_after=3)  # W's page, X's two pages, then asleep
    with pytest.raises(RuntimeError, match="asleep"):
        daily.read_history([W, X, Y], first.client, q, T, choices(), parts=parts, every=1)
    assert sorted(f.name for f in parts.glob("*.json")) == ["part-0001.json", "part-0002.json"]

    again = FakeTronGrid(many)
    transfers, status, counts = daily.read_history(
        [W, X, Y], again.client, q, T, choices(), parts=parts, every=1
    )
    assert again.requests == 1 and set(again.windows) == {Y}  # only Y is read now
    assert_frame_equal(status, whole_status)
    assert_frame_equal(transfers.sort("tx"), whole.sort("tx"))
    assert counts["calls"] == whole_counts["calls"] == q.used() == 4
    assert counts["resumed_wallets"] == 2


def test_a_refusal_never_prints_an_address_or_the_key(tmp_path):
    url = f"https://api.trongrid.io/v1/accounts/{W}/transactions/trc20"
    request = httpx.Request("GET", url, headers={"TRON-PRO-API-KEY": "made-up-key-123"})
    said = {"Error": f"account {W} is not valid for made-up-key-123"}
    answer = httpx.Response(400, json=said, request=request)
    text = daily.refusal(httpx.HTTPStatusError("400", request=request, response=answer))
    assert W not in text and "(an address)" in text and text.startswith("TronGrid answered 400")
    assert "made-up-key-123" not in text and "(the key)" in text
    gone = daily.refusal(httpx.ConnectError("no route", request=request))
    assert gone == "TronGrid could not be reached (ConnectError)"


def test_a_transfer_between_two_kept_wallets_counts_once(tmp_path):
    tron = FakeTronGrid(views_of(ROWS))
    transfers, _, _ = daily.read_history([W, X], tron.client, quota(tmp_path), T, choices())
    assert transfers.height == len(ROWS)


# --- step 3: the same features as P4 -----------------------------------------------------------


def test_the_job_computes_the_features_p4_computes_for_the_same_wallets_and_cut_off(tmp_path):
    later = [(T + timedelta(days=1), W, A1, 10)]  # after t: in the pull, never read by the job
    pull = transfer_frame(ROWS + later)
    obs = pl.DataFrame(
        {"obs_id": [0, 1], "wallet": [W, X], "t": [T, T]},
        schema={"obs_id": pl.Int64, "wallet": pl.String, "t": daily.TS},
    )
    sd = clean.sides(clean.classify(pull), [W, X])
    p4 = build.compute(obs, sd, facts())["features"]
    p4_status = controls.statuses(
        obs.join(controls.history_at(obs, sd), on="obs_id"),
        p4.filter(pl.col("version") == "clean"),
        pl.DataFrame(schema=daily.GUARD_SCHEMA),
    )

    tron = FakeTronGrid(views_of(ROWS))
    transfers, _, _ = daily.read_history([W, X], tron.client, quota(tmp_path), T, choices())
    job_obs, job = daily.features_at([W, X], transfers, facts(), T)

    assert_frame_equal(job.sort("obs_id", "version"), p4.sort("obs_id", "version"))
    assert_frame_equal(job_obs.sort("obs_id"), p4_status.sort("obs_id"))
    full = job.filter((pl.col("version") == "full") & (pl.col("obs_id") == 0)).row(0, named=True)
    assert full["frozen_cp_share_180d"] > 0 and full["shared_funder_share_180d"] > 0


# --- step 3: the line, the skips and the list ----------------------------------------------------


class FakeModel:
    """Scores by inflows over 180 days; the job must never write these numbers."""

    def score(self, matrix: np.ndarray) -> np.ndarray:
        n_in = matrix[:, data.columns("with_balance").index("n_in_180d")]
        return n_in / (n_in + 4)


def test_the_day_list_skips_voted_and_listed_wallets_and_keeps_those_at_the_line(tmp_path):
    store, public = tmp_path / "store", tmp_path / "trial"
    opened = lock_files(tmp_path, recorded=False)
    lists.seal(
        [(Y, "all")], DAY - timedelta(days=5), rehearsal=True, now=T, public=public, store=store
    )
    registry = tmp_path / "wallets.parquet"
    pl.DataFrame(
        {"wallet": [Z], "first_vote_at": [before(2)], "first_freeze_at": [None]},
        schema={"wallet": pl.String, "first_vote_at": daily.TS, "first_freeze_at": daily.TS},
    ).write_parquet(registry)
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps({"built_utc": "2025-12-10T06:00:00+00:00"}), encoding="utf-8")
    folder = daily.day_store(DAY, rehearsal=True, store=store)
    folder.mkdir(parents=True)
    pl.DataFrame({"wallet": [W, X, Y, Z, S], "value": [5.0, 4.0, 3.0, 2.0, 1.0]}).write_parquet(
        folder / "screen.parquet"
    )
    views = views_of(ROWS + [(before(2), S, A1, 12)])  # S: one payment only, not enough history
    tron = FakeTronGrid(views)
    got = daily.history(
        DAY,
        tron.client,
        quota(tmp_path),
        choices(),
        rehearsal=True,
        registry=registry,
        registry_summary=summary,
        store=store,
        **opened,
    )
    assert got["skipped_voted"] == 1 and got["skipped_listed"] == 1 and got["history_read"] == 3
    assert tron.windows.keys() == {W, X, S}  # no call for Y or Z

    out = daily.score(
        DAY,
        choices(rank_band_edges=(1,)),
        rehearsal=True,
        facts=facts(),
        kept=(FakeModel(), "with_balance", 0.5),
        store=store,
        **opened,
    )
    assert out["status_scored"] == 2 and out["status_not_enough_history"] == 1
    assert out["above_line"] == 1
    entries = lists.read_list_csv(folder / "list.csv")
    assert entries == [(W, "1-1")]
    funnel = (folder / "funnel.json").read_text("utf-8")
    assert not ADDRESS.search(funnel) and "score" not in funnel.replace("status_scored", "")
    statuses = pl.read_parquet(folder / "statuses.parquet")
    assert statuses.columns == ["wallet", "status"]  # each wallet's status, never its score
    assert dict(statuses.iter_rows()) == {
        W: "listed",
        X: "below_line",
        S: "not_enough_history",
        Y: "skipped_listed",
        Z: "skipped_voted",
    }

    sealed = lists.seal(entries, DAY, rehearsal=True, now=T, public=public, store=store)
    assert sealed["size"] == 1 and sealed["kind"] == "rehearsal"


def test_a_stale_registry_stops_the_history_step(tmp_path):
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps({"built_utc": "2025-12-09T23:00:00+00:00"}), encoding="utf-8")
    with pytest.raises(daily.JobRefused, match="refresh it"):
        daily.check_registry(T, summary)


def test_rank_bands_fit_the_sealing_rule():
    assert daily.rank_band(7, ()) == "all"
    got = [daily.rank_band(r, (10, 25)) for r in (1, 10, 11, 25, 26, 400)]
    assert got == ["1-10", "1-10", "11-25", "11-25", "26-plus", "26-plus"]
    assert all(lists.BAND.match(b) for b in got)


def test_the_job_seals_the_locked_bands_unless_told_otherwise():
    """Kartik, 3 December 2026 (lock draft, section 11): 1-10, 11-25 and 26-plus."""
    edges = daily.Choices().rank_band_edges
    assert [daily.rank_band(r, edges) for r in (1, 11, 26)] == ["1-10", "11-25", "26-plus"]


def test_the_kept_model_is_checked_against_its_fingerprint(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    joblib.dump({"made": "up"}, models / "lightgbm-with_balance.joblib")
    digest = hashlib.sha256((models / "lightgbm-with_balance.joblib").read_bytes()).hexdigest()
    report = tmp_path / "p5_tune.json"
    kept = {"name": "lightgbm", "feature_set": "with_balance", "line": 0.9, "file_sha256": digest}
    report.write_text(json.dumps({"kept_model": kept}), encoding="utf-8")
    model, feature_set, line = daily.load_kept(report, models)
    assert model == {"made": "up"} and feature_set == "with_balance" and line == 0.9
    report.write_text(json.dumps({"kept_model": {**kept, "file_sha256": "0" * 64}}), "utf-8")
    with pytest.raises(daily.JobRefused, match="SHA-256"):
        daily.load_kept(report, models)


# --- the whole day, one command ------------------------------------------------------------------


class Calendar:
    """A calendar that answers at once with a pending attestation, and with a Bitcoin block when
    asked again."""

    def __init__(self, url: str):
        self.url = url

    def submit(self, digest, timeout=None):
        t = Timestamp(digest)
        t.attestations.add(PendingAttestation("https://alice.btc.calendar.opentimestamps.org"))
        return t

    def get_timestamp(self, commitment, timeout=None):
        t = Timestamp(commitment)
        t.attestations.add(BitcoinBlockHeaderAttestation(926_100))
        return t


class FakeGit:
    """Answers the git commands the run uses, from the files themselves; it can fail one command."""

    def __init__(self, repo, fail: str | None = None):
        self.repo, self.fail = repo, fail
        self.calls: list[list[str]] = []
        self.committed: dict[str, bytes] = {}
        self.unpushed = 0

    def __call__(self, args: list[str]) -> tuple[int, str]:
        self.calls.append(args)
        if args[0] == self.fail:
            return 1, f"fatal: could not {args[0]}"
        paths = args[args.index("--") + 1 :] if "--" in args else []
        if args[0] == "status":
            new = [p for p in paths if self.committed.get(p) != (self.repo / p).read_bytes()]
            return 0, "\n".join(f"?? {p}" for p in new)
        if args[0] == "commit":
            self.committed.update({p: (self.repo / p).read_bytes() for p in paths})
            self.unpushed += 1
        if args[0] == "log":
            return 0, "abc1234 a list\n" * self.unpushed
        if args[0] == "push":
            self.unpushed = 0
        return 0, ""

    def commits(self) -> list[list[str]]:
        return [c[c.index("--") + 1 :] for c in self.calls if c[0] == "commit"]


def write_seal(day, *, rehearsal, public):
    pub, _ = lists.day_dirs(day, rehearsal=rehearsal, public=public)
    (pub / "seal.json").write_text(json.dumps({"bitcoin_height": 926_100}), encoding="utf-8")
    return {}


def day_world(tmp_path, built="2025-12-10T06:00:00+00:00"):
    """A rehearsal day on made-up data: the registry (Z voted), the screen's answer, the
    histories, and stand-ins for BigQuery, TronGrid, the calendars and git."""
    registry = tmp_path / "wallets.parquet"
    pl.DataFrame(
        {"wallet": [Z], "first_vote_at": [before(2)], "first_freeze_at": [None]},
        schema={"wallet": pl.String, "first_vote_at": daily.TS, "first_freeze_at": daily.TS},
    ).write_parquet(registry)
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps({"built_utc": built}), encoding="utf-8")
    rows = [
        SimpleNamespace(wallet=w, value=v, active=4_000_000)
        for w, v in [(W, 9e6), (X, 5e6), (Z, 4e6), (S, 1e6)]
    ]
    world = SimpleNamespace(
        bigquery=FakeBigQuery(3_800_000_000, rows),
        tron=FakeTronGrid(views_of(ROWS + [(before(2), S, A1, 12)])),
        git=FakeGit(tmp_path),
        refreshed=[],
    )

    def refresh(tron, q):
        world.refreshed.append(tron)
        summary.write_text(json.dumps({"built_utc": "2025-12-10T06:00:00+00:00"}), "utf-8")
        return {"registry_calls": 3, "events_added": 0}

    world.outside = daily.Outside(
        bigquery=lambda: GuardedClient(
            world.bigquery, max_bytes=25 * 10**9, log_path=tmp_path / "q.jsonl"
        ),
        tron=lambda: world.tron.client,
        quota=quota(tmp_path),
        refresh=refresh,
        stamp_file=lambda f: stamp.stamp_file(f, calendar=Calendar),
        upgrade_file=lambda f: stamp.upgrade_file(f, calendar=Calendar),
        write_seal=write_seal,
        git=world.git,
    )
    world.paths = {
        "registry": registry,
        "registry_summary": summary,
        "store": tmp_path / "trial_store",
        "public": tmp_path / "trial",
        "repo": tmp_path,
        "query_log": tmp_path / "q.jsonl",
        **lock_files(tmp_path, recorded=False),
    }
    world.inputs = {
        "choices": choices(rank_band_edges=(1,)),
        "kept": (FakeModel(), "with_balance", 0.5),
        "facts": facts(),
        "clock": lambda: T + timedelta(hours=3),
    }
    return world


def run(world, **kw):
    return daily.run_day(
        DAY, world.outside, **{"rehearsal": True, **world.inputs, **world.paths, **kw}
    )


def test_one_command_runs_the_whole_day_once(tmp_path):
    world = day_world(tmp_path, built="2025-12-09T23:00:00+00:00")  # older than the cut-off
    got = run(world)
    assert got["problems"] == [] and got["seal"] == "sealed" and got["size"] == 1
    assert got["stamp"] == "sent to the calendars" and got["publish"] == "published"
    assert got["registry"] == {"registry_calls": 3, "events_added": 0}  # refreshed first
    assert got["history"]["skipped_voted"] == 1 and Z not in world.tron.windows
    assert sum(not c.dry_run for c in world.bigquery.configs) == 1  # one screen run, capped
    assert world.bigquery.configs[-1].maximum_bytes_billed >= 3_800_000_000
    assert not ADDRESS.search(json.dumps(got))  # counts, sizes and the root only
    day = "trial/rehearsals/2025-12-10"
    assert world.git.commits() == [[f"{day}/root.json", f"{day}/root.json.ots"]]
    assert world.git.calls[-2:] == [["pull", "--no-rebase", "--no-edit"], ["push"]]

    queries, requests, calls = len(world.bigquery.sql), world.tron.requests, len(world.git.calls)
    again = run(world)
    assert [again[k] for k in ("screen", "history", "score", "seal", "stamp")] == [
        "done before"
    ] * 5
    assert again["publish"] == "published before" and again["root"] == got["root"]
    assert len(world.bigquery.sql) == queries and world.tron.requests == requests
    assert len(world.refreshed) == 1 and len(world.git.calls) == calls + 2  # status and log


def test_a_day_that_trongrid_cuts_short_is_still_sealed_with_what_was_read(tmp_path, monkeypatch):
    monkeypatch.setattr(TronGrid._request.retry, "sleep", lambda seconds: None)
    world = day_world(tmp_path)
    world.tron.refuse_after = 4  # W's three pages, X's first page, then TronGrid says no
    got = run(world)
    h = got["history"]
    assert (h["calls"], h["history_read"], h["history_not_read"]) == (4, 1, 2)
    assert got["seal"] == "sealed" and got["publish"] == "published"
    assert got["problems"] == [
        f"history: stopped early, {h['stopped']}; 2 wallets not read, counted as set aside"
    ]
    assert "Exceed the user daily usage" in h["stopped"] and not ADDRESS.search(json.dumps(got))


def test_a_day_stopped_halfway_is_finished_by_the_same_command(tmp_path, monkeypatch):
    monkeypatch.setattr(daily, "CHECKPOINT_WALLETS", 1)
    world = day_world(tmp_path)
    world.tron.crash_after = 4  # W's three pages, X's first page, then the laptop falls asleep
    with pytest.raises(RuntimeError, match="asleep"):
        run(world)
    parts = daily.day_store(DAY, rehearsal=True, store=world.paths["store"]) / daily.PARTS
    assert [f.name for f in parts.glob("*.json")] == ["part-0001.json"]  # W's history

    world.tron.crash_after = None
    got = run(world)
    assert got["problems"] == [] and got["seal"] == "sealed" and got["size"] == 1
    h = got["history"]
    assert (h["history_read"], h["resumed_wallets"], h["calls"]) == (3, 1, 6)
    assert not parts.exists()  # its content is in history.parquet now


def test_the_screen_never_passes_the_free_tier(tmp_path):
    world = day_world(tmp_path)
    used = {"utc": "2025-12-01T10:00:00+00:00", "kind": "run", "bytes_billed": FREE_TIER_BYTES}
    other = {"utc": "2025-11-30T10:00:00+00:00", "kind": "run", "bytes_billed": FREE_TIER_BYTES}
    with world.paths["query_log"].open("w", encoding="utf-8") as f:
        f.write(json.dumps(other) + "\n")
        f.write(json.dumps({**used, "bytes_billed": FREE_TIER_BYTES - 3 * 10**9}) + "\n")
    with pytest.raises(daily.JobRefused, match="free"):
        run(world)
    assert all(c.dry_run for c in world.bigquery.configs)  # dry runs only, not charged
    assert not (world.paths["store"] / "rehearsals").exists()
    assert daily.check_free_tier(10**9, T, query_log=tmp_path / "none.jsonl") == 0


def test_a_live_list_needs_the_lock_and_its_own_date(tmp_path):
    world = day_world(tmp_path)
    with pytest.raises(daily.JobRefused, match="needs the analysis lock"):
        run(world, rehearsal=False)
    opened = lock_files(tmp_path, recorded=True)
    late = {**opened, "clock": lambda: T + timedelta(days=1, hours=3)}
    with pytest.raises(daily.JobRefused, match="its own date"):
        run(world, rehearsal=False, **late)
    assert world.bigquery.sql == [] and world.tron.requests == 0


def test_a_stamp_or_a_push_that_fails_is_finished_by_the_next_run(tmp_path):
    world = day_world(tmp_path)

    def calendars_down(f):
        raise stamp.StampError("only 0 of 4 calendars answered, 2 are needed")

    world.outside.stamp_file, world.git.fail = calendars_down, "push"
    got = run(world)
    assert got["stamp"] == "failed" and got["publish"].startswith("committed, not pushed")
    assert [p.split(":")[0] for p in got["problems"]] == ["stamp", "publish"]
    day = "trial/rehearsals/2025-12-10"
    assert world.git.commits() == [[f"{day}/root.json"]]  # the root goes out first

    world.outside.stamp_file = lambda f: stamp.stamp_file(f, calendar=Calendar)
    world.git.fail = None
    again = run(world)
    assert again["problems"] == [] and again["stamp"] == "sent to the calendars"
    assert world.git.commits()[-1] == [f"{day}/root.json", f"{day}/root.json.ots"]
    assert world.git.unpushed == 0


def test_a_failed_pull_is_undone(tmp_path):
    world = day_world(tmp_path)
    world.git.fail = "pull"
    got = run(world)
    assert "git pull failed: fatal: could not pull" in got["publish"]
    assert ["merge", "--abort"] in world.git.calls
    refused = "error: Your local changes to progress.md would be overwritten by merge:\nAborting"
    assert daily._last(refused).startswith("error: Your local changes")


def test_earlier_days_get_their_bitcoin_block_and_seal_time(tmp_path):
    world = day_world(tmp_path)
    public, store = world.paths["public"], world.paths["store"]
    earlier = DAY - timedelta(days=1)
    lists.seal([(Y, "all")], earlier, rehearsal=True, now=T, public=public, store=store)
    pub, _ = lists.day_dirs(earlier, rehearsal=True, public=public)
    stamp.stamp_file(pub / "root.json", calendar=Calendar)
    got = run(world)
    assert got["earlier_proofs"] == {"2025-12-09": "seal time written"}
    assert got["history"]["skipped_listed"] == 0  # Y was never screened on this day
    files = world.git.commits()[0]
    assert "trial/rehearsals/2025-12-09/root.json.ots" in files
    assert "trial/rehearsals/2025-12-09/seal.json" in files
    assert "2025-12-09" in world.git.calls[[c[0] for c in world.git.calls].index("commit")][2]


def test_the_run_ends_with_the_encrypted_backup_when_asked(tmp_path):
    from frostline.trial import backup

    world = day_world(tmp_path)
    store = world.paths["store"]
    world.outside.backup = lambda: backup.make(
        tmp_path / "kept", b"a long test password", store=store
    )
    got = run(world)
    assert got["problems"] == [] and got["backup"]["files_inside"] >= 5  # list.json among them
    assert not ADDRESS.search(json.dumps(got))

    def folder_gone():
        raise OSError("the backup folder is not there")

    world.outside.backup = folder_gone
    again = run(world)
    assert again["backup"] == "failed"
    assert again["problems"] == ["backup: the backup folder is not there"]  # the list stands
