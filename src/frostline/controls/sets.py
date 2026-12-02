"""P4: moments and comparison wallets (plan 2.5, 2.6, 2.7).

Each later-frozen wallet of Learn, Tune and Test is observed at eight moments t before its public
vote S: S minus 1 hour, and 1, 3, 7, 14, 30, 60 and 90 days before (2.6). Comparison wallets are
drawn by risk-set sampling at the same calendar moments (2.5):

- The pool at t: wallets of the 1-in-200 hash sample with a real transfer in the 30 days before
  t, and with no public vote (executed or not) and no freeze by t. A wallet voted on later may
  serve before its vote, because nobody could have known then (L4); a voted-only wallet leaves at
  its vote, not before (L12). "Real" leaves out zero-value records and transfers planted at t
  (2.4).
- One split each (2.7): the hash sample is cut into three fixed parts by another part of the same
  SHA-256 (bytes 4 to 7, modulo 3), one part each for Learn, Tune and Test, so a comparison
  wallet serves in one split only. Cutting by hash, not by first use, keeps the Test pool free of
  anything that happened in Learn.
- Set A: about 20 wallets per frozen wallet and moment, from that pool at that exact moment, the
  frozen wallet itself left out. Each wallet has a fixed place on a ring (bytes 8 to 15 of the
  SHA-256). A draw starts at a place fixed by a hash of the frozen wallet and the moment, and
  takes the first pool members it meets. It depends only on who is in the pool at t, so activity
  after t cannot change it (L3). Weight: 200 x 3 x pool size / wallets drawn, so the weights at
  one moment add up to the estimated number of real wallets in the pool.
- Set B: about 5 per frozen wallet and moment, taken from Set A of the same split and matched on
  four coarse bands measured at t (2.5): days since the last real transfer, real transfers and
  USDT moved in the 180 days before t, and the month of the first real transfer in the data
  (first-seen month). The nearest Set A rows in time come first, at most 7 days away, and each
  is used once.

Statuses at t (2.3, 2.5), the same for both groups and each counted openly: "output_guard" when a
wallet-month that the pull returned as a summary only overlaps the 180 days before t, so its
transfers are incomplete; "very_busy" with over 1,000 counterparties in 90 days or over 5,000
transfers in 30 days; "not_enough_history" with fewer than 3 real transfers so far (before t,
from the data start), or none in the 30 days before t; otherwise "scored". The counts use real
transfers, so planted records cannot push a wallet over or under a line.

A later-frozen wallet is "not warnable" (2.7, coverage ceiling) when it has no real transfer in
the data before S minus 1 hour.

The plan does not fix these choices: the three-part cut, the ring draw, Set B's band edges, its
180-day windows and its 7-day limit, the output-guard status, real transfers in the status
counts, the first-seen month and the warnable flag. They are listed in progress.md for the team
and can change before the analysis lock.
"""

from __future__ import annotations

import bisect
import hashlib
from collections.abc import Iterable
from datetime import UTC, date, datetime

import numpy as np
import polars as pl

from frostline.clean.transfers import sides
from frostline.config import settings

MODELLED = ("learn", "tune", "test")
PARTS = len(MODELLED)
DAY_MS = 86_400_000
HOUR_MS = 3_600_000
SHIFT = 37  # bits for the milliseconds after the data start, about 4.3 years
SET_B_MAX_DAYS = 7
BANDS = {
    "days_since_last": (1, 7),
    "real_transfers_180d": (10, 100, 1000),
    "usdt_180d": (1e2, 1e4, 1e6),
}
OBS_SCHEMA = {
    "obs_id": pl.Int64,
    "group": pl.String,
    "split": pl.String,
    "wallet": pl.String,
    "t": pl.Datetime("us", "UTC"),
    "moment": pl.String,
    "case_obs_id": pl.Int64,
    "s_at": pl.Datetime("us", "UTC"),
    "f_at": pl.Datetime("us", "UTC"),
    "batch_id": pl.Int64,
    "draw": pl.Int64,
    "pool_size": pl.Int64,
    "weight": pl.Float64,
}


