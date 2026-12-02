"""P12 sealing (plan 6.9): the RFC 6962 tree, one sealed list a day, time stamps and reveals.

No network: stand-in calendars answer the time-stamp requests. All wallets are made up.
"""

import json
from datetime import UTC, date, datetime, timedelta
from itertools import count

import pytest
from hypothesis import given
from hypothesis import strategies as st
from opentimestamps.core.notary import BitcoinBlockHeaderAttestation, PendingAttestation
from opentimestamps.core.timestamp import Timestamp

from frostline.safety import is_forbidden
from frostline.trial import lists, merkle, stamp
from frostline.trial.__main__ import main as trial_main
from frostline.trial.reveal import RevealRefused, reveal, verify_reveal
from frostline.tron import hex_to_base58

DAY = date(2026, 12, 5)
NOON = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)

# Known RFC 6962 roots for the first 1 to 8 leaves of the eight-leaf set used in Certificate
# Transparency test suites. Our tree reproduces all eight, which checks both.
CT_LEAVES = ["", "00", "10", "2021", "3031", "40414243", "5051525354555657",
             "606162636465666768696a6b6c6d6e6f"]  # fmt: skip
CT_ROOTS = [
    "6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d",
    "fac54203e7cc696cf0dfcb42c92a1d9dbaf70ad9e621f4bd8d98662f00e3c125",
    "aeb6bcfe274b70a14fb067a5e5578264db0fa9b51af5e0ba159158f329e06e77",
    "d37ee418976dd95753c1c73862b9398fa2a2cf9b4ff0fdfe8b30cd95209614b7",
    "4e3bbb1f7b478dcfe71fb631631519a3bca12c9aefca1612bfce4c13a86264d4",
    "76e67dadbcdf1e10e1b74ddc608abd2f98dfb16fbce75277b5232a127f2087ef",
    "ddb89be403809e325750d3d263cd78929c2942b7942a34b77e122c9594a74c8c",
    "5dc9da79a70659a9ad559cb701ded9a2ab9d823aad2f4960cfe370eff4604328",
]


def wallets(n: int, start: int = 1) -> list[str]:
    return [hex_to_base58(f"{i:040x}") for i in range(start, start + n)]


def day_list(n: int = 5) -> list[tuple[str, str]]:
    return [(w, f"b{i // 2 + 1}") for i, w in enumerate(wallets(n))]


def sealed(tmp_path, n: int = 5, **kw):
    return lists.seal(
        day_list(n), DAY, now=NOON, public=tmp_path / "trial", store=tmp_path / "store", **kw
    )


# --- the tree ------------------------------------------------------------------------------------


def test_the_tree_reproduces_the_certificate_transparency_roots():
    leaves = [bytes.fromhex(h) for h in CT_LEAVES]
    assert merkle.root([]) == merkle.EMPTY_ROOT
    for n, expected in enumerate(CT_ROOTS, start=1):
        assert merkle.root(leaves[:n]).hex() == expected


@given(st.integers(min_value=1, max_value=70))
def test_every_leaf_proves_itself_and_nothing_else_does(n):
    hashes = [merkle.leaf_hash(i.to_bytes(4, "big")) for i in range(n)]
    root = merkle.root_from_leaf_hashes(hashes)
    for i in range(n):
        path = merkle.audit_path(i, hashes)
        assert merkle.verify_inclusion(hashes[i], i, n, path, root)
        assert not merkle.verify_inclusion(merkle.leaf_hash(b"other"), i, n, path, root)
        # A proof alone cannot tell some tree sizes apart (3 and 4 leaves, for leaf 0), so the
        # size is published next to the root and every reveal is checked against both.
        assert not merkle.verify_inclusion(hashes[i], n, n, path, root)
        if n > 1:
            assert not merkle.verify_inclusion(hashes[i], (i + 1) % n, n, path, root)
            assert not merkle.verify_inclusion(hashes[i], i, n, path[:-1], root)


def test_a_leaf_can_never_pass_for_an_inner_node():
    a, b = merkle.leaf_hash(b"a"), merkle.leaf_hash(b"b")
    inner = merkle.node_hash(a, b)
    assert merkle.leaf_hash(b"\x01" + a + b) != inner  # the 0x00 and 0x01 prefixes differ


# --- one sealed list a day ----------------------------------------------------------------------


