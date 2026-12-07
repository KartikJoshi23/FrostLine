"""P13: the report's figures (plan 8.1, matplotlib for "report figures"; 9.1, reports/).

Each figure is drawn from the same report as one table in reports/tables.md, which is its table
view, and is drawn only once that report exists. One palette for all: the first three categorical
slots of a palette checked with a data-viz validator (colour-vision deficiency, normal vision and
contrast on white; the two lighter slots fall below 3:1, so every line also carries a direct label
and every figure has its table), and one blue ramp for AUROC in the type grid. Marks are thin,
grids are solid hairlines, text is never in a series colour, and every figure carries the standard
sentence at its foot (plan 10.2). Before any figure is written, every text in it is checked for
banned words (10.2) and full addresses (10.1, rule 4). The files carry no timestamp or software
stamp, so a rerun gives the same bytes.
"""

from __future__ import annotations

import io
import textwrap
from collections.abc import Callable
from typing import Any

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.figure import Figure
from matplotlib.text import Text
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from frostline.qa.never_frozen import ADDRESS
from frostline.qa.wording import banned_words

STANDARD = (
    "A freeze is an issuer decision. This score measures resemblance to wallets frozen in the "
    "past. It is not evidence of wrongdoing."
)
SERIES = ("#257de0", "#f47230", "#00b894")  # categorical slots 1 to 3, validated on white
RAMP = ("#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e")  # blue
LOWER, UPPER = "#1757ac", "#6aabf1"  # the two shades of a range (blue 600 and 300)
INK, INK2, GRID, AXIS, EMPTY = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#efefef"
SIZE = (7.5, 4.3)
DPI = 200
MOMENTS = ("90d", "60d", "30d", "14d", "7d", "3d", "1d", "1h")
LABEL = {
    "90d": "90 days",
    "60d": "60 days",
    "30d": "30 days",
    "14d": "14 days",
    "7d": "7 days",
    "3d": "3 days",
    "1d": "1 day",
    "1h": "1 hour",
}
VIEWS = ("100", "500", "1000")
VERSIONS = ("Full", "Clean", "Owner-only")
BUDGETS = ("fees only", "10 USDT", "100 USDT", "1,000 USDT", "10,000 USDT")
STEPS = (
    "2_on_our_pull",
    "3_cut_at_the_vote",
    "4_cleaning",
    "5a_set_a",
    "5b_set_b",
    "6_batch_cap",
    "7a_seven_days",
    "7b_thirty_days",
)


def _wrap(text: Any, width: int) -> str:
    return textwrap.fill(str(text), width)


def _n(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _frame(title: str, subtitle: str = "") -> tuple[Figure, Any]:
    fig = Figure(figsize=SIZE, dpi=DPI, facecolor="#ffffff")
    ax = fig.add_axes((0.09, 0.2, 0.78, 0.62))
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=INK2, labelsize=8.5, length=0, pad=5)
    ax.grid(True, axis="y", color=GRID, linewidth=0.8, linestyle="-")
    ax.set_axisbelow(True)
    fig.text(0.09, 0.93, title, fontsize=12, color=INK, ha="left", va="bottom")
    if subtitle:
        fig.text(0.09, 0.875, subtitle, fontsize=8.5, color=INK2, ha="left", va="bottom")
    fig.text(0.09, 0.025, STANDARD, fontsize=7, color=INK2, ha="left", va="bottom")
    return fig, ax


def _legend(ax: Any, **kw: Any) -> None:
    leg = ax.legend(frameon=False, fontsize=8.5, labelcolor=INK2, **kw)
    for text in leg.get_texts():
        text.set_color(INK2)


LABELLED = (0.09, 0.2, 0.64, 0.62)  # axes that leave room on the right for end labels


def _end_labels(ax: Any, ends: list[tuple[float, float, str]], span: float) -> None:
    """A direct label at each line's end, in ink; none at all when two ends would collide (the
    legend carries identity then, as it always does)."""
    ys = sorted(y for _, y, _ in ends)
    if any(b - a < 0.06 * span for a, b in zip(ys, ys[1:], strict=False)):
        return
    for x, y, label in ends:
        ax.annotate(label, (x, y), xytext=(6, 0), textcoords="offset points", va="center",
                    fontsize=8.5, color=INK)  # fmt: skip


def _line(ax: Any, x: list[float], y: list[float], colour: str, label: str) -> None:
    ax.plot(x, y, color=colour, linewidth=1.6, solid_capstyle="round", solid_joinstyle="round",
            marker="o", markersize=6, markerfacecolor=colour, markeredgecolor="#ffffff",
            markeredgewidth=1.2, label=label, zorder=3)  # fmt: skip


