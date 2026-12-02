"""A small made-up world for the P4 tests (plan 9.1).

It writes a freeze registry, monthly pull files in BigQuery's form and the base facts into a
temporary folder, then runs every P4 step there: cleaning, transfer facts, observations,
features, Set B and the leakage checks L1 to L14.

Every address is made up from a hash of a counter; none is a real wallet. The world holds the
cases the checks and the comparison sets must handle: planted and lookalike transfers,
zero-value records, transfers after S minus 1 hour and after a freeze, a wallet voted on later,
a voted-only wallet, a wallet frozen without a vote, frozen wallets that are themselves in the
hash sample, a guarded wallet-month, a very busy wallet, a thin one, a frozen wallet with no
transfers, and moments cut by the left edge.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import cache
from pathlib import Path

import polars as pl

from frostline import kg
from frostline.clean import transfers as clean
from frostline.controls import sets as controls
from frostline.features import build, leakage
from frostline.pull import quality as q
from frostline.pull.transfers import COLUMNS
from frostline.tron import bigquery_form, hex_to_base58

SCHEMA = {name: q.DTYPES[kind] for name, kind in COLUMNS}
TS = pl.Datetime("us", "UTC")
MICRO = clean.MICRO
# Two made-up addresses whose lookalike keys (plan 2.4) match, found once by a search.
LOOK_COPIED, LOOK_SENDER = 284354, 347820
CANDIDATES = 15_000
GUARDED_MONTH = "2025-01"
BUSY = 1001


def addr(i: int) -> str:
    """A made-up address as 'T...' text."""
    return hex_to_base58(hashlib.sha256(f"p4 world {i}".encode()).hexdigest()[:40])


def utc(y: int, m: int, d: int, hh: int = 0, mm: int = 0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=UTC)


@cache
def _hashes() -> pl.DataFrame:
    return controls.wallet_hashes([addr(i) for i in range(1, CANDIDATES)])


def sampled(part: str, n: int, skip: int = 0) -> list[str]:
    """n made-up addresses of the hash sample whose fixed part is the given split."""
    got = _hashes().filter(pl.col("sampled") & (pl.col("part") == part))["wallet"].to_list()
    assert len(got) >= skip + n, "not enough made-up sample addresses"
    return got[skip : skip + n]


def plain(n: int, skip: int = 0) -> list[str]:
    """n made-up addresses outside the hash sample."""
    return _hashes().filter(~pl.col("sampled"))["wallet"].to_list()[skip : skip + n]


def transfer_frame(rows: list[tuple[datetime, str, str, float]]) -> pl.DataFrame:
    """Cleaned-form transfers (clean.COLUMNS) from (ts, src, dst, USDT) rows."""
    return pl.DataFrame(
        [
            {
                "ts": ts,
                "tx": hashlib.sha256(f"row {k}".encode()).hexdigest(),
                "log_index": 0,
                "src": src,
                "dst": dst,
                "amount_micro": round(usdt * MICRO),
            }
            for k, (ts, src, dst, usdt) in enumerate(rows)
        ],
        schema={
            "ts": TS,
            "tx": pl.String,
            "log_index": pl.Int64,
            "src": pl.String,
            "dst": pl.String,
            "amount_micro": pl.Int64,
        },
    )


def month_file(
    month: str,
    rows: list[tuple[datetime, str, str, float]],
    guard: list[str] = (),
    extra: list[dict] = (),
) -> pl.DataFrame:
    """One monthly pull file as P3 writes it: transfers and guard rows in BigQuery's '0x' form,
    with a recipient summary and the month's totals that P4 must ignore."""
    start = date(int(month[:4]), int(month[5:]), 1)
    recs = [
        {
            "part": "transfer",
            "month": start,
            "ts": ts,
            "tx": hashlib.sha256(f"{month}/{k}".encode()).hexdigest(),
            "log_index": k % 3,
            "src": bigquery_form(src),
            "dst": bigquery_form(dst),
            "amount_micro": round(usdt * MICRO),
        }
        for k, (ts, src, dst, usdt) in enumerate(rows)
    ]
    recs += [
        {
            "part": "guard_summary",
            "month": start,
            "wallet": bigquery_form(w),
            "n_in": 3000,
            "n_out": 2500,
            "in_micro": 1,
            "out_micro": 1,
        }
        for w in guard
    ]
    some = rows[0][1] if rows else addr(1)
    recs.append(
        {
            "part": "recipient_summary",
            "month": start,
            "wallet": bigquery_form(some),
            "n_in": 1,
            "n_out": 1,
            "in_micro": 1,
            "out_micro": 1,
            "from_frozen_micro": 1,
            "top_recipient": bigquery_form(some),
            "top_recipient_micro": 1,
        }
    )
    recs.append(
        {"part": "month_total", "month": start, "transfers": len(rows), "kept_transfers": len(rows)}
    )
    recs += list(extra)
    return pl.DataFrame([{n: r.get(n) for n in q.NAMES} for r in recs], schema=SCHEMA)