def test_sealing_writes_a_private_list_and_a_public_root_that_names_no_wallet(tmp_path):
    record = sealed(tmp_path)
    public_text = (tmp_path / "trial" / "2026-12-05" / "root.json").read_text(encoding="utf-8")
    assert not any(w in public_text for w, _ in day_list())
    assert record["size"] == 5 and record["kind"] == "live"
    assert record["data_cutoff_utc"] == "2026-12-05T00:00:00Z"
    private = lists.load_private(DAY, store=tmp_path / "store")
    hashes = [
        lists.entry_leaf(e, DAY) for e in sorted(private["entries"], key=lambda e: e["index"])
    ]
    assert merkle.root_from_leaf_hashes(hashes).hex() == record["root"] == private["root"]
    assert hashes == sorted(hashes)  # leaves in hash order, so position says nothing about rank
    salts = [e["salt"] for e in private["entries"]]
    assert len(set(salts)) == 5 and all(len(bytes.fromhex(s)) == 32 for s in salts)


def test_the_same_list_sealed_twice_gives_unrelated_roots(tmp_path):
    first = sealed(tmp_path / "a")["root"]
    second = sealed(tmp_path / "b")["root"]
    assert first != second  # fresh salts: nobody can test whether a wallet is on a list


def test_one_list_a_day_and_never_added_later(tmp_path):
    sealed(tmp_path)
    with pytest.raises(lists.SealRefused, match="already has a sealed list"):
        sealed(tmp_path)
    with pytest.raises(lists.SealRefused, match="sealed on its own date"):
        lists.seal(day_list(), DAY - timedelta(days=1), now=NOON, public=tmp_path, store=tmp_path)
    with pytest.raises(lists.SealRefused, match="sealed on its own date"):
        lists.seal(day_list(), DAY + timedelta(days=1), now=NOON, public=tmp_path, store=tmp_path)


def test_a_rehearsal_has_its_own_folders_and_any_date(tmp_path):
    record = lists.seal(
        day_list(), date(2026, 12, 2), rehearsal=True, now=NOON,
        public=tmp_path / "trial", store=tmp_path / "store",
    )  # fmt: skip
    assert record["kind"] == "rehearsal"
    assert (tmp_path / "trial" / "rehearsals" / "2026-12-02" / "root.json").exists()
    assert not (tmp_path / "trial" / "2026-12-02").exists()


def test_bad_entries_are_refused(tmp_path):
    w = wallets(2)
    for entries, message in (
        ([("TNotAnAddress", "b1")], "not valid TRON addresses"),
        ([(w[0], "b1"), (w[0], "b2")], "appears twice"),
        ([(w[0], "band one")], "rank bands"),
    ):
        with pytest.raises(lists.SealRefused, match=message):
            lists.seal(entries, DAY, now=NOON, public=tmp_path, store=tmp_path)
    salts = iter([b"\x01" * 32] * 2)
    with pytest.raises(lists.SealRefused, match="own 32-byte salt"):
        lists.seal([(w[0], "b1"), (w[1], "b1")], DAY, now=NOON, public=tmp_path, store=tmp_path,
                   token=lambda n: next(salts))  # fmt: skip


def test_an_empty_day_still_gets_its_root(tmp_path):
    record = lists.seal([], DAY, now=NOON, public=tmp_path / "trial", store=tmp_path / "store")
    assert record["size"] == 0 and record["root"] == merkle.EMPTY_ROOT.hex()


def test_the_store_is_blocked_from_git_and_the_public_files_are_not():
    assert is_forbidden("trial_store/2026-12-05/list.json")
    assert not is_forbidden("trial/2026-12-05/root.json")
    assert not is_forbidden("trial/2026-12-05/root.json.ots")
    assert not is_forbidden("trial/2026-12-05/reveals/" + wallets(1)[0] + ".json")


def test_the_list_file_needs_exactly_its_two_columns(tmp_path):
    good = tmp_path / "good.csv"
    good.write_text("wallet,rank_band\n" + "".join(f"{w},{b}\n" for w, b in day_list(2)))
    assert lists.read_list_csv(good) == day_list(2)
    bad = tmp_path / "bad.csv"
    bad.write_text("wallet,score\nT1,0.9\n")
    with pytest.raises(lists.SealRefused, match="exactly wallet and rank_band"):
        lists.read_list_csv(bad)


# --- time stamps ---------------------------------------------------------------------------------


class FakeCalendar:
    """Answers like a public calendar: a pending attestation now, a Bitcoin block later."""

    ready = count(1)

    def __init__(self, url: str, *, down: bool = False):
        self.url, self.down = url, down

    def submit(self, digest, timeout=None):
        if self.down:
            raise TimeoutError
        t = Timestamp(digest)
        t.attestations.add(PendingAttestation("https://alice.btc.calendar.opentimestamps.org"))
        return t

    def get_timestamp(self, commitment, timeout=None):
        t = Timestamp(commitment)
        t.attestations.add(BitcoinBlockHeaderAttestation(926_100))
        return t