def lead_times(test: dict | None) -> Figure | None:
    """Table 5: AUROC against Set B at the eight moments, three methods, 95% bands."""
    if not test:
        return None
    real, chk = test.get("check_1_real_by_moment") or {}, test.get("rq2_checklist_by_moment") or {}
    series = (
        ("Our model", lambda m: (real.get(m) or {}).get("auroc")),
        ("Strongest single number", lambda m: (real.get(m) or {}).get("auroc_single_number")),
        ("Checklist", lambda m: (chk.get(m) or {}).get("auroc")),
    )
    fig, ax = _frame(
        "How early: AUROC against Set B before the public vote",
        "Each later-frozen wallet against its look-alikes; 95% intervals from resampling freeze "
        "batches; 0.5 is chance",
    )
    ax.set_position(LABELLED)
    drawn, ends = False, []
    for (name, pick), colour in zip(series, SERIES, strict=True):
        pts = [(i, pick(m)) for i, m in enumerate(MOMENTS) if isinstance(pick(m), dict)]
        pts = [(i, v) for i, v in pts if _n(v.get("value"))]
        if not pts:
            continue
        xs, vals = [i for i, _ in pts], [v for _, v in pts]
        if all(_n(v.get("low")) and _n(v.get("high")) for v in vals):
            ax.fill_between(xs, [v["low"] for v in vals], [v["high"] for v in vals],
                            color=colour, alpha=0.1, linewidth=0)  # fmt: skip
        _line(ax, xs, [v["value"] for v in vals], colour, name)
        ends.append((xs[-1], vals[-1]["value"], name))
        drawn = True
    if not drawn:
        return None
    ax.set_xticks(range(len(MOMENTS)), [LABEL[m] for m in MOMENTS])
    ax.set_xlim(-0.3, len(MOMENTS) - 0.3)
    ax.set_ylim(0.5, 1.0)
    ax.set_ylabel("AUROC", color=INK2, fontsize=8.5)
    ax.set_xlabel("time before the public vote", color=INK2, fontsize=8.5)
    _end_labels(ax, ends, 0.5)
    _legend(ax, loc="best")
    return fig


def honest_count(test: dict | None) -> Figure | None:
    """Table 6: right and early warnings per 1,000 at each line, with 95% bands."""
    views = [(v, ((test or {}).get("honest_count") or {}).get(v)) for v in VIEWS]
    views = [(v, d) for v, d in views if isinstance(d, dict) and isinstance(d.get("right"), dict)]
    if not views:
        return None
    fig, ax = _frame(
        "Right and early warnings per 1,000, at each line",
        "Lines set on the Tune months; 95% intervals; wrong is 1,000 minus right (Table 6)",
    )
    unit = (len(views) + 0.2) / (0.78 * SIZE[0] * DPI)  # data units per pixel of the axes
    width, gap = 40 * unit, 4 * unit
    for k, (key, name, colour) in enumerate(
        (("right", "Right", SERIES[0]), ("early", "Early", SERIES[1]))
    ):
        for i, (_, d) in enumerate(views):
            v = d.get(key)
            if not isinstance(v, dict) or not _n(v.get("value")):
                continue
            x = i + (k - 0.5) * (width + gap)
            ax.bar(x, v["value"], width, color=colour, linewidth=0, label=name if i == 0 else None,
                   zorder=3)  # fmt: skip
            if _n(v.get("low")) and _n(v.get("high")):
                ax.errorbar(x, v["value"], yerr=[[v["value"] - v["low"]], [v["high"] - v["value"]]],
                            color=INK2, linewidth=1, capsize=3, zorder=4)  # fmt: skip
            top = v["high"] if _n(v.get("high")) else v["value"]
            ax.annotate(f"{v['value']:,.0f}", (x, top), xytext=(0, 4), textcoords="offset points",
                        ha="center", fontsize=8, color=INK)  # fmt: skip
    ax.set_xticks(range(len(views)), [f"line for {int(v):,} a month" for v, _ in views])
    ax.set_xlim(-0.6, len(views) - 0.4)
    ax.set_ylim(bottom=0)
    ax.set_ylabel("per 1,000 warnings", color=INK2, fontsize=8.5)
    _legend(ax, loc="best")
    return fig


