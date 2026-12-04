"""P8 on made-up data: networks and red flags (3.4, RQ3), list F and the off-ramp range (2.1,
RQ5), and clusters with the 2-D map (3.5). Every wallet is made up; no output may name one."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime, timedelta

import networkx as nx
import numpy as np
import polars as pl
import pytest

from frostline.clean import transfers as clean
from frostline.evaluate import clusters, networks, offramp
from frostline.models import data
from frostline.tron import hex_to_base58

ADDRESS = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}")
TS = pl.Datetime("us", "UTC")


def made_up(n: int, tag: str) -> list[str]:
    return [
        hex_to_base58(hashlib.sha256(f"p8 {tag} {i}".encode()).hexdigest()[:40]) for i in range(n)
    ]


def tables(p4, split: str) -> pl.DataFrame:
    kw = {"out_dir": p4.out, "registry": p4.registry_path, "lock": p4.lock, "progress": p4.progress}
    return data.table(split, **kw)


# --- networks -----------------------------------------------------------------------------------


def test_the_graph_holds_only_transfers_before_each_vote(p4):
    frozen = networks.cuts(p4.registry(), "learn")
    assert frozen.height > 0
    e = networks.edges(p4.transfers(), frozen)
    cut = dict(frozen.select("wallet", "cut").iter_rows())
    late = p4.transfers().filter(
        pl.col("src").is_in(list(cut))
        & (pl.col("ts") >= pl.col("src").replace_strict(cut, default=None))
    )
    for src, dst in late.select("src", "dst").iter_rows():
        both = e.filter((pl.col("src") == src) & (pl.col("dst") == dst))
        if both.height:  # the pair may also have earlier transfers; never only late ones
            earlier = p4.transfers().filter(
                (pl.col("src") == src) & (pl.col("dst") == dst) & (pl.col("ts") < cut[src])
            )
            assert earlier.height > 0
    report = networks.network_report(p4.transfers(), p4.registry(), "learn")
    assert report["later_frozen_wallets"] == frozen.height and report["nodes"] > 0
    assert set(report["measures"]) == {
        "in_degree",
        "out_degree",
        "reciprocity",
        "concentration",
        "shared_funders",
    }
    assert not ADDRESS.search(json.dumps(report))


def test_the_campaign_test_finds_batches_that_are_communities():
    a, b = made_up(6, "a"), made_up(6, "b")
    g = nx.Graph()
    for group in (a, b):
        for i, x in enumerate(group):
            for y in group[i + 1 :]:
                g.add_edge(x, y, weight=1.0)
    g.add_edge(a[0], b[0], weight=0.01)
    frozen = pl.DataFrame({"wallet": a + b, "batch_id": [1] * 6 + [2] * 6})
    got = networks.campaign_test(frozen, g, shuffles=200)
    assert got["communities"] == 2 and got["ari"] == pytest.approx(1.0)
    assert got["p"] <= 0.01
    mixed = frozen.with_columns(pl.Series("batch_id", [1, 2] * 6))
    assert networks.campaign_test(mixed, g, shuffles=200)["p"] > 0.05


def test_red_flags_compare_later_frozen_wallets_with_their_set_b_matches(p4):
    learn = tables(p4, "learn")
    got = networks.red_flags(learn, learn, p4.set_b(), resamples=50)
    assert got["later_frozen_rows"] > 0 and got["set_b_rows"] > 0
    assert len(got["flags"]) == 7
    for flag in got["flags"].values():
        assert 0 <= flag["later_frozen_share"] <= 1 and flag["annex_a"].startswith("T")
        if flag["odds_ratio"] is None:  # it fires in neither group
            assert flag["later_frozen_share"] == flag["set_b_share"] == 0
            continue
        lo, hi = flag["odds_ratio_95"]
        assert flag["odds_ratio"] > 0 and 0 < lo <= hi
    assert not ADDRESS.search(json.dumps(got))


def test_a_flag_that_fires_in_neither_group_gets_no_odds_ratio(p4):
    """A share's 90th percentile on Learn can be 1.0, the most it can be, and then "above it"
    never fires; half a count in each cell would turn the two groups' sizes into an odds ratio."""
    learn = tables(p4, "learn").with_columns(pl.lit(1.0).alias("new_share_30d"))
    got = networks.red_flags(learn, learn, p4.set_b(), resamples=20)
    flag = got["flags"]["new_share_30d (high)"]
    assert flag["cut_off"] == 1.0
    assert flag["later_frozen_share"] == flag["set_b_share"] == 0
    assert flag["odds_ratio"] is None and flag["odds_ratio_95"] is None