def test_stamping_writes_a_pending_proof_for_exactly_this_file(tmp_path):
    record = sealed(tmp_path)
    root_file = tmp_path / "trial" / "2026-12-05" / "root.json"
    proof = stamp.stamp_file(root_file, calendar=FakeCalendar)
    assert proof.name == "root.json.ots"
    summary = stamp.proof_summary(proof, root_file)
    assert summary["matches_file"] and summary["bitcoin_heights"] == []
    assert summary["pending"] == ["https://alice.btc.calendar.opentimestamps.org"]
    assert record["root"] in root_file.read_text(encoding="utf-8")
    with pytest.raises(stamp.StampError, match="stamped once"):
        stamp.stamp_file(root_file, calendar=FakeCalendar)


def test_stamping_needs_two_calendars_to_answer(tmp_path):
    f = tmp_path / "lock.txt"
    f.write_text("analysis lock")
    only_first = stamp.CALENDARS[0]
    with pytest.raises(stamp.StampError, match="only 1 of 4 calendars answered"):
        stamp.stamp_file(f, calendar=lambda url: FakeCalendar(url, down=url != only_first))
    assert not stamp.ots_path(f).exists()
    stamp.stamp_file(f, calendar=lambda url: FakeCalendar(url, down="eternitywall" in url))
    assert stamp.ots_path(f).exists()


def test_upgrading_adds_the_bitcoin_block_only_from_whitelisted_calendars(tmp_path):
    f = tmp_path / "root.json"
    f.write_text("{}")
    proof = stamp.stamp_file(f, calendar=FakeCalendar)
    assert stamp.upgrade_file(proof, calendar=FakeCalendar, whitelist=set()) is False
    assert stamp.upgrade_file(proof, calendar=FakeCalendar) is True
    assert stamp.proof_summary(proof, f)["bitcoin_heights"] == [926_100]
    assert stamp.upgrade_file(proof, calendar=FakeCalendar) is False  # nothing new the second time


# --- reveals -------------------------------------------------------------------------------------


def test_a_frozen_wallet_is_revealed_with_a_proof_anyone_can_check(tmp_path):
    record = sealed(tmp_path, n=7)
    target = day_list(7)[3][0]
    path = reveal(DAY, target, frozen_at=NOON + timedelta(days=9),
                  public=tmp_path / "trial", store=tmp_path / "store")  # fmt: skip
    revealed = json.loads(path.read_text(encoding="utf-8"))
    assert revealed["wallet"] == target and revealed["tree_size"] == 7
    assert verify_reveal(revealed, record)
    assert not any(w in path.read_text(encoding="utf-8") for w, _ in day_list(7) if w != target)
    other_index = (revealed["leaf_index"] + 1) % 7
    for field, value in (("salt", "00" * 32), ("rank_band", "b9"), ("leaf_index", other_index)):
        assert not verify_reveal({**revealed, field: value}, record)
    assert trial_main(["verify", str(path)]) == 0  # reads root.json next to the reveals folder


def test_never_frozen_wallets_are_never_revealed(tmp_path):
    sealed(tmp_path)
    with pytest.raises(RevealRefused, match="frozen"):
        reveal(DAY, day_list()[0][0], frozen_at=None,
               public=tmp_path / "trial", store=tmp_path / "store")  # fmt: skip
    with pytest.raises(RevealRefused, match="not on the list"):
        reveal(DAY, wallets(1, start=99)[0], frozen_at=NOON,
               public=tmp_path / "trial", store=tmp_path / "store")  # fmt: skip


def test_a_changed_store_cannot_be_revealed_against_the_published_root(tmp_path):
    sealed(tmp_path)
    list_file = tmp_path / "store" / "2026-12-05" / "list.json"
    private = json.loads(list_file.read_text(encoding="utf-8"))
    private["entries"][0]["rank_band"] = "b9"
    list_file.write_text(json.dumps(private), encoding="utf-8")
    with pytest.raises(RevealRefused, match="does not match the published root"):
        reveal(DAY, private["entries"][1]["wallet"], frozen_at=NOON,
               public=tmp_path / "trial", store=tmp_path / "store")  # fmt: skip


def test_steps_that_send_or_publish_need_approval(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("wallet,rank_band\n")
    for argv in (["seal", "--input", str(f)], ["stamp", "--date", "2026-12-05"],
                 ["reveal", "--date", "2026-12-05", "--wallet", wallets(1)[0]]):  # fmt: skip
        with pytest.raises(SystemExit, match="needs Kartik's approval"):
            trial_main(argv)