def _ms(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() * 1000)


def data_start_ms() -> int:
    return _ms(settings()["splits"]["data_start"])


def moment_offsets() -> list[tuple[str, int]]:
    """(label, milliseconds before S), nearest first (plan 2.6)."""
    m = settings()["moments"]
    hours = [(f"{h}h", h * HOUR_MS) for h in m["hours"]]
    return sorted(hours + [(f"{d}d", d * DAY_MS) for d in m["days"]], key=lambda x: x[1])


def moment_hours(moment: str) -> int:
    n, unit = int(moment[:-1]), moment[-1]
    return n if unit == "h" else n * 24


def wallet_hashes(wallets: Iterable[str]) -> pl.DataFrame:
    """wallet, sampled (the 1-in-200 hash sample, plan 2.3: bytes 0 to 3 of the SHA-256 of the
    'T...' text, modulo 200), part (the one split it may serve in) and ring (its place)."""
    buckets = round(1 / settings()["rules"]["hash_rate"])
    names, sampled, parts, ring = [], [], [], []
    for w in wallets:
        d = hashlib.sha256(w.encode("ascii")).digest()
        names.append(w)
        sampled.append(int.from_bytes(d[:4], "big") % buckets == 0)
        parts.append(MODELLED[int.from_bytes(d[4:8], "big") % PARTS])
        ring.append(int.from_bytes(d[8:16], "big"))
    return pl.DataFrame(
        {"wallet": names, "sampled": sampled, "part": parts, "ring": ring},
        schema={"wallet": pl.String, "sampled": pl.Boolean, "part": pl.String, "ring": pl.UInt64},
    )


def draw_start(wallet: str, t_ms: int) -> int:
    """Where the draw for one frozen wallet at one moment starts on the ring."""
    d = hashlib.sha256(f"set_a|{wallet}|{t_ms}".encode("ascii")).digest()
    return int.from_bytes(d[:8], "big")


def frozen_moments(registry: pl.DataFrame, splits: Iterable[str] = MODELLED) -> pl.DataFrame:
    """wallet, s_at, f_at, split, batch_id, moment, t: the eight moments of each later-frozen
    wallet of the given splits. Voted-only wallets are not later-frozen (5.1, L12)."""
    offsets = moment_offsets()
    frozen = registry.filter(
        pl.col("split").is_in(list(splits))
        & pl.col("first_vote_at").is_not_null()
        & pl.col("first_freeze_at").is_not_null()
    )
    return (
        frozen.select(
            "wallet",
            pl.col("first_vote_at").alias("s_at"),
            pl.col("first_freeze_at").alias("f_at"),
            "split",
            "batch_id",
        )
        .join(
            pl.DataFrame(
                {"moment": [m for m, _ in offsets], "offset_ms": [o for _, o in offsets]},
                schema={"moment": pl.String, "offset_ms": pl.Int64},
            ),
            how="cross",
        )
        .with_columns((pl.col("s_at") - pl.duration(milliseconds=pl.col("offset_ms"))).alias("t"))
        .drop("offset_ms")
        .sort("split", "t", "wallet")
    )


def stops(registry: pl.DataFrame) -> pl.DataFrame:
    """wallet, stop: its first public vote or freeze, whichever came first (L4, L12)."""
    return registry.select(
        "wallet", pl.min_horizontal("first_vote_at", "first_freeze_at").alias("stop")
    ).filter(pl.col("stop").is_not_null())


def merge_spans(spans: pl.DataFrame) -> pl.DataFrame:
    """Join the overlapping or touching spans (start, end] of each wallet."""
    if spans.is_empty():
        return spans
    s = spans.sort("wallet", "start").with_columns(
        pl.col("end").cum_max().shift(1).over("wallet").alias("_prev")
    )
    s = s.with_columns(
        (pl.col("_prev").is_null() | (pl.col("start") > pl.col("_prev")))
        .cum_sum()
        .over("wallet")
        .alias("_g")
    )
    return (
        s.group_by("wallet", "_g")
        .agg(pl.col("start").min(), pl.col("end").max())
        .drop("_g")
        .sort("wallet", "start")
    )