def test_service_counts_read_only_real_labelled_transfers_before_t():
    w, v, n, quiet, other, bridge, swap = made_up(7, "services")
    t = datetime(2025, 6, 1, tzinfo=UTC)

    def tr(src: str, dst: str, days: float, small: bool = False) -> dict:
        return {"src": src, "dst": dst, "ts": t - timedelta(days=days), "small": small,
                "planted_until": None}  # fmt: skip

    transfers = pl.DataFrame(
        [
            tr(w, bridge, 2),
            tr(bridge, w, 5),  # two with a bridge in the last 7 days, each way
            tr(bridge, w, 1, small=True),  # planted at its own time (2.4): never counted
            tr(w, swap, 20),
            tr(w, bridge, 20),  # a swap and a bridge 20 days before t
            tr(w, other, 100),  # active long before
            tr(w, bridge, 0),
            tr(w, bridge, -1),  # at t and after it: never counted
            tr(v, other, 100),
            tr(v, bridge, 1),
            tr(bridge, v, 3),  # quiet, then two bridges
            tr(n, bridge, 1),
            tr(n, bridge, 2),  # new: two bridges and nothing before
        ],  # fmt: skip
        schema={
            "src": pl.String,
            "dst": pl.String,
            "ts": TS,
            "small": pl.Boolean,
            "planted_until": TS,
        },  # fmt: skip
    )
    list_f = pl.DataFrame({"wallet": [bridge, swap], "kind": ["bridge", "swap"]})
    rows = pl.DataFrame(
        {"obs_id": [1, 2, 3, 4], "wallet": [w, v, n, quiet], "t": [t] * 4},
        schema={"obs_id": pl.Int64, "wallet": pl.String, "t": TS},
    )
    counts = networks.service_counts(rows, transfers, list_f).sort("obs_id")
    assert counts.row(0, named=True) == {
        "obs_id": 1,
        "bridge_7d": 2,
        "bridge_30d": 3,
        "swap_30d": 1,
        "exchange_out_30d": 0,
        "exchange_in_30d": 0,
        "quiet": 2,
        "earlier": 1,
    }
    assert counts.row(3, named=True) == {"obs_id": 4} | dict.fromkeys(counts.columns[1:], 0)
    fired = {k: v.tolist() for k, v in networks.service_fires(rows, counts).items()}
    assert fired == {
        "A2": [False, True, False, False],  # w was busy just before, n was new
        "A3": [False, False, False, False],
        "A8": [True, True, True, False],
        "A9": [True, True, True, False],
        "A10": [True, False, False, False],
    }


def test_service_flags_compare_the_same_rows_and_say_what_list_f_cannot_test(p4):
    learn = tables(p4, "learn")
    cases = learn.filter((pl.col("moment") == "7d") & (pl.col("label") == 1))
    paid = (
        p4.transfers()
        .filter(~clean.planted_at(pl.col("ts")))
        .join(cases.select(pl.col("wallet").alias("src"), "t"), on="src")
        .filter((pl.col("ts") < pl.col("t")) & (pl.col("ts") >= pl.col("t") - pl.duration(days=30)))
    )
    labelled = paid["dst"].unique().sort().to_list()[:4]  # made-up services, paid before t
    assert len(labelled) == 4
    list_f = pl.DataFrame({"wallet": labelled, "kind": ["bridge", "swap"] * 2})
    got = networks.red_flags(
        learn, learn, p4.set_b(), resamples=50, services=(p4.transfers(), list_f)
    )
    service = got["service_flags"]
    assert service["list_f"] == {"bridge": 2, "swap": 2}
    assert list(service["flags"]) == ["A2", "A3", "A8", "A9", "A10"]
    assert service["flags"]["A3"]["not_testable"] == "list F names no exchange"
    for code in ("A2", "A8", "A9", "A10"):
        flag = service["flags"][code]
        assert flag["annex_a"] == code and flag["rule"]
        assert 0 <= flag["later_frozen_share"] <= 1 and 0 <= flag["set_b_share"] <= 1
    assert service["flags"]["A8"]["later_frozen_share"] > 0
    assert len(got["flags"]) == 7  # the checklist's flags are unchanged
    assert "service_flags" not in networks.red_flags(learn, learn, p4.set_b(), resamples=5)
    assert not ADDRESS.search(json.dumps(got))


def test_networks_wait_for_the_lock_for_test_months(tmp_path):
    lock, progress = tmp_path / "lock.md", tmp_path / "progress.md"
    lock.write_text("rules\n", encoding="utf-8")
    progress.write_text("no lock\n", encoding="utf-8")
    assert networks._splits(False, lock, progress) == ("learn", "tune")
    with pytest.raises(networks.StepRefused):
        networks._splits(True, lock, progress)