# --- The world ---------------------------------------------------------------------------------

SAMPLED = {
    "learn": ["F3", "V1", "N1", "A1", "A2", "A3", "ABUSY", "ATHIN", "L0", "L1", "L2", "L3"],
    "tune": ["T0", "T1", "T2", "T3", "T4", "T5"],
    "test": ["F4", "E0", "E1", "E2", "E3", "E4", "E5"],
}
PLAIN = [
    *["F1", "F2", "F5", "F6", "F7", "D1", "H1", "P", "Q", "G", "X", "DEP", "Z1", "Z2"],
    *[f"FH{k}" for k in range(5)],
    *[f"H{k}" for k in range(10)],
    *[f"B{k}" for k in range(BUSY)],
]
# name, split, first vote S, first freeze F, batch
REGISTRY = [
    ("F1", "learn", utc(2025, 3, 10, 12), utc(2025, 3, 10, 14), 1),
    ("F2", "learn", utc(2025, 3, 10, 12, 5), utc(2025, 3, 10, 15, 5), 1),
    ("F5", "learn", utc(2024, 8, 15, 10), utc(2024, 8, 15, 13), 2),
    ("F7", "learn", utc(2025, 6, 15, 12), utc(2025, 6, 15, 13), 3),
    ("F3", "tune", utc(2025, 11, 5, 8), utc(2025, 11, 5, 9), 4),
    ("F6", "tune", utc(2025, 12, 1, 10), utc(2025, 12, 1, 11), 5),
    ("F4", "test", utc(2026, 3, 1, 9), utc(2026, 3, 1, 10), 6),
    ("D1", "description", utc(2024, 3, 1), utc(2024, 3, 1, 2), 7),
    ("H1", "held_out", utc(2026, 11, 10), utc(2026, 11, 10, 1), 8),
    ("V1", "voted_only", utc(2025, 2, 1), None, None),
    ("N1", "no_vote", None, utc(2025, 5, 1), None),
]
FROZEN_HUBS = [f"FH{k}" for k in range(5)]
HUBS = [f"H{k}" for k in range(10)]


@cache
def names() -> dict[str, str]:
    """Each role of the world and its made-up address."""
    a: dict[str, str] = {}
    for part, wanted in SAMPLED.items():
        a |= dict(zip(wanted, sampled(part, len(wanted)), strict=True))
    a |= dict(zip(PLAIN, plain(len(PLAIN)), strict=True))
    a["R"], a["L"] = addr(LOOK_COPIED), addr(LOOK_SENDER)
    assert len(set(a.values())) == len(a)
    return a


def regular(name: str, first: datetime, last: datetime, every: int, hubs: list[str], k: int):
    """A transfer every few days with the hubs, in and out by turns, 300 to 744 USDT."""
    rows, t, n = [], first, 0
    while t <= last:
        hub = hubs[(n + k) % len(hubs)]
        usdt = 500 if n % 4 == 3 else 300 + 37 * ((n + k) % 13)
        rows.append((t, hub, name, usdt) if n % 2 == 0 else (t, name, hub, usdt))
        t += timedelta(days=every)
        n += 1
    return rows


