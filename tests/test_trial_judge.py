"""The rest of P12 (plan 6.9): a list's seal time from its Bitcoin proof, and the judging.

No network: a stand-in explorer answers with a made-up block header that commits to a made-up
proof. All wallets are made up (tests/p4world.py).
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime, timedelta

import polars as pl
import pytest
from opentimestamps.core.notary import BitcoinBlockHeaderAttestation, PendingAttestation
from opentimestamps.core.op import OpAppend, OpSHA256
from opentimestamps.core.serialize import StreamSerializationContext
from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp

from frostline.trial import blocks, judge, lists, stamp
from p4world import plain

W1, W2, W3, W4, W5, W6, M1, M2, OLD = plain(9, skip=760)
ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}")
HEIGHT = 925_000
BLOCK_TIME = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
BASES = ("https://one.example/api", "https://two.example/api")


def utc(*args) -> datetime:
    return datetime(*args, tzinfo=UTC)


# --- the seal time -----------------------------------------------------------------------------


def proof_for(path, *, height: int | None = HEIGHT) -> bytes:
    """Write PATH.ots with a Bitcoin attestation (or a pending one); return the attested digest."""
    dfile = DetachedTimestampFile(OpSHA256(), Timestamp(hashlib.sha256(path.read_bytes()).digest()))
    tip = dfile.timestamp.ops.add(OpAppend(b"\x07" * 16)).ops.add(OpSHA256())
    if height is None:
        tip.attestations.add(PendingAttestation("https://calendar.example"))
    else:
        tip.attestations.add(BitcoinBlockHeaderAttestation(height))
    with stamp.ots_path(path).open("wb") as fd:
        dfile.serialize(StreamSerializationContext(fd))
    return tip.msg


def header(merkle_root: bytes, when: datetime = BLOCK_TIME) -> bytes:
    """A made-up 80-byte block header (never mined; only its fields matter here)."""
    return (
        (0x20000000).to_bytes(4, "little")
        + b"\x11" * 32
        + merkle_root
        + int(when.timestamp()).to_bytes(4, "little")
        + bytes.fromhex("1702c4e8")
        + (12345).to_bytes(4, "little")
    )


def explorer(raw_by_base: dict[str, bytes], claimed_hash: str | None = None):
    """A stand-in Esplora API: height to block hash, hash to header."""
    calls = []

    def get(url: str) -> str:
        calls.append(url)
        base = next(b for b in raw_by_base if url.startswith(b))
        raw = raw_by_base[base]
        if url.endswith(f"/block-height/{HEIGHT}"):
            return claimed_hash or blocks.header_hash(raw)
        assert url.endswith("/header")
        return raw.hex()

    get.calls = calls
    return get


def test_the_genesis_header_hashes_to_the_genesis_block():
    genesis = bytes.fromhex(
        "01000000" + "00" * 32
        + "3ba3edfd7a7b12b27ac72c3e67768f617fc81bc3888a51323a9fb8aa4b1e5e4a"
        + "29ab5f49ffff001d1dac2b7c"
    )  # fmt: skip
    assert (
        blocks.header_hash(genesis)
        == "000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f"
    )


def test_the_seal_time_is_the_time_of_the_block_that_commits_to_the_proof(tmp_path):
    root = tmp_path / "root.json"
    root.write_text('{"root": "made up"}\n', encoding="utf-8")
    digest = proof_for(root)
    raw = header(digest)
    get = explorer(dict.fromkeys(BASES, raw))
    got = blocks.seal_time(stamp.ots_path(root), root, sources=BASES, get=get)
    assert got["bitcoin_height"] == HEIGHT
    assert got["seal_utc"] == "2026-12-05T12:00:00Z"
    assert got["block_hash"] == blocks.header_hash(raw)
    assert all(
        str(HEIGHT) in u or "/header" in u for u in get.calls
    )  # only heights and hashes go out


def test_a_header_that_does_not_commit_or_check_is_refused(tmp_path):
    root = tmp_path / "root.json"
    root.write_text("{}\n", encoding="utf-8")
    digest = proof_for(root)
    proof = stamp.ots_path(root)
    other = header(b"\x22" * 32)
    with pytest.raises(blocks.SealTimeError, match="does not commit"):
        blocks.seal_time(proof, root, sources=BASES, get=explorer(dict.fromkeys(BASES, other)))
    with pytest.raises(blocks.SealTimeError, match="disagree"):
        mixed = {BASES[0]: header(digest), BASES[1]: header(digest, BLOCK_TIME + timedelta(1))}
        blocks.seal_time(proof, root, sources=BASES, get=explorer(mixed))
    with pytest.raises(blocks.SealTimeError, match="does not hash"):
        lying = explorer(dict.fromkeys(BASES, header(digest)), claimed_hash="00" * 32)
        blocks.seal_time(proof, root, sources=BASES, get=lying)
    root.write_text('{"changed": true}\n', encoding="utf-8")
    with pytest.raises(blocks.SealTimeError, match="not a proof of"):
        blocks.seal_time(proof, root, sources=BASES, get=explorer(dict.fromkeys(BASES, other)))


def test_a_pending_proof_has_no_seal_time_yet(tmp_path):
    root = tmp_path / "root.json"
    root.write_text("{}\n", encoding="utf-8")
    proof_for(root, height=None)
    with pytest.raises(blocks.SealTimeError, match="not confirmed"):
        blocks.seal_time(stamp.ots_path(root), root, sources=BASES, get=explorer({}))


def test_the_seal_record_is_written_once(tmp_path):
    public, store = tmp_path / "trial", tmp_path / "store"
    day = date(2026, 12, 5)
    lists.seal([(W1, "all")], day, now=utc(2026, 12, 5, 6), public=public, store=store)
    root = public / "2026-12-05" / "root.json"
    raw = header(proof_for(root))
    first = blocks.write_seal(
        day, public=public, sources=BASES, get=explorer(dict.fromkeys(BASES, raw))
    )
    again = blocks.write_seal(day, public=public, sources=BASES, get=explorer({}))
    assert first == again and first["seal_utc"] == "2026-12-05T12:00:00Z"
    assert not ADDRESS.search((root.parent / "seal.json").read_text("utf-8"))


# --- the judging -------------------------------------------------------------------------------

S1, S2 = utc(2026, 12, 5, 12), utc(2026, 12, 6, 12)


def registry() -> pl.DataFrame:
    rows = [
        (W1, utc(2026, 12, 13, 12), utc(2026, 12, 14)),  # 8 days after S1: an early hit, frozen
        (W2, utc(2026, 12, 7, 12), None),  # 2 days after S1: a hit, no freeze so far
        (W3, utc(2026, 12, 5, 6), None),  # after the cut-off, before the seal time
        (W5, utc(2026, 12, 20, 12), utc(2026, 12, 21)),  # 14 days after S2: early, frozen
        (M1, utc(2026, 12, 10), None),  # on no list: a miss
        (M2, utc(2026, 12, 11), None),  # on no list, set aside by the job: counted apart
        (OLD, utc(2026, 11, 20), utc(2026, 11, 21)),  # before any seal time: not judged
    ]
    ts = pl.Datetime("us", "UTC")
    return pl.DataFrame(
        rows,
        schema={"wallet": pl.String, "first_vote_at": ts, "first_freeze_at": ts},
        orient="row",
    )


def sealed_lists() -> list[judge.SealedList]:
    return [
        judge.SealedList(date(2026, 12, 5), "aa" * 32, 4, [W1, W2, W3, W4], 925_000, S1,
                         {M2: "history_cut", M1: "below_line"}),
        judge.SealedList(date(2026, 12, 6), "bb" * 32, 2, [W5, W6], 925_150, S2),
        judge.SealedList(date(2026, 12, 7), "cc" * 32, 1, [M1]),  # no seal time yet
    ]  # fmt: skip


def test_hits_so_far_early_hits_and_pending_entries():
    got = judge.judge(sealed_lists(), registry(), utc(2026, 12, 21, 12))
    first, second = got["lists"]
    assert got["label"] == "so far" and got["lists_waiting_for_seal_time"] == ["2026-12-07"]
    assert first | {} == {
        "list_date": "2026-12-05",
        "root": "aa" * 32,
        "size": 4,
        "bitcoin_height": 925_000,
        "seal_utc": "2026-12-05T12:00:00Z",
        "days_elapsed": 16.0,
        "window": "open",
        "hits_so_far": 2,
        "early_hits_so_far": 1,
        "wrong": None,
        "pending": 1,
        "voted_before_seal": 1,
    }
    assert (second["hits_so_far"], second["early_hits_so_far"], second["pending"]) == (1, 1, 1)
    assert got["votes"] == {
        "after_first_seal": 5,
        "caught": 3,
        "caught_early": 2,
        "missed": 1,
        "set_aside": 1,
        "not_followed_by_a_freeze_so_far": 3,
        "median_lead_days": 8.0,
    }


def test_wrong_warnings_count_only_once_the_30_days_are_over():
    got = judge.judge(sealed_lists()[:2], registry(), utc(2027, 1, 6))
    assert [x["window"] for x in got["lists"]] == ["closed", "closed"]
    assert [(x["wrong"], x["pending"]) for x in got["lists"]] == [(1, 0), (1, 0)]
    assert got["label"] == "final"
    assert judge.judge(sealed_lists(), registry(), utc(2027, 1, 6))["label"] == "so far"


def test_only_frozen_hits_name_a_wallet():
    got = judge.judge(sealed_lists(), registry(), utc(2026, 12, 21, 12))
    assert [(h["wallet"], h["lead_days"], h["early"]) for h in got["frozen_hits"]] == [
        (W1, 8.0, True),
        (W5, 14.0, True),
    ]
    shown = set(ADDRESS.findall(json.dumps(got)))
    assert shown == {W1, W5}
    assert not ADDRESS.search(json.dumps(judge.counts_only(got)))


def test_run_judges_live_lists_only_and_waits_for_the_registry(tmp_path):
    public, store = tmp_path / "trial", tmp_path / "store"
    lists.seal([(W1, "all"), (W2, "all")], date(2026, 12, 5), now=utc(2026, 12, 5, 6),
               public=public, store=store)  # fmt: skip
    lists.seal([(W5, "all")], date(2026, 12, 5), rehearsal=True, now=utc(2026, 12, 5, 6),
               public=public, store=store)  # fmt: skip
    seal = {
        "list_date": "2026-12-05",
        "bitcoin_height": 925_000,
        "seal_utc": "2026-12-05T12:00:00Z",
    }
    (public / "2026-12-05" / "seal.json").write_text(json.dumps(seal), encoding="utf-8")
    reg = tmp_path / "wallets.parquet"
    registry().write_parquet(reg)
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps({"built_utc": "2026-12-15T00:00:00+00:00"}), encoding="utf-8")
    got = judge.run(
        write=True,
        now=utc(2026, 12, 30),
        public=public,
        store=store,
        registry=reg,
        registry_summary=summary,
        report=tmp_path / "no_test_report.json",
    )
    assert got["kind"] == "verdict pending"
    assert got["judged_utc"] == "2026-12-15T00:00:00Z"  # votes are known only up to the registry
    assert [x["list_date"] for x in got["lists"]] == ["2026-12-05"]  # the rehearsal is not judged
    assert got["lists"][0]["hits_so_far"] == 2
    written = json.loads((public / "summary.json").read_text(encoding="utf-8"))
    assert written == got and set(ADDRESS.findall(json.dumps(written))) == {W1}


def test_the_lists_count_as_a_trial_only_with_the_useful_verdict(tmp_path):
    report = tmp_path / "p5_test.json"
    report.write_text(json.dumps({"verdict": {"verdict": "Useful early warning."}}), "utf-8")
    assert judge.kind_of_lists(report) == "trial"
    report.write_text(json.dumps({"verdict": {"verdict": "No early warning found."}}), "utf-8")
    assert judge.kind_of_lists(report) == "demonstration"
    assert judge.kind_of_lists(tmp_path / "missing.json") == "verdict pending"