def real_from() -> pl.Expr:
    """For each side of a transfer (clean.sides), the moment in milliseconds from which it counts
    as a real transfer of the wallet: its own time, or for a small inbound one the end of its
    planted period (2.4); null if it never does. It counts at t exactly when real_from < t."""
    ts = pl.col("ts").dt.timestamp("ms")
    until = pl.col("planted_until").dt.timestamp("ms")
    small_in = pl.col("inbound") & pl.col("small")
    return (
        pl.when(small_in & until.is_null())
        .then(pl.lit(None, dtype=pl.Int64))
        .when(small_in)
        .then(pl.max_horizontal(ts, until))
        .otherwise(ts)
    )


def pool_spans(sd: pl.DataFrame, stop: pl.DataFrame) -> pl.DataFrame:
    """wallet, start, end (milliseconds): the spans (start, end] of t at which the wallet is in
    the pool. A transfer at ts makes it active for t in (ts, ts + 30 days]; a small inbound one
    only once it no longer counts as planted (2.4); and never at or after the wallet's stop."""
    silent = settings()["rules"]["silent_days"] * DAY_MS
    ts = pl.col("ts").dt.timestamp("ms")
    spans = (
        sd.select("wallet", real_from().alias("start"), (ts + silent).alias("end"))
        .drop_nulls("start")
        .join(
            stop.select("wallet", (pl.col("stop").dt.timestamp("ms") - 1).alias("_stop")),
            on="wallet",
            how="left",
        )
        .with_columns(pl.min_horizontal("end", "_stop").alias("end"))
        .filter(pl.col("end") > pl.col("start"))
        .select("wallet", "start", "end")
    )
    return merge_spans(spans)


class Pool:
    """The pool of one split's part of the hash sample: who is in it at t, how many, and the
    ring draw."""

    def __init__(self, ring: pl.DataFrame, spans: pl.DataFrame, origin: int):
        r = ring.sort("ring").with_row_index("widx")
        self.names: list[str] = r["wallet"].to_list()
        self.ring = r["ring"].to_numpy()
        self.index = {w: i for i, w in enumerate(self.names)}
        s = spans.join(r.select("wallet", "widx"), on="wallet").sort("widx", "start")
        widx = s["widx"].to_numpy().astype(np.int64)
        self.origin = origin
        self.key = (widx << SHIFT) + (s["start"].to_numpy() - origin)
        self.span_wallet = widx
        self.end = s["end"].to_numpy()
        self.starts = np.sort(s["start"].to_numpy())
        self.ends = np.sort(self.end)

    def members(self, cand: np.ndarray, t: int) -> np.ndarray:
        if len(self.key) == 0:
            return np.zeros(len(cand), dtype=bool)
        q = (cand.astype(np.int64) << SHIFT) + (t - self.origin)
        p = np.searchsorted(self.key, q, side="left") - 1
        at = np.clip(p, 0, None)
        return (p >= 0) & (self.span_wallet[at] == cand) & (self.end[at] >= t)

    def size(self, t: int) -> int:
        return int(np.searchsorted(self.starts, t, "left") - np.searchsorted(self.ends, t, "left"))

    def draw(self, t: int, start: int, k: int, leave_out: int = -1) -> np.ndarray:
        n = len(self.names)
        if n == 0 or k <= 0:
            return np.empty(0, dtype=np.int64)
        pos = int(np.searchsorted(self.ring, np.uint64(start), side="left"))
        take = min(n, max(64, 8 * k))
        while True:
            cand = (pos + np.arange(take, dtype=np.int64)) % n
            hit = cand[self.members(cand, t) & (cand != leave_out)]
            if len(hit) >= k or take == n:
                return hit[:k]
            take = min(n, take * 4)