def world_transfers() -> list[tuple[datetime, str, str, float]]:
    """(ts, src, dst, USDT) by role name."""
    fh, hubs = FROZEN_HUBS, HUBS
    rows = regular("F1", utc(2024, 2, 1, 6), utc(2025, 3, 9, 6), 4, fh, 1)
    rows += [
        (utc(2025, 3, 10, 8), "FH0", "F1", 400),  # the last transfer before S minus 1 hour
        (utc(2025, 3, 10, 11, 30), "F1", "FH1", 350),  # after S minus 1 hour (L1)
        (utc(2025, 3, 10, 13), "F1", "FH2", 100),  # after S, before the freeze
        (utc(2025, 3, 11, 9), "DEP", "F1", 1000),  # a deposit after the freeze (L2)
        (utc(2025, 3, 1, 10), "P", "F1", 1),  # planted: P never sends more than 10
        (utc(2025, 3, 5, 10), "P", "F1", 2),
        (utc(2025, 1, 5, 10), "Q", "F1", 5),  # planted until Q sends 50 elsewhere
        (utc(2025, 2, 20, 10), "Q", "X", 50),
        (utc(2025, 1, 10, 10), "F1", "R", 500),  # R becomes a real counterparty of F1
        (utc(2025, 2, 1, 10), "L", "F1", 0.5),  # L copies R: planted and lookalike
        (utc(2025, 2, 10, 10), "G", "F1", 200),  # G paid F5 before F5's freeze
        (utc(2025, 3, 2, 10), "F1", "F3", 300),  # F3 is frozen only later (L5)
        (utc(2025, 1, 25, 10), "F1", "F5", 250),  # F5 is frozen by then
        (utc(2025, 2, 15, 10), "Z1", "F1", 0),  # zero-value records
        (utc(2025, 2, 16, 10), "F1", "Z2", 0),
        (utc(2025, 3, 2, 10), "P", "F2", 1),  # F2's only transfer is planted
    ]
    rows += regular("F5", utc(2024, 3, 1, 7), utc(2024, 8, 14, 7), 4, fh, 5)
    rows += [
        (utc(2024, 8, 15, 9, 30), "F5", "FH3", 600),  # after S minus 1 hour
        (utc(2024, 6, 1, 10), "G", "F5", 300),
        (utc(2024, 7, 20, 10), "A1", "F5", 400),
        (utc(2024, 8, 20, 10), "DEP", "F5", 700),  # after the freeze
    ]
    rows += regular("F7", utc(2024, 12, 1, 3), utc(2025, 6, 15, 3), 4, fh, 7)
    rows += regular("F3", utc(2025, 3, 1, 5), utc(2025, 11, 4, 5), 3, fh, 3)
    rows += regular("F4", utc(2025, 6, 1, 4), utc(2026, 2, 28, 4), 3, fh, 4)
    rows += regular("D1", utc(2024, 1, 5, 2), utc(2024, 2, 28, 2), 5, fh, 2)
    rows += regular("V1", utc(2024, 6, 1, 8), utc(2025, 6, 30), 4, hubs, 6)
    rows += regular("N1", utc(2024, 10, 1, 9), utc(2025, 8, 31), 4, hubs, 11)
    rows += regular("A1", utc(2024, 2, 1, 10), utc(2025, 8, 31), 4, hubs, 7)
    rows += [
        r
        for r in regular("A2", utc(2024, 2, 1, 11), utc(2025, 8, 31), 5, hubs, 8)
        if r[0].strftime("%Y-%m") != GUARDED_MONTH
    ]
    rows += regular("A3", utc(2024, 2, 1, 12), utc(2025, 8, 31), 4, hubs, 9)
    rows += [(utc(2024, 7, 1, 10), "G", "A3", 150)]
    rows += regular("ABUSY", utc(2024, 2, 1, 13), utc(2025, 8, 31), 5, hubs, 10)
    rows += [(utc(2025, 1, 1) + timedelta(hours=k), f"B{k}", "ABUSY", 30) for k in range(BUSY)]
    rows += [(utc(2025, 2, 20, 10), "H4", "ATHIN", 400), (utc(2025, 3, 1, 10), "ATHIN", "H5", 300)]
    for i in range(4):
        rows += regular(f"L{i}", utc(2024, 1, 3, i), utc(2025, 9, 30), 3 + i, hubs, 12 + i)
    for i in range(6):
        rows += regular(f"T{i}", utc(2025, 3, 1, i), utc(2025, 12, 31), 3 + i % 3, hubs, 20 + i)
        rows += regular(f"E{i}", utc(2025, 6, 1, i), utc(2026, 10, 30), 3 + i % 3, hubs, 30 + i)
    return rows


def registry_frame(a: dict[str, str]) -> pl.DataFrame:
    return pl.DataFrame(
        [
            {
                "wallet": a[n],
                "first_vote_at": s,
                "first_freeze_at": f,
                "voted_only": s is not None and f is None,
                "batch_id": b,
                "split": split,
            }
            for n, split, s, f, b in REGISTRY
        ],
        schema={
            "wallet": pl.String,
            "first_vote_at": TS,
            "first_freeze_at": TS,
            "voted_only": pl.Boolean,
            "batch_id": pl.Int64,
            "split": pl.String,
        },
    )


