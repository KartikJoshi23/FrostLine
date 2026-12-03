"""The feature columns and what each one means (plan 3.1, 3.2): the written column definitions
that P5 to P8 build on.

Each feature is computed at time t from the non-zero USDT transfers of the 180 days before t, in
windows of 7, 30, 90 and 180 days, once for each version ("full" and "clean", plan 2.4). The
names end in the window, for example in_usdt_30d.

- writer (plan 3.1, "who can write it"): "owner" for records the wallet signs (non-zero
  outflows), "stranger" for records anyone can send it, "mixed" for both. P7 builds the
  Owner-only version from this.
- balance (plan 3.2): "balance" marks balance-type features (net flow, and pass-through over the
  whole 180 days), and "rebuilds" the inflow and outflow totals, which give net flow together
  (decided on 2 December 2026, progress.md). The second set of every headline leaves out both.
  "pass_through" marks windowed pass-through, which that set keeps only at seven days or more
  before S; without the totals, it cannot give net flow either.

No feature is scaled or fitted here (L9), none comes from a release or destruction (L6), and
none from a list or label (L7). The planted-transfer counts are diagnostics for D3 only and sit
in their own table, never among these columns (3.1).
"""

from __future__ import annotations

from dataclasses import dataclass

from frostline.config import settings
from frostline.controls.sets import moment_hours

WINDOWS: tuple[int, ...] = tuple(settings()["moments"]["windows_days"])
HISTORY = max(WINDOWS)
VERSIONS = ("full", "clean")
GROUPS = (
    "size",
    "tempo",
    "dwell",
    "pass_through",
    "counterparties",
    "life_cycle",
    "round_amounts",
    "local_network",
)


@dataclass(frozen=True)
class Feature:
    group: str
    writer: str
    balance: str | None
    text: str


def _features() -> dict[str, Feature]:
    f: dict[str, Feature] = {}
    for w in WINDOWS:
        x, span = f"_{w}d", f"in the {w} days before t"
        whole = "balance" if w == HISTORY else "pass_through"
        f["in_usdt" + x] = Feature("size", "stranger", "rebuilds", f"USDT received {span}")
        f["out_usdt" + x] = Feature("size", "owner", "rebuilds", f"USDT sent {span}")
        f["median_usdt" + x] = Feature("size", "mixed", None, f"Median transfer in USDT {span}")
        f["max_usdt" + x] = Feature("size", "mixed", None, f"Largest transfer in USDT {span}")
        f["n_in" + x] = Feature("tempo", "stranger", None, f"Transfers received {span}")
        f["n_out" + x] = Feature("tempo", "owner", None, f"Transfers sent {span}")
        f["per_day" + x] = Feature(
            "tempo", "mixed", None, f"Transfers per day {span}, over the days with data"
        )
        f["active_days" + x] = Feature("tempo", "mixed", None, f"Days with a transfer {span}")
        f["max_per_hour" + x] = Feature(
            "tempo", "mixed", None, f"Most transfers in one clock hour {span} (bursts)"
        )
        f["dwell_median_hours" + x] = Feature(
            "dwell",
            "mixed",
            None,
            f"Median hours from the latest earlier inflow to each outflow {span}",
        )
        f["pass_through" + x] = Feature(
            "pass_through", "mixed", whole, f"USDT sent over USDT received {span}"
        )
        f["net_flow_usdt" + x] = Feature(
            "pass_through", "mixed", "balance", f"USDT received minus USDT sent {span}"
        )
        f["senders" + x] = Feature("counterparties", "stranger", None, f"Distinct senders {span}")
        f["receivers" + x] = Feature("counterparties", "owner", None, f"Distinct receivers {span}")
        f["counterparties" + x] = Feature(
            "counterparties", "mixed", None, f"Distinct counterparties {span}"
        )
        f["top_share" + x] = Feature(
            "counterparties",
            "mixed",
            None,
            f"Share of the USDT moved {span} that went to or came from the largest counterparty",
        )
        if w < HISTORY:
            f["new_share" + x] = Feature(
                "counterparties",
                "mixed",
                None,
                f"Share of the counterparties {span} not seen earlier in the 180 days before t",
            )
        f["round_share" + x] = Feature(
            "round_amounts", "mixed", None, f"Share of transfers in whole hundreds of USDT {span}"
        )
        f["frozen_cp_share" + x] = Feature(
            "local_network",
            "mixed",
            None,
            f"Share of the counterparties {span} whose freeze was public by t",
        )
        f["reciprocity" + x] = Feature(
            "local_network", "mixed", None, f"Share of the counterparties {span} paid both ways"
        )
        f["shared_funder_share" + x] = Feature(
            "local_network",
            "stranger",
            None,
            f"Share of the senders {span} known by t to have paid a wallet frozen by t",
        )
    f["days_since_first"] = Feature(
        "life_cycle", "mixed", None, "Days from the earliest transfer in the 180 days before t to t"
    )
    f["days_since_last"] = Feature(
        "life_cycle", "mixed", None, "Days from the last transfer in the 180 days before t to t"
    )
    f["longest_silence_days"] = Feature(
        "tempo", "mixed", None, "Longest gap between transfers in the 180 days before t, in days"
    )
    f["activation_ratio"] = Feature(
        "life_cycle",
        "mixed",
        None,
        "Transfers per day in the 7 days before t over the rate in the 180 days (activation)",
    )
    return f


FEATURES: dict[str, Feature] = _features()


LEFT_OUT = ("balance", "rebuilds")


def feature_columns(balance: bool = True, moment: str | None = None) -> list[str]:
    """The columns of one model (plan 3.2, L13). With balance: every feature. Without: no
    balance-type feature and no inflow or outflow total, and windowed pass-through only at seven
    days or more before S. With no moment given, windowed pass-through is left out too."""
    early = moment is not None and moment_hours(moment) >= 7 * 24
    return [
        name
        for name, f in FEATURES.items()
        if balance or not (f.balance in LEFT_OUT or (f.balance == "pass_through" and not early))
    ]