# --- list F and the off-ramp range ------------------------------------------------------------


def write_list_f(path, rows) -> None:
    lines = ["wallet,service,kind,link,terms_checked"] + [",".join(r) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_list_f_is_refused_without_a_link_or_a_terms_check(tmp_path):
    n = made_up(3, "named")
    path = tmp_path / "list_f.csv"
    write_list_f(
        path, [(n[0], "Exchange one", "exchange", "https://example.org/por", "2026-12-03")]
    )
    assert offramp.load_list_f(path).height == 1
    for bad in (
        (n[1], "Exchange two", "exchange", "", "2026-12-03"),
        (n[1], "Exchange two", "exchange", "https://example.org/por", ""),
        (n[1], "Exchange two", "casino", "https://example.org/por", "2026-12-03"),
        ("not-an-address", "Exchange two", "exchange", "https://example.org/por", "2026-12-03"),
    ):
        write_list_f(path, [bad])
        with pytest.raises(offramp.ListFRefused):
            offramp.load_list_f(path)


def test_the_off_ramp_range_by_value_and_by_wallet():
    w, n, d, e, u, x = made_up(6, "ramp")
    month = date(2025, 5, 1)
    named = pl.DataFrame(
        {
            "wallet": [n],
            "service": ["Exchange"],
            "kind": ["exchange"],
            "link": ["https://e"],
            "terms_checked": ["x"],
        }
    )
    recipients = pl.DataFrame(
        {
            "month": [month, month, month],
            "wallet": [d, e, u],
            "in_micro": [100, 100, 100],
            "top_recipient": [n, x, x],
            "top_recipient_micro": [95, 92, 50],
        }
    )
    deposits = offramp.deposit_like(recipients)
    assert set(deposits["wallet"]) == {d, e}
    outflows = pl.DataFrame(
        {
            "wallet": [w] * 4,
            "dst": [n, d, e, u],
            "month": [month] * 4,
            "usdt": [50.0, 30.0, 10.0, 10.0],
        }
    )
    got = offramp.offramp_range(outflows, deposits, named)
    v = got["all"]["by_value"]
    assert (v["lower"], v["upper"], v["unlabelled"]) == pytest.approx((0.8, 0.9, 0.1))
    assert got["all"]["by_wallet"] == {"lower": 1.0, "upper": 1.0}
    assert got["ten_largest"]["wallets"] == 1 and got["the_rest"]["wallets"] == 0
    assert "paid out" in got["cannot_say"]


def test_pre_vote_outflows_stop_before_each_vote(p4):
    out = offramp.pre_vote_outflows(p4.transfers(), p4.registry(), "learn")
    cut = dict(networks.cuts(p4.registry(), "learn").select("wallet", "cut").iter_rows())
    assert out.height > 0 and set(out["wallet"]) <= set(cut)


# --- clusters and the map -----------------------------------------------------------------------


def blobs(per: int = 25) -> tuple[pl.DataFrame, pl.DataFrame]:
    cols = data.columns("with_balance")
    rng = np.random.default_rng(0)
    rows, types = [], []
    for k, kind in enumerate(("Lists", "Scams", "Undone")):
        centre = rng.normal(0, 1, len(cols)) * 4
        for i in range(per):
            values = np.exp(centre + rng.normal(0, 0.2, len(cols)))
            rows.append(
                {
                    "wallet": f"wallet {k}-{i}",
                    "moment": "7d",
                    "label": 1,
                    **dict(zip(cols, values, strict=True)),
                }
            )
            types.append((f"wallet {k}-{i}", kind))
    return pl.DataFrame(rows), pl.DataFrame(types, schema=["wallet", "origin"], orient="row")


def test_clusters_are_found_described_stable_and_mapped():
    table, types = blobs()
    got = clusters.cluster_report(table, types=types, method="tsne", resamples=10)
    km = got["kmeans"]
    assert km["k"] == 3 and km["stability"] > 0.9
    assert all(len(c["stands_out_by"]) == 3 for c in km["clusters"].values())
    assert sorted(sum(v.values()) for v in km["against_types"].values()) == [25, 25, 25]
    assert all(len(set(v)) == 1 for v in km["against_types"].values())  # one type per cluster
    assert got["map"]["method"] == "t-sne" and len(got["map"]["points"]) == 75
    assert not ADDRESS.search(json.dumps(got))


def test_too_few_rows_are_not_clustered():
    table, _ = blobs(1)
    assert clusters.cluster_report(table)["note"] == "too few rows to cluster"
