"""P3 quality checks (plan 2.8) on made-up month files. No network: TronGrid is faked."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime

import httpx
import polars as pl
import pytest

from frostline.config import settings
from frostline.jsonl import append_jsonl
from frostline.pull import quality as q
from frostline.pull.transfers import COLUMNS
from frostline.tron import hex_to_base58

SCHEMA = {name: q.DTYPES[kind] for name, kind in COLUMNS}
USDT = settings()["contracts"]["usdt"]
START = datetime(2024, 1, 1, tzinfo=UTC)
HELD_OUT = datetime(2026, 11, 1, tzinfo=UTC)
GUARD = 5000


def h(i: int) -> str:
    return f"{i * 7919 + 12345:040x}"


def bq(i: int) -> str:
    """A made-up address in BigQuery's form."""
    return "0x" + h(i)


def t_form(i: int) -> str:
    """The same made-up address as 'T...' text."""
    return hex_to_base58(h(i))


def tx(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def at(month: str, day: int = 2, hour: int = 0) -> datetime:
    year, mon = (int(x) for x in month.split("-"))
    return datetime(year, mon, day, hour, tzinfo=UTC)


def month_frame(month, transfers=(), guard=(), recipients=(), totals=None, extra=()):
    """transfers: (ts, src, dst, amount); guard: (wallet, n_in, n_out, in, out)."""
    start = date(*(int(x) for x in month.split("-")), 1)
    rows = [
        {
            "part": "transfer",
            "month": start,
            "ts": ts,
            "tx": tx(f"{month}/{k}"),
            "log_index": k % 3,
            "src": src,
            "dst": dst,
            "amount_micro": amount,
        }
        for k, (ts, src, dst, amount) in enumerate(transfers)
    ]
    rows += [
        {
            "part": "guard_summary",
            "month": start,
            "wallet": w,
            "n_in": n_in,
            "n_out": n_out,
            "in_micro": i,
            "out_micro": o,
        }
        for w, n_in, n_out, i, o in guard
    ]
    rows += [{"part": "recipient_summary", "month": start, **r} for r in recipients]
    total = {
        "transfers": len(transfers) + 100,
        "zero_value": sum(1 for *_, a in transfers if a == 0),
        "unreadable_amount": 0,
        "active_wallets": 2000,
        "sampled_wallets": 10,
        "seed_wallets": 5,
        "guarded_wallets": len(guard),
        "kept_transfers": len(transfers),
    } | (totals or {})
    rows.append({"part": "month_total", "month": start, **total})
    rows += list(extra)
    return pl.DataFrame([{n: r.get(n) for n in q.NAMES} for r in rows], schema=SCHEMA)


RECIPIENT = {
    "wallet": bq(4),
    "n_in": 2,
    "n_out": 1,
    "in_micro": 10,
    "out_micro": 4,
    "from_frozen_micro": 6,
    "top_recipient": bq(5),
    "top_recipient_micro": 4,
}


def good_month(month="2025-10"):
    return month_frame(
        month,
        transfers=[(at(month), bq(1), bq(2), 5_000_000), (at(month, 3), bq(2), bq(6), 0)],
        guard=[(bq(3), 3000, 2500, 10, 20)],
        recipients=[RECIPIENT],
    )


ADDRESS_LIKE = re.compile(r"0x[0-9a-fA-F]{40}|T[1-9A-HJ-NP-Za-km-z]{33}")


# --- Each month file ---------------------------------------------------------------------------


def test_a_good_month_passes_every_month_check():
    f = good_month()
    assert q.check_schema(f, GUARD) == []
    assert set(q.window_counts(f, "2025-10", HELD_OUT).values()) == {0}
    assert set(q.duplicate_counts(f).values()) == {0}
    rows = q.row_counts(f, "2025-10", 0.005)
    assert rows["passed"] and rows["sample_z"] == 0.0 and not rows["compared_with_sizing"]


def test_schema_failures_are_counted_without_the_failing_values():
    month = "2025-10"
    f = month_frame(
        month,
        transfers=[(at(month), "0xABC", bq(2), -5)],
        guard=[(bq(3), 3, 2, 10, 20)],
        recipients=[RECIPIENT | {"from_frozen_micro": 11}],
        extra=[
            {
                "part": "transfer",
                "month": date(2025, 10, 1),
                "ts": at(month),
                "tx": "zz",
                "log_index": 0,
                "src": bq(7),
                "dst": bq(8),
                "amount_micro": 1,
                "wallet": bq(9),
            }
        ],
    )
    failures = q.check_schema(f, GUARD)
    seen = {(x["part"], x["column"], x["check"].split("(")[0]) for x in failures}
    assert ("transfer", "src", "str_matches") in seen
    assert ("transfer", "amount_micro", "greater_than_or_equal_to") in seen
    assert ("transfer", "tx", "str_matches") in seen
    assert ("transfer", "wallet", "empty_in_this_part") in seen
    assert ("guard_summary", "guard_summary", "over_the_guard") in seen
    assert ("recipient_summary", "recipient_summary", "from_frozen_within_inflow") in seen
    text = json.dumps(failures)
    assert "0xABC" not in text and not ADDRESS_LIKE.search(text)


def test_a_file_with_other_columns_fails_at_once():
    failures = q.check_schema(good_month().drop("kept_transfers"), GUARD)
    assert [x["check"] for x in failures] == ["pull_columns"]


def test_an_unknown_part_is_counted():
    f = good_month()
    f = pl.concat([f, f.filter(pl.col("part") == "month_total").with_columns(part=pl.lit("x"))])
    assert {
        "part": None,
        "context": "file",
        "column": "part",
        "check": "known_part",
        "rows": 1,
    } in q.check_schema(f, GUARD)


def test_the_window_finds_transfers_outside_their_month_and_in_the_held_out_period():
    month = "2026-10"
    f = month_frame(
        month,
        transfers=[
            (datetime(2026, 11, 1, tzinfo=UTC), bq(1), bq(2), 1),
            (datetime(2026, 9, 30, 23, tzinfo=UTC), bq(1), bq(2), 1),
            (at(month), bq(1), bq(2), 1),
        ],
    )
    f = f.with_columns(
        month=pl.when(pl.col("part") == "month_total")
        .then(pl.lit(date(2026, 9, 1)))
        .otherwise(pl.col("month"))
    )
    assert q.window_counts(f, month, HELD_OUT) == {
        "outside_the_month": 2,
        "in_the_held_out_period": 1,
        "labelled_another_month": 1,
    }


def test_duplicates_are_counted_per_transfer_and_per_summary_wallet():
    f = good_month()
    twice = pl.concat(
        [f.filter(pl.col("part") == p).head(1) for p in ("transfer", "guard_summary")]
    )
    assert q.duplicate_counts(pl.concat([f, twice])) == {
        "transfer": 1,
        "guard_summary": 1,
        "recipient_summary": 0,
    }


def test_row_counts_need_the_months_own_totals():
    assert not q.row_counts(good_month().filter(pl.col("part") != "month_total"), "2025-10", 0.005)[
        "passed"
    ]
    f = good_month()
    assert not q.row_counts(pl.concat([f, f.tail(1)]), "2025-10", 0.005)["passed"]
    month = "2025-10"
    kept = month_frame(
        month, transfers=[(at(month), bq(1), bq(2), 1)], totals={"kept_transfers": 5}
    )
    assert not q.row_counts(kept, month, 0.005)["passed"]
    guards = month_frame(month, totals={"guarded_wallets": 1})
    assert not q.row_counts(guards, month, 0.005)["passed"]


def test_the_hash_sample_must_be_near_1_in_200():
    month = "2025-10"
    assert q.row_counts(month_frame(month, totals={"sampled_wallets": 13}), month, 0.005)["passed"]
    far = q.row_counts(month_frame(month, totals={"sampled_wallets": 100}), month, 0.005)
    assert not far["passed"] and far["sample_z"] > 5


def test_september_2025_is_compared_with_the_sizing_query():
    month = "2025-09"
    sizing = q.SIZING[month]
    same = {**sizing, "sampled_wallets": round(sizing["active_wallets"] * 0.005)}
    assert q.row_counts(month_frame(month, totals=same), month, 0.005)["passed"]
    other = q.row_counts(month_frame(month, totals=same | {"transfers": 1_000}), month, 0.005)
    assert not other["passed"] and other["differs_from_sizing"] == ["transfers"]


def test_the_months_check_wants_all_34_logged_with_the_fixed_seed_list():
    sha = "a" * 64
    months = [f"{a:%Y-%m}" for a, _ in q.months()]
    parts = {m: {"transfer": 1, "month_total": 1} for m in months}
    log = [{"month": m, "seed_sha256": sha, "rows_by_part": parts[m]} for m in months]
    assert q.check_months(months, log, parts, sha)["passed"]
    few = q.check_months(months[:2], log, parts, sha)
    assert not few["passed"] and len(few["missing"]) == 32
    other = q.check_months(months, log[:-1] + [log[-1] | {"seed_sha256": "b" * 64}], parts, sha)
    assert other["other_seed_list"] == [months[-1]]
    changed = q.check_months(months, log, parts | {months[0]: {"transfer": 2}}, sha)
    assert changed["rows_differ_from_the_run_log"] == [months[0]]
    unlogged = q.check_months(months, log[1:], parts, sha)
    assert unlogged["not_in_the_run_log"] == [months[0]]


# --- Balances against destroyed amounts --------------------------------------------------------

W = bq(1)


def flows_of(*rows):
    """rows: (ts, signed amount); the month comes from the timestamp."""
    return {W: [(ts, d, date(ts.year, ts.month, 1)) for ts, d in rows]}


def judge(amount, flows, at_=datetime(2025, 6, 1, tzinfo=UTC), prev=None, summaries=None):
    return q.judge_destroy(W, at_, prev, amount, flows, summaries or {}, {W}, START)


def test_a_destroy_matches_the_balance_rebuilt_from_the_pull():
    f = flows_of((at("2024-03"), 10), (at("2024-04"), 5), (at("2024-05"), -3))
    assert judge(12, f) == "match"
    assert judge(20, f) == "below"  # a balance held before 1 January 2024
    assert judge(5, f) == "above"  # impossible with complete data
    assert judge(7, {}) == "below_no_rows"
    late = flows_of((datetime(2025, 7, 1, tzinfo=UTC), 99))  # after the destroy: not counted
    assert judge(0, late) == "match"
    assert judge(3, late) == "below_no_rows"


def test_after_a_destroy_inside_the_pull_the_next_must_match_exactly():
    prev = datetime(2025, 1, 1, tzinfo=UTC)
    f = flows_of((at("2024-06"), 50), (at("2025-02"), 4))
    assert judge(4, f, prev=prev) == "reset_match"
    assert judge(5, f, prev=prev) == "reset_mismatch"
    old = datetime(2023, 6, 1, tzinfo=UTC)  # a destroy before the pull is not a restart
    assert judge(54, f, prev=old) == "match"


def test_unjudged_destroys_same_second_guarded_and_not_pulled():
    at_ = datetime(2025, 6, 10, tzinfo=UTC)
    assert judge(1, flows_of((at_, 1)), at_=at_) == "same_second"
    partial = {W: {date(2025, 6, 1): 5}}
    assert judge(5, {}, at_=at_, summaries=partial) == "guarded"
    assert q.judge_destroy(W, at_, None, 1, {}, {}, set(), START) == "not_pulled"


def test_a_guarded_month_wholly_inside_counts_by_its_totals_and_not_its_rows():
    at_ = datetime(2025, 6, 10, tzinfo=UTC)
    inside = {W: {date(2025, 3, 1): 30}}
    f = flows_of((datetime(2025, 3, 5, tzinfo=UTC), 7), (datetime(2025, 4, 5, tzinfo=UTC), 2))
    assert judge(32, f, at_=at_, summaries=inside) == "match"


def test_rebuild_balances_fails_on_a_balance_above_the_destroyed_amount():
    destroys = pl.DataFrame(
        {
            "wallet": [W, W, bq(2)],
            "ts": [
                datetime(2025, 6, 1, tzinfo=UTC),
                datetime(2025, 8, 1, tzinfo=UTC),
                datetime(2025, 6, 1, tzinfo=UTC),
            ],
            "prev_ts": [None, datetime(2025, 6, 1, tzinfo=UTC), None],
            "amount_micro": [10, 3, 4],
        },
        schema={
            "wallet": pl.String,
            "ts": q.DTYPES["TIMESTAMP"],
            "prev_ts": q.DTYPES["TIMESTAMP"],
            "amount_micro": pl.Int64,
        },
    )
    transfers = pl.DataFrame(
        {
            "ts": [at("2025-02"), at("2025-07"), at("2025-03")],
            "src": [bq(9), bq(9), bq(9)],
            "dst": [W, W, bq(2)],
            "amount_micro": [10, 3, 6],
            "month": [date(2025, 2, 1), date(2025, 7, 1), date(2025, 3, 1)],
        },
        schema={
            "ts": q.DTYPES["TIMESTAMP"],
            "src": pl.String,
            "dst": pl.String,
            "amount_micro": pl.Int64,
            "month": pl.Date,
        },
    )
    guarded = pl.DataFrame(
        schema={"wallet": pl.String, "month": pl.Date, "in_micro": pl.Int64, "out_micro": pl.Int64}
    )
    r = q.rebuild_balances(destroys, transfers, guarded, {W, bq(2)}, START)
    assert (r["match"], r["reset_match"], r["above"]) == (1, 1, 1)
    assert not r["passed"]
    r = q.rebuild_balances(destroys.head(2), transfers, guarded, {W, bq(2)}, START)
    assert r["passed"] and r["match_share_of_first_destroys"] == 1.0


def test_destroy_events_inside_the_pull_carry_the_previous_destroy(tmp_path):
    path = tmp_path / "events.parquet"
    pl.DataFrame(
        {
            "kind": ["destroy", "destroy", "destroy", "freeze"],
            "wallet": [t_form(1), t_form(1), t_form(1), t_form(2)],
            "ts": [
                datetime(2023, 5, 1, tzinfo=UTC),
                datetime(2024, 5, 1, tzinfo=UTC),
                datetime(2026, 11, 5, tzinfo=UTC),
                datetime(2024, 5, 1, tzinfo=UTC),
            ],
            "amount_micro": [1, 2, 3, None],
        },
        schema={
            "kind": pl.String,
            "wallet": pl.String,
            "ts": q.DTYPES["TIMESTAMP"],
            "amount_micro": pl.Int64,
        },
    ).write_parquet(path)
    d = q.destroy_events(path, START, HELD_OUT)
    assert d.to_dicts() == [
        {
            "wallet": bq(1),
            "ts": datetime(2024, 5, 1, tzinfo=UTC),
            "prev_ts": datetime(2023, 5, 1, tzinfo=UTC),
            "amount_micro": 2,
        }
    ]


# --- The Zenodo gap ----------------------------------------------------------------------------


def registry_files(tmp_path, freezes, batch_sizes, zenodo_frozen):
    wallets = tmp_path / "wallets.parquet"
    pl.DataFrame(
        {
            "wallet": [t_form(i) for i in freezes],
            "first_freeze_at": list(freezes.values()),
            "batch_size": [batch_sizes.get(i) for i in freezes],
        },
        schema={
            "wallet": pl.String,
            "first_freeze_at": q.DTYPES["TIMESTAMP"],
            "batch_size": pl.Int64,
        },
    ).write_parquet(wallets)
    zenodo = tmp_path / "zenodo.parquet"
    pl.DataFrame(
        {
            "address": [t_form(i) for i in zenodo_frozen] + [bq(99)],
            "label": [1] * len(zenodo_frozen) + [0],
        }
    ).write_parquet(zenodo)
    return wallets, zenodo


def test_the_zenodo_gap_is_found_and_each_wallet_classed(tmp_path, monkeypatch):
    freeze = datetime(2025, 8, 1, tzinfo=UTC)
    freezes = {i: freeze for i in range(10, 17)} | {
        17: datetime(2023, 5, 1, tzinfo=UTC),  # before the pull: not in the gap
        18: datetime(2026, 10, 20, tzinfo=UTC),  # after the Zenodo table ends
        19: freeze,  # in the Zenodo table
    }
    wallets, zenodo = registry_files(tmp_path, freezes, {15: 779, 16: 779, 10: 3}, [19])
    gap = q.zenodo_gap(wallets, zenodo, START)
    assert sorted(gap["wallet"]) == sorted(bq(i) for i in range(10, 17))
    transfers = pl.DataFrame(
        {
            "ts": [at("2025-03"), at("2025-03"), at("2025-09")],
            "src": [bq(10), bq(50), bq(12)],
            "dst": [bq(50), bq(11), bq(50)],
            "amount_micro": [5, 0, 9],  # 12 moves only after its freeze
            "month": [date(2025, 3, 1), date(2025, 3, 1), date(2025, 9, 1)],
        },
        schema={
            "ts": q.DTYPES["TIMESTAMP"],
            "src": pl.String,
            "dst": pl.String,
            "amount_micro": pl.Int64,
            "month": pl.Date,
        },
    )
    guarded = pl.DataFrame(
        {"wallet": [bq(13)], "month": [date(2025, 2, 1)], "in_micro": [1], "out_micro": [1]},
        schema={"wallet": pl.String, "month": pl.Date, "in_micro": pl.Int64, "out_micro": pl.Int64},
    )
    seeds = {bq(i) for i in range(10, 16)}  # 16 is missing from the seed list
    r = q.classify_gap(gap, transfers, guarded, seeds)
    assert r["others"] == {
        "no_transfer": 2,
        "zero_value_only": 1,
        "real_transfers": 1,
        "over_the_guard": 1,
        "not_pulled": 0,
    }
    assert r["largest_batch"] == {
        "no_transfer": 1,
        "zero_value_only": 0,
        "real_transfers": 0,
        "over_the_guard": 0,
        "not_pulled": 1,
    }
    assert r["unexplained"] == 2 and not r["explained_passed"]
    assert not r["passed"]  # 7 wallets, not 1,061, and one not pulled
    monkeypatch.setattr(q, "ZENODO_GAP", 7)
    assert not q.classify_gap(gap, transfers, guarded, seeds)["passed"]
    assert q.classify_gap(gap, transfers, guarded, seeds | {bq(16)})["passed"]


# --- The TronGrid spot check -------------------------------------------------------------------


def test_the_spot_check_spreads_200_transfers_over_the_months():
    shares = q.spot_allocation(34)
    assert sum(shares) == 200 and set(shares) == {5, 6}
    assert q.spot_allocation(0) == []


def test_the_spot_sample_takes_the_smallest_transaction_hashes():
    f = good_month()
    sample = q.spot_sample(f, 1)
    first = min(f.filter(pl.col("part") == "transfer")["tx"])
    assert sample["tx"].to_list() == [first]
    assert sample["ts_ms"].dtype == pl.Int64


class FakeTron:
    """TronGrid's events for made-up transactions, as the real endpoint shapes them."""

    def __init__(self, rows, wrong=(), broken=()):
        self.events, self.broken, self.calls = {}, set(broken), 0
        for k, r in enumerate(rows.iter_rows(named=True)):
            value = r["amount_micro"] + (1 if k in wrong else 0)
            self.events.setdefault(r["tx"], []).append(
                {
                    "contract_address": USDT,
                    "event_name": "Transfer",
                    "event_index": r["log_index"] if k % 2 == 0 else 99,
                    "block_timestamp": r["ts_ms"],
                    "result": {
                        "0": r["src"],
                        "1": r["dst"],
                        "2": str(value),
                        "from": r["src"],
                        "to": r["dst"],
                        "value": str(value),
                    },
                }
            )
        self.order = list(self.events)

    def transaction_events(self, txid):
        self.calls += 1
        if self.order.index(txid) in self.broken:
            raise httpx.ConnectError("no network")
        return [{"contract_address": "Tother", "event_name": "Transfer", "result": {}}] + list(
            self.events[txid]
        )


def spot_rows(n=4):
    month = "2025-10"
    f = month_frame(
        month, transfers=[(at(month, d), bq(d), bq(d + 1), d * 10) for d in range(1, 9)]
    )
    return q.spot_sample(f, n)


def test_the_spot_check_passes_when_trongrid_agrees_on_every_transfer():
    rows = spot_rows()
    r = q.spot_check(rows, FakeTron(rows), USDT, wanted=4)
    assert r == {
        "passed": True,
        "wanted": 4,
        "checked": 4,
        "matched": 4,
        "trongrid_errors": 0,
        "same_log_index": 2,
    }


def test_the_spot_check_fails_on_a_different_value_or_an_unreadable_transfer():
    rows = spot_rows()
    assert q.spot_check(rows, FakeTron(rows, wrong={1}), USDT, wanted=4)["matched"] == 3
    r = q.spot_check(rows, FakeTron(rows, broken={2}), USDT, wanted=4)
    assert not r["passed"] and r["trongrid_errors"] == 1
    assert not q.spot_check(rows.head(3), FakeTron(rows), USDT, wanted=4)["passed"]


def test_trongrid_reads_every_page_of_a_transactions_events():
    from frostline.trongrid import BASE_URL, TronGrid

    def handler(request: httpx.Request) -> httpx.Response:
        if "fingerprint" in str(request.url):
            return httpx.Response(200, json={"data": [{"event_index": 1}], "meta": {}})
        assert request.url.path == "/v1/transactions/abc/events"
        assert request.url.params["limit"] == "200"
        nxt = f"{BASE_URL}/v1/transactions/abc/events?fingerprint=x"
        return httpx.Response(
            200, json={"data": [{"event_index": 0}], "meta": {"links": {"next": nxt}}}
        )

    tg = TronGrid(api_key="", min_interval=0)
    tg._http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    assert [e["event_index"] for e in tg.transaction_events("abc")] == [0, 1]
    assert tg.calls == 2


# --- All checks together -----------------------------------------------------------------------


def write_pull(tmp_path, frames, sha):
    pull = tmp_path / "pull"
    pull.mkdir()
    for month, f in frames.items():
        f.write_parquet(pull / f"{month}.parquet")
        append_jsonl(
            pull / "pulls.jsonl",
            [{"month": month, "seed_sha256": sha, "rows_by_part": q.part_counts(f)}],
        )
    return pull


def test_all_checks_together_on_two_months_hold_counts_only(tmp_path, monkeypatch):
    seeds = tmp_path / "seed_wallets.csv"
    seeds.write_text(
        "wallet\n" + "\n".join(t_form(i) for i in (1, 2, 10, 11)) + "\n", encoding="ascii"
    )
    sha = hashlib.sha256(seeds.read_bytes()).hexdigest()
    frames = {
        "2024-01": month_frame(
            "2024-01",
            transfers=[(at("2024-01"), bq(20), bq(1), 7), (at("2024-01", 5), bq(10), bq(21), 3)],
        ),
        "2024-02": month_frame(
            "2024-02",
            transfers=[(at("2024-02"), bq(1), bq(22), 2), (at("2024-02", 6), bq(23), bq(2), 9)],
        ),
    }
    pull = write_pull(tmp_path, frames, sha)
    events = tmp_path / "events.parquet"
    pl.DataFrame(
        {
            "kind": ["destroy", "destroy"],
            "wallet": [t_form(1), t_form(2)],
            "ts": [datetime(2024, 3, 1, tzinfo=UTC), datetime(2024, 3, 1, tzinfo=UTC)],
            "amount_micro": [5, 12],
        },
        schema={
            "kind": pl.String,
            "wallet": pl.String,
            "ts": q.DTYPES["TIMESTAMP"],
            "amount_micro": pl.Int64,
        },
    ).write_parquet(events)
    wallets, zenodo = registry_files(
        tmp_path,
        {10: datetime(2024, 6, 1, tzinfo=UTC), 11: datetime(2024, 6, 1, tzinfo=UTC)},
        {},
        [],
    )
    spots = pl.concat([q.spot_sample(f, 2) for f in frames.values()])
    monkeypatch.setattr(q, "ZENODO_GAP", 2)
    report = q.run_checks(
        tron=FakeTron(spots),
        pull_dir=pull,
        seeds_path=seeds,
        events_path=events,
        wallets_path=wallets,
        zenodo_path=zenodo,
        official_sha=sha,
        spot_rows=4,
    )
    c = report["checks"]
    assert report["failed"] == ["months"]  # 32 of the 34 months are missing
    assert len(c["months"]["missing"]) == 32 and c["months"]["seed_file_is_the_fixed_one"]
    assert c["balances"]["match"] == 1 and c["balances"]["below"] == 1
    assert c["zenodo_gap"]["others"]["real_transfers"] == 1
    assert c["trongrid_spot"]["matched"] == 4
    text = json.dumps(report, default=str)
    assert not ADDRESS_LIKE.search(text) and tx("2024-01/0") not in text


def test_a_month_file_changed_after_the_run_fails_the_months_check(tmp_path, monkeypatch):
    seeds = tmp_path / "seed_wallets.csv"
    seeds.write_text("wallet\n" + t_form(1) + "\n", encoding="ascii")
    sha = hashlib.sha256(seeds.read_bytes()).hexdigest()
    f = month_frame("2024-01", transfers=[(at("2024-01"), bq(20), bq(1), 7)])
    pull = write_pull(tmp_path, {"2024-01": f}, sha)
    f.head(1).write_parquet(pull / "2024-01.parquet")
    events = tmp_path / "events.parquet"
    pl.DataFrame(
        schema={
            "kind": pl.String,
            "wallet": pl.String,
            "ts": q.DTYPES["TIMESTAMP"],
            "amount_micro": pl.Int64,
        }
    ).write_parquet(events)
    wallets, zenodo = registry_files(tmp_path, {}, {}, [])
    report = q.run_checks(
        tron=FakeTron(q.spot_sample(f, 1)),
        pull_dir=pull,
        seeds_path=seeds,
        events_path=events,
        wallets_path=wallets,
        zenodo_path=zenodo,
        official_sha=sha,
        spot_rows=1,
    )
    assert report["checks"]["months"]["rows_differ_from_the_run_log"] == ["2024-01"]
    assert "row_counts" in report["failed"]


@pytest.mark.parametrize(
    "name",
    [
        "schema",
        "months",
        "window",
        "row_counts",
        "duplicates",
        "balances",
        "trongrid_spot",
        "zenodo_gap",
    ],
)
def test_with_no_pulled_month_every_data_check_fails_or_judges_nothing(tmp_path, name):
    seeds = tmp_path / "seed_wallets.csv"
    seeds.write_text("wallet\n" + t_form(1) + "\n", encoding="ascii")
    (tmp_path / "pull").mkdir()
    events = tmp_path / "events.parquet"
    pl.DataFrame(
        schema={
            "kind": pl.String,
            "wallet": pl.String,
            "ts": q.DTYPES["TIMESTAMP"],
            "amount_micro": pl.Int64,
        }
    ).write_parquet(events)
    wallets, zenodo = registry_files(tmp_path, {}, {}, [])
    report = q.run_checks(
        tron=FakeTron(spot_rows(0)),
        pull_dir=tmp_path / "pull",
        seeds_path=seeds,
        events_path=events,
        wallets_path=wallets,
        zenodo_path=zenodo,
        spot_rows=200,
    )
    judged_nothing = {"balances"}  # no destroy to judge
    assert report["checks"][name]["passed"] == (name in judged_nothing)