def set_a(
    cases: pl.DataFrame, sd_sample: pl.DataFrame, hashes: pl.DataFrame, stop: pl.DataFrame
) -> pl.DataFrame:
    """Set A for each case (obs_id, wallet, t, split): case_obs_id, wallet, draw, pool_size,
    weight. sd_sample holds the sides of the hash-sample wallets."""
    r = settings()["rules"]
    k, scale = r["set_a_per_frozen"], round(1 / r["hash_rate"]) * PARTS
    origin = data_start_ms()
    spans = pool_spans(sd_sample, stop)
    rows: list[tuple] = []
    for part in MODELLED:
        ring = hashes.filter(pl.col("sampled") & (pl.col("part") == part)).select("wallet", "ring")
        pool = Pool(ring, spans.join(ring.select("wallet"), on="wallet"), origin)
        mine = cases.filter(pl.col("split") == part).select(
            "obs_id", "wallet", pl.col("t").dt.timestamp("ms").alias("t_ms")
        )
        for obs_id, wallet, t in mine.iter_rows():
            leave = pool.index.get(wallet, -1)
            got = pool.draw(t, draw_start(wallet, t), k, leave)
            inside = leave >= 0 and bool(pool.members(np.array([leave]), t)[0])
            size = pool.size(t) - int(inside)
            weight = scale * size / len(got) if len(got) else None
            rows.extend(
                (obs_id, pool.names[i], j, size, weight) for j, i in enumerate(got.tolist())
            )
    return pl.DataFrame(
        rows,
        schema={
            "case_obs_id": pl.Int64,
            "wallet": pl.String,
            "draw": pl.Int64,
            "pool_size": pl.Int64,
            "weight": pl.Float64,
        },
        orient="row",
    )


def observations(registry: pl.DataFrame, transfers: pl.DataFrame) -> pl.DataFrame:
    """Every observation: the later-frozen wallets at their eight moments, then Set A."""
    frozen = (
        frozen_moments(registry)
        .with_row_index("obs_id")
        .with_columns(
            pl.col("obs_id").cast(pl.Int64),
            pl.lit("frozen").alias("group"),
        )
        .with_columns(pl.col("obs_id").alias("case_obs_id"))
    )
    wallets = pl.concat([transfers["src"], transfers["dst"]]).unique().sort()
    hashes = wallet_hashes(wallets.to_list())
    sample = hashes.filter(pl.col("sampled"))["wallet"]
    drawn = set_a(
        frozen.select("obs_id", "wallet", "t", "split"),
        sides(transfers, sample),
        hashes,
        stops(registry),
    )
    a = (
        drawn.join(
            frozen.select(pl.col("obs_id").alias("case_obs_id"), "t", "moment", "split"),
            on="case_obs_id",
        )
        .sort("case_obs_id", "draw")
        .with_row_index("obs_id", offset=frozen.height)
        .with_columns(pl.col("obs_id").cast(pl.Int64), pl.lit("set_a").alias("group"))
    )
    origin = settings()["splits"]["data_start"]
    start = datetime(origin.year, origin.month, origin.day, tzinfo=UTC)
    history = max(settings()["moments"]["windows_days"])
    days = (pl.col("t") - pl.lit(start)).dt.total_milliseconds() / DAY_MS
    a_cols = ["obs_id", "group", "split", "wallet", "t", "moment", "case_obs_id"]
    return (
        pl.concat(
            [
                frozen.select(*a_cols, "s_at", "f_at", "batch_id"),
                a.select(*a_cols, "draw", "pool_size", "weight"),
            ],
            how="diagonal_relaxed",
        )
        .select(list(OBS_SCHEMA))
        .cast(OBS_SCHEMA)
        .with_columns(pl.min_horizontal(pl.lit(float(history)), days).alias("history_days"))
        .with_columns((pl.col("history_days") < history).alias("left_cut"))
        .sort("obs_id")
    )