def base_edges(a: dict[str, str]) -> pl.DataFrame:
    """The P1 facts of the world: votes, freezes, batches, a release, a dated list entry, and an
    undated list entry and court label (description only)."""
    rows = []
    for k, (n, _, s, f, b) in enumerate(REGISTRY):
        w = f"wallet:{a[n]}"
        if s is not None:
            rows.append((f"vote:{k}", w, "vote_to_freeze", s))
        if f is not None:
            rows.append(("issuer:tether", w, "froze", f))
        if b is not None:
            rows.append((w, f"batch:{b}", "in_batch", s))
    rows += [
        ("issuer:tether", f"wallet:{a['D1']}", "released", utc(2024, 5, 1)),
        (f"wallet:{a['F1']}", "list:OFAC", "listed_on", utc(2025, 6, 1)),
        (f"wallet:{a['A1']}", "list:NBCTF", "listed_on", None),
        (f"wallet:{a['A3']}", "court:role_a", "labelled_as", None),
    ]
    return pl.DataFrame(
        [
            {"src": s, "dst": d, "relation": r, "known_from": k, "source": "made-up world"}
            for s, d, r, k in rows
        ],
        schema=kg.EDGE_SCHEMA,
    ).with_columns(pl.lit("test").alias("run_id"))


@dataclass
class Run:
    a: dict[str, str]
    root: Path
    pull: Path
    transfers_dir: Path
    registry_path: Path
    out: Path
    lock: Path
    progress: Path
    edges: pl.DataFrame
    clean_summary: dict
    summary: dict
    report: dict

    def obs(self) -> pl.DataFrame:
        return pl.read_parquet(self.out / "observations.parquet")

    def features(self) -> pl.DataFrame:
        return pl.concat(
            pl.read_parquet(self.out / f"features-{s}.parquet") for s in controls.MODELLED
        ).sort("obs_id", "version")

    def diagnostics(self) -> pl.DataFrame:
        return pl.concat(
            pl.read_parquet(self.out / f"diagnostics-{s}.parquet") for s in controls.MODELLED
        ).sort("obs_id")

    def transfers(self) -> pl.DataFrame:
        return pl.read_parquet(self.transfers_dir / "transfers.parquet")

    def registry(self) -> pl.DataFrame:
        return pl.read_parquet(self.registry_path)

    def set_b(self) -> pl.DataFrame:
        return pl.read_parquet(self.out / "set_b.parquet")

    def row(self, name: str, moment: str, group: str = "frozen", case: str | None = None) -> dict:
        """One observation: a frozen wallet at a moment, or a Set A wallet drawn for a case."""
        obs = self.obs()
        if group == "frozen":
            hit = obs.filter(
                (pl.col("group") == "frozen")
                & (pl.col("wallet") == self.a[name])
                & (pl.col("moment") == moment)
            )
        else:
            case_id = self.row(case, moment)["obs_id"]
            hit = obs.filter(
                (pl.col("group") == "set_a")
                & (pl.col("wallet") == self.a[name])
                & (pl.col("case_obs_id") == case_id)
            )
        assert hit.height == 1, (name, moment, group, case, hit.height)
        return hit.row(0, named=True)

    def feature(self, obs_id: int, name: str, version: str = "full"):
        f = self.features().filter((pl.col("obs_id") == obs_id) & (pl.col("version") == version))
        return f[name][0]


def run_world(root: Path) -> Run:
    a = names()
    pull = root / "pull"
    pull.mkdir(parents=True)
    by_month: dict[str, list] = {}
    for ts, src, dst, usdt in sorted(world_transfers(), key=lambda r: r[0]):
        by_month.setdefault(ts.strftime("%Y-%m"), []).append((ts, a[src], a[dst], usdt))
    for month, rows in by_month.items():
        guard = [a["A2"]] if month == GUARDED_MONTH else []
        month_file(month, rows, guard).write_parquet(pull / f"{month}.parquet")
    registry_path = root / "registry" / "wallets.parquet"
    registry_path.parent.mkdir(parents=True)
    registry_frame(a).write_parquet(registry_path)
    kg_dir = root / "kg"
    kg_dir.mkdir()
    base_edges(a).write_parquet(kg_dir / "edges.parquet")
    transfers_dir = root / "transfers"
    clean_summary = clean.build(pull, transfers_dir)
    kg.build_transfer_facts(transfers_dir, registry_path, out=kg_dir / "transfer_edges.parquet")
    edges = kg.load_edges(kg_dir / "edges.parquet", kg_dir / "transfer_edges.parquet")
    out = root / "features"
    summary = build.run(transfers_dir, registry_path, out, edges=edges)
    lock, progress = root / "docs" / "analysis-lock.md", root / "progress.md"
    progress.write_text("# Progress\n", encoding="utf-8")
    report = leakage.run_checks(
        out_dir=out,
        transfers_dir=transfers_dir,
        registry_path=registry_path,
        edges=edges,
        lock=lock,
        progress=progress,
    )
    return Run(
        a=a,
        root=root,
        pull=pull,
        transfers_dir=transfers_dir,
        registry_path=registry_path,
        out=out,
        lock=lock,
        progress=progress,
        edges=edges,
        clean_summary=clean_summary,
        summary=summary,
        report=report,
    )