def waterfall(report: dict | None) -> Figure | None:
    """Table 2: AUROC at each step of the waterfall, in turn and alone."""
    if not report:
        return None
    cum, alone = report.get("cumulative") or {}, report.get("alone") or {}
    fig, ax = _frame(
        "The AUC waterfall: AUROC as each change is made",
        "Step names in Table 2; each step is also taken alone, because order matters",
    )
    drawn = False
    for name, frame, colour, line in (
        ("Steps taken in turn", cum, SERIES[0], True),
        ("This step alone", alone, SERIES[1], False),
    ):
        pts = [(i, (frame.get(k) or {}).get("auroc")) for i, k in enumerate(STEPS)]
        pts = [(i, v) for i, v in pts if _n(v)]
        if not pts:
            continue
        xs, ys = [i for i, _ in pts], [v for _, v in pts]
        if line:
            _line(ax, xs, ys, colour, name)
        else:
            ax.plot(xs, ys, linestyle="none", marker="D", markersize=6, color=colour,
                    markeredgecolor="#ffffff", markeredgewidth=1.2, label=name,
                    zorder=4)  # fmt: skip
        drawn = True
    if not drawn:
        return None
    ax.set_xticks(range(len(STEPS)), [k.split("_", 1)[0] for k in STEPS])
    ax.set_xlabel("step (plan 6.1)", color=INK2, fontsize=8.5)
    ax.set_ylabel("AUROC", color=INK2, fontsize=8.5)
    ax.set_ylim(0.5, 1.0)
    _legend(ax, loc="best")
    return fig