def history_at(obs: pl.DataFrame, sd: pl.DataFrame) -> pl.DataFrame:
    """obs_id, real_so_far, first_seen: the real transfers of the wallet before t since the data
    start, and the month ('YYYY-MM') of the first of them, null if there is none (2.5)."""
    origin = data_start_ms()
    names = (
        obs.select("wallet")
        .unique()
        .sort("wallet")
        .with_row_index("widx")
        .with_columns(pl.col("widx").cast(pl.Int64))
    )
    s = (
        sd.join(names, on="wallet")
        .select("widx", pl.col("ts").dt.timestamp("ms").alias("ts_ms"), real_from().alias("start"))
        .drop_nulls("start")
        .sort("widx", "start")
        .with_columns(pl.col("ts_ms").cum_min().over("widx").alias("first_ms"))
    )
    key = (s["widx"].to_numpy().astype(np.int64) << SHIFT) + (s["start"].to_numpy() - origin)
    o = obs.select("obs_id", "wallet", pl.col("t").dt.timestamp("ms").alias("t_ms")).join(
        names, on="wallet", maintain_order="left"
    )
    w = o["widx"].to_numpy().astype(np.int64) << SHIFT
    hi = np.searchsorted(key, w + np.maximum(o["t_ms"].to_numpy() - origin, 0), "left")
    count = hi - np.searchsorted(key, w, "left")
    first = s["first_ms"].to_numpy()
    first_ms = first[np.clip(hi - 1, 0, None)] if len(first) else np.zeros(len(hi), np.int64)
    month = pl.from_epoch(pl.Series(first_ms, dtype=pl.Int64), time_unit="ms").dt.strftime("%Y-%m")
    return o.select("obs_id").with_columns(
        pl.Series("real_so_far", count, dtype=pl.Int64),
        pl.when(pl.Series(count > 0)).then(month).alias("first_seen"),
    )


def statuses(obs: pl.DataFrame, clean: pl.DataFrame, guarded: pl.DataFrame) -> pl.DataFrame:
    """Add real_30d, counterparties_90d and status (module notes). obs carries real_so_far
    (history_at); clean holds the clean-version features of the same observations."""
    r = settings()["rules"]
    history = max(settings()["moments"]["windows_days"])
    silent = r["silent_days"]
    counts = clean.select(
        "obs_id",
        (pl.col(f"n_in_{silent}d") + pl.col(f"n_out_{silent}d")).alias("real_30d"),
        pl.col("counterparties_90d"),
    )
    month = pl.col("month").cast(pl.Datetime("us")).dt.replace_time_zone("UTC")
    months = guarded.select("wallet", month.alias("m0"), month.dt.offset_by("1mo").alias("m1"))
    hit = (
        obs.select("obs_id", "wallet", "t")
        .join(months, on="wallet")
        .filter(
            (pl.col("m0") < pl.col("t")) & (pl.col("m1") > pl.col("t") - pl.duration(days=history))
        )
        .select("obs_id")
        .unique()
        .with_columns(pl.lit(True).alias("_guard"))
    )
    busy = (pl.col("counterparties_90d") > r["very_busy_counterparties_90d"]) | (
        pl.col("real_30d") > r["very_busy_transfers_30d"]
    )
    thin = (pl.col("real_so_far") < r["min_real_payments"]) | (pl.col("real_30d") == 0)
    return (
        obs.join(counts, on="obs_id", how="left")
        .with_columns(pl.col("real_so_far", "real_30d", "counterparties_90d").fill_null(0))
        .join(hit, on="obs_id", how="left")
        .with_columns(
            pl.when(pl.col("_guard").fill_null(False))
            .then(pl.lit("output_guard"))
            .when(busy)
            .then(pl.lit("very_busy"))
            .when(thin)
            .then(pl.lit("not_enough_history"))
            .otherwise(pl.lit("scored"))
            .alias("status")
        )
        .drop("_guard")
    )