def type_grid(p6: dict | None) -> Figure | None:
    """Table 10: AUROC learning on one origin and testing on another (Test months)."""
    section = ((p6 or {}).get("grid_test") or {}).get("origin") or {}
    grid = section.get("grid")
    if not grid:
        return None
    types = sorted(k for k in grid if k != "all") + (["all"] if "all" in grid else [])
    moment = section.get("moment")  # as P6's report names it
    at = f"at {LABEL[moment]} " if isinstance(moment, str) and moment in LABEL else ""
    fig, ax = _frame(
        "Learn on one freeze origin, test on another",
        f"AUROC {at}against Set A, weighted to the network's mix; Test months; darker is higher",
    )
    ax.grid(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_visible(False)
    cmap = LinearSegmentedColormap.from_list("blue", RAMP)
    for r, a in enumerate(types):
        test = grid[a].get("test") or {}
        for c, b in enumerate(types):
            v = test.get(b)
            share = min(max(((v if _n(v) else 0.5) - 0.5) / 0.5, 0.0), 1.0)
            face = cmap(share) if _n(v) else EMPTY
            ax.add_patch(_cell(c, r, face))
            luminance = sum(
                w * x for w, x in zip((0.2126, 0.7152, 0.0722), to_rgb(face), strict=True)
            )
            ink = "#ffffff" if luminance < 0.45 else INK
            ax.text(c, r, f"{v:.2f}" if _n(v) else "–", ha="center", va="center", fontsize=9,
                    color=ink)  # fmt: skip
    ax.set_position((0.25, 0.24, 0.62, 0.56))
    ax.set_xlim(-0.5, len(types) - 0.5)
    ax.set_ylim(len(types) - 0.5, -0.5)
    ax.set_xticks(range(len(types)), [_wrap(t, 14) for t in types])
    ax.set_yticks(range(len(types)), [_wrap(t, 22) for t in types])
    ax.set_xlabel("tested on", color=INK2, fontsize=8.5)
    ax.set_ylabel("learned on", color=INK2, fontsize=8.5)
    return fig


def _cell(c: int, r: int, face: Any) -> Any:
    from matplotlib.patches import Rectangle

    return Rectangle((c - 0.48, r - 0.48), 0.96, 0.96, facecolor=face, edgecolor="none")


def cost_to_frame(p7: dict | None) -> Figure | None:
    """Table 11: the share of comparison wallets pushed over the line, by budget."""
    r = (p7 or {}).get("cost_to_frame_test")
    if not r:
        return None
    shares = r.get("framed_share") or {}
    fig, ax = _frame(
        "Can it be tricked? Comparison wallets pushed over the line, by budget",
        "Simulated offline, by any family of planted payments; nothing is sent on-chain",
    )
    ax.set_position(LABELLED)
    ends, drawn = [], False
    for v, colour in zip(VERSIONS, SERIES, strict=True):
        family = (shares.get(v) or {}).get("any family") or {}
        pts = [(i, family.get(b)) for i, b in enumerate(BUDGETS)]
        pts = [(i, 100 * x) for i, x in pts if _n(x)]
        if not pts:
            continue
        _line(ax, [i for i, _ in pts], [y for _, y in pts], colour, v)
        ends.append((pts[-1][0], pts[-1][1], v))
        drawn = True
    if not drawn:
        return None
    ax.set_xticks(range(len(BUDGETS)), list(BUDGETS))
    ax.set_xlim(-0.3, len(BUDGETS) - 0.2)
    ax.set_ylim(0, 100)
    ax.set_ylabel("share pushed over the line (%)", color=INK2, fontsize=8.5)
    ax.set_xlabel("budget spent on planted payments", color=INK2, fontsize=8.5)
    _end_labels(ax, ends, 100)
    _legend(ax, loc="best")
    return fig


def red_flags(p8: dict | None) -> Figure | None:
    """Table 12: each red flag's odds ratio, later-frozen wallets against Set B, 95% intervals."""
    red = (((p8 or {}).get("test") or {}).get("red_flags")) or {}
    flags = dict(red.get("flags") or {})
    for code, f in ((red.get("service_flags") or {}).get("flags") or {}).items():
        flags[f"{code}, service labels (list F)"] = f  # one not testable has no odds ratio
    rows = [(k, f) for k, f in flags.items() if _n(f.get("odds_ratio")) and f["odds_ratio"] > 0]
    if not rows:
        return None
    rows.sort(key=lambda kv: kv[1]["odds_ratio"])
    fig, ax = _frame(
        "Red flags: odds ratio, later-frozen wallets against Set B",
        "95% intervals from resampling freeze batches; 1 means no difference; log scale",
    )
    ax.grid(True, axis="x", color=GRID, linewidth=0.8)
    ax.grid(False, axis="y")
    ax.set_xscale("log")
    ax.axvline(1.0, color=AXIS, linewidth=1)
    for i, (_, f) in enumerate(rows):
        lo, hi = (f.get("odds_ratio_95") or [None, None])[:2]
        if _n(lo) and _n(hi) and lo > 0:
            ax.plot([lo, hi], [i, i], color=SERIES[0], linewidth=1.6, solid_capstyle="round")
        ax.plot(f["odds_ratio"], i, marker="o", markersize=6, color=SERIES[0],
                markeredgecolor="#ffffff", markeredgewidth=1.2, zorder=3)  # fmt: skip
    ax.set_yticks(range(len(rows)), [_wrap(k, 30) for k, _ in rows])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ends = [f["odds_ratio"] for _, f in rows] + [
        x for _, f in rows for x in (f.get("odds_ratio_95") or []) if _n(x) and x > 0
    ]
    low, high = min([*ends, 1.0]) / 1.3, max([*ends, 1.0]) * 1.3
    ax.set_xlim(low, high)
    steps = (1 / 16, 1 / 8, 1 / 4, 1 / 2, 1, 2, 4, 8, 16, 32, 64)
    ax.xaxis.set_major_locator(FixedLocator([t for t in steps if low <= t <= high]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel("odds ratio", color=INK2, fontsize=8.5)
    ax.set_position((0.3, 0.2, 0.6, 0.62))
    return fig


def _ranges(
    title: str,
    subtitle: str,
    rows: list[tuple[str, Any, Any]],
    xlabel: str,
    bounds: tuple[str, str] = ("lower bound", "upper bound"),
) -> Figure | None:
    rows = [(name, lo, hi) for name, lo, hi in rows if _n(lo) and _n(hi)]
    if not rows:
        return None
    fig, ax = _frame(title, subtitle)
    ax.grid(True, axis="x", color=GRID, linewidth=0.8)
    ax.grid(False, axis="y")
    for i, (_, lo, hi) in enumerate(rows):
        ax.plot(
            [100 * lo, 100 * hi], [i, i], color=UPPER, linewidth=3, solid_capstyle="round", zorder=2
        )
        ax.plot(100 * lo, i, marker="o", markersize=7, color=LOWER, markeredgecolor="#ffffff",
                markeredgewidth=1.2, linestyle="none", zorder=3,
                label=bounds[0] if i == 0 else None)  # fmt: skip
        ax.plot(100 * hi, i, marker="o", markersize=7, color=UPPER, markeredgecolor="#ffffff",
                markeredgewidth=1.2, linestyle="none", zorder=3,
                label=bounds[1] if i == 0 else None)  # fmt: skip
        # The lower bound's label ends at its dot and the upper's starts at its own, so close
        # bounds never print over each other; one decimal, as in the tables.
        for x, dx, ha in ((lo, -3, "right"), (hi, 3, "left")):
            ax.annotate(f"{100 * x:.1f}%", (100 * x, i), xytext=(dx, 8),
                        textcoords="offset points", ha=ha, fontsize=8, color=INK)  # fmt: skip
    ax.set_yticks(range(len(rows)), [_wrap(name, 22) for name, _, _ in rows])
    ax.set_ylim(len(rows) - 0.3, -0.7)  # the first row at the top
    ax.set_xlim(0, 100)
    ax.set_xlabel(xlabel, color=INK2, fontsize=8.5)
    _legend(ax, loc="best")
    ax.set_position((0.22, 0.2, 0.68, 0.62))
    return fig


def rq4_range(p6: dict | None) -> Figure | None:
    """Table 9: the share of freezes matched to dated public lists, as a range."""
    r = (((p6 or {}).get("types") or {}).get("list_range")) or {}
    rows = [
        (label, (r.get(key) or {}).get("lower_share"), (r.get(key) or {}).get("upper_share"))
        for key, label in (("ever_frozen", "Ever frozen"), ("still_frozen", "Still frozen"))
    ]
    return _ranges(
        "Freezes matched to dated public lists, as a range",
        "Share of frozen wallets on a public list; the counts are in Table 9",
        rows,
        "share of frozen wallets (%)",
        ("lower: dated no later than two days after", "upper: on any of the four lists"),
    )


def offramp(p8: dict | None) -> Figure | None:
    """Table 13: where USDT sent out before the vote appears to go, as a range, by value."""
    r = ((p8 or {}).get("test")) or {}
    parts = (("all", "All"), ("ten_largest", "The ten largest"), ("the_rest", "The rest"))
    rows = [
        (label, ((r.get(key) or {}).get("by_value") or {}).get("lower"),
         ((r.get(key) or {}).get("by_value") or {}).get("upper"))
        for key, label in parts
    ]  # fmt: skip
    return _ranges(
        "Where USDT sent out before the vote appears to go",
        "Share that appears to reach a service labelled as an exchange; the counts are in Table 13",
        rows,
        "share of the USDT sent out (%)",
        ("lower: named in list F", "upper: adds deposit-like wallets"),
    )


# Figure name -> (the table it belongs to, the report it reads, how it is drawn).
FIGURES: dict[str, tuple[int, str, Callable[[Any], Figure | None]]] = {
    "waterfall": (2, "reports/p5_waterfall.json", waterfall),
    "lead_times": (5, "reports/p5_test.json", lead_times),
    "honest_count": (6, "reports/p5_test.json", honest_count),
    "rq4_range": (9, "reports/p6_freeze_types.json", rq4_range),
    "type_grid": (10, "reports/p6_freeze_types.json", type_grid),
    "cost_to_frame": (11, "reports/p7_cost_to_frame.json", cost_to_frame),
    "red_flags": (12, "reports/p8_networks.json", red_flags),
    "offramp": (13, "reports/p8_offramp.json", offramp),
}


def check(fig: Figure, what: str) -> None:
    """Every text in the figure, through the wording and never-frozen checks."""
    text = "\n".join(t.get_text() for t in fig.findobj(Text))
    words = banned_words(text)
    if words:
        raise ValueError(f"{what}: banned words {words} (plan 10.2); nothing written")
    if ADDRESS.search(text):
        raise ValueError(f"{what}: a full address (plan 10.1, rule 4); nothing written")
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    renderer = canvas.get_renderer()
    width, height = fig.bbox.width, fig.bbox.height
    for t in fig.findobj(Text):
        if not t.get_visible() or not t.get_text().strip():
            continue
        box = t.get_window_extent(renderer)
        if box.x0 < -1 or box.y0 < -1 or box.x1 > width + 1 or box.y1 > height + 1:
            raise ValueError(f"{what}: the text {t.get_text()[:40]!r} runs off the figure")


def render(fig: Figure) -> bytes:
    """PNG bytes with no software stamp or time in them, so the same figure gives the same file."""
    out = io.BytesIO()
    fig.savefig(out, format="png", dpi=DPI, facecolor="#ffffff", metadata={"Software": None})
    return out.getvalue()


def draw(read: Callable[[str], Any]) -> dict[str, tuple[int, bytes]]:
    """Each figure whose report exists, checked and rendered: name -> (table number, PNG)."""
    out = {}
    for name, (table, source, build) in FIGURES.items():
        fig = build(read(source))
        if fig is None:
            continue
        check(fig, f"figure {name}")
        out[name] = (table, render(fig))
    return out