def warnable(obs: pl.DataFrame) -> pl.DataFrame:
    """wallet, warnable: a later-frozen wallet with at least one real transfer in the data
    before S minus 1 hour. The others are "not warnable" (2.7, coverage ceiling). obs carries
    real_so_far (history_at)."""
    nearest = moment_offsets()[0][0]
    return (
        obs.filter((pl.col("group") == "frozen") & (pl.col("moment") == nearest))
        .select("wallet", (pl.col("real_so_far").fill_null(0) > 0).alias("warnable"))
        .unique("wallet", keep="first")
        .sort("wallet")
    )


def cells(clean: pl.DataFrame, history: pl.DataFrame) -> pl.DataFrame:
    """obs_id, cell: Set B's four coarse bands at t (2.5): three from the clean-version features
    and the first-seen month (history_at). Null when any of the four is missing."""
    values = {
        "days_since_last": pl.col("days_since_last"),
        "real_transfers_180d": pl.col("n_in_180d") + pl.col("n_out_180d"),
        "usdt_180d": pl.col("in_usdt_180d") + pl.col("out_usdt_180d"),
    }
    bands = [
        pl.when(v.is_not_null()).then(
            pl.sum_horizontal([(v >= b).cast(pl.Int8) for b in BANDS[name]]).cast(pl.String)
        )
        for name, v in values.items()
    ]
    return clean.join(history.select("obs_id", "first_seen"), on="obs_id", how="left").select(
        "obs_id", pl.concat_str([*bands, pl.col("first_seen")], separator=".").alias("cell")
    )


def match_set_b(
    obs: pl.DataFrame, per_case: int | None = None, max_days: int = SET_B_MAX_DAYS
) -> pl.DataFrame:
    """case_obs_id, obs_id, gap_hours: Set B. obs needs status and cell. Only scored rows take
    part. Cases go in time order; each takes the nearest unused Set A rows of its split and cell
    within max_days, never its own wallet."""
    per_case = settings()["rules"]["set_b_per_frozen"] if per_case is None else per_case
    t_ms = pl.col("t").dt.timestamp("ms").alias("t_ms")
    scored = obs.filter((pl.col("status") == "scored") & pl.col("cell").is_not_null())
    cand = scored.filter(pl.col("group") == "set_a").select(
        "obs_id", "split", "cell", "wallet", t_ms
    )
    groups: dict[tuple[str, str], tuple[list, list, list, list]] = {}
    for (split, cell), g in cand.group_by(["split", "cell"]):
        g = g.sort("t_ms", "obs_id")
        groups[(split, cell)] = (
            g["t_ms"].to_list(),
            g["obs_id"].to_list(),
            g["wallet"].to_list(),
            [False] * g.height,
        )
    gap = max_days * DAY_MS
    rows: list[tuple[int, int, float]] = []
    cases = (
        scored.filter(pl.col("group") == "frozen")
        .select("obs_id", "split", "cell", "wallet", t_ms)
        .sort("t_ms", "obs_id")
    )
    for obs_id, split, cell, wallet, tm in cases.iter_rows():
        g = groups.get((split, cell))
        if g is None:
            continue
        times, ids, names, used = g
        n = len(times)
        right = bisect.bisect_left(times, tm)
        left = right - 1
        for _ in range(per_case):
            while left >= 0 and (used[left] or names[left] == wallet):
                left -= 1
            while right < n and (used[right] or names[right] == wallet):
                right += 1
            ok_left = left >= 0 and tm - times[left] <= gap
            ok_right = right < n and times[right] - tm <= gap
            if not ok_left and not ok_right:
                break
            if ok_left and (not ok_right or tm - times[left] <= times[right] - tm):
                i, left = left, left - 1
            else:
                i, right = right, right + 1
            used[i] = True
            rows.append((obs_id, ids[i], abs(times[i] - tm) / HOUR_MS))
    return pl.DataFrame(
        rows,
        schema={"case_obs_id": pl.Int64, "obs_id": pl.Int64, "gap_hours": pl.Float64},
        orient="row",
    )
