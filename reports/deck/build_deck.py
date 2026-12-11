"""FrostLine's deck (list GS, items GS15 and GS16): the PDF source for NotebookLM, and a sample
deck in which every slide is one picture.

    uv run --all-extras python reports/deck/build_deck.py [--browser PATH] [--only pdf|slides]

- GS15: draws the source's flowcharts and charts (figures/*.svg), turns
  FrostLine-Presentation-Source.md into HTML, and prints it to FrostLine-Presentation-Source.pdf
  with a headless Edge or Chrome.
- GS16: writes each slide as one HTML page (slides/s01.html to s14.html), saves it as a
  1920x1080 picture with the same browser (out/, not in git), and puts the 14 pictures into
  FrostLine-Final-Deck-sample.pptx at the repository's root (not in git), with each slide's
  "Say" from the source in its speaker notes. No transitions or animations.

Only free tools: the standard library writes the .pptx (Office Open XML); Python-Markdown and
Pillow are pinned in uv.lock; the browser is the one on the laptop. Every number on the slides is
the source's, and the source gives the file in `main` each comes from.
"""

from __future__ import annotations

import argparse
import html
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import markdown
from PIL import Image, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SOURCE = HERE / "FrostLine-Presentation-Source.md"
PDF = HERE / "FrostLine-Presentation-Source.pdf"
FIGURES = HERE / "figures"
SLIDES = HERE / "slides"
OUT = HERE / "out"
PPTX = ROOT / "FrostLine-Final-Deck-sample.pptx"
W, H = 1920, 1080

BROWSERS = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)

# The theme of reports/deck/notebooklm-prompt.md: midnight navy, ice blue and cyan, frost white,
# soft slate, and amber only for freezes and warnings.
NAVY, INK = "#040a17", "#0b1a33"
ICE, CYAN, FROST, SLATE, AMBER = "#8fdcff", "#38d6f5", "#eef6ff", "#9db0c8", "#f5b54a"
# The same roles on white paper, for the PDF's figures.
PAPER = {
    "box": "#eef7fc",
    "edge": "#2f8fbf",
    "num": "#0d2a4a",
    "title": "#0d2a4a",
    "text": "#3c5470",
    "arrow": "#2f8fbf",
    "amber": "#c77d0a",
    "dim": "#c9d6e3",
}
FONT = "'Segoe UI', 'Segoe UI Variable Display', 'Helvetica Neue', Arial, sans-serif"
SENTENCE = (
    "A freeze is an issuer decision. This score measures resemblance to wallets frozen "
    "in the past. It is not evidence of wrongdoing."
)


# --- text measured with the real font, so that SVG text wraps inside its box ----------------


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | None:
    names = ("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return None


def width(text: str, size: int, bold: bool = False) -> float:
    font = _font(size, bold)
    return font.getlength(text) if font else len(text) * size * (0.6 if bold else 0.55)


def wrap(text: str, size: int, room: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    for part in text.split("\n"):
        line = ""
        for word in part.split():
            trial = f"{line} {word}".strip()
            if line and width(trial, size, bold) > room:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return lines


def esc(text: str) -> str:
    return html.escape(text, quote=True)


# --- the flowcharts, in the order of the source; each step a title and a short detail ---------


@dataclass(frozen=True)
class Step:
    title: str
    detail: str
    icon: str = ""
    state: str = ""  # for the status timeline: done, running or left


SOLUTION = [
    Step("Public data", "Freezes, votes and USDT transfers", "data"),
    Step("Registry and cleaning", "Freeze registry; planted records removed", "registry"),
    Step("Fair comparison", "87 features, one hour before the vote", "compare"),
    Step("Learn, Tune, lock", "Rules locked before any Test score", "lock"),
    Step("Test once", "The Test months scored once", "target"),
    Step("Sealed daily list", "One warning list a day", "seal"),
    Step("Checked later", "Each warning judged after 30 days", "clock"),
]
SEALING = [
    Step("Screen", "3,000 wallets that moved the most USDT in 7 days", "filter"),
    Step("Score", "The locked model", "target"),
    Step("Salt", "A random salt for each listed wallet", "salt"),
    Step("Merkle root", "All entries hashed into one root", "tree"),
    Step("Stamp", "Root published and stamped on Bitcoin", "chain"),
    Step("Reveal", "An entry only if Tether freezes the wallet", "eye"),
]
ARCHITECTURE = [
    Step(
        "Public sources", "TronGrid\nBigQuery\nSanctions lists, court labels\nThe benchmark", "data"
    ),
    Step(
        "Ingest and store",
        "Daily quota guard\nByte cap on every query\nAppend-only raw files\nSHA-256 fingerprints",
        "shield",
    ),
    Step("Pipeline", "Dagster: 20 steps\n24 blocking checks\nPolars\n87 features", "flow"),
    Step("Models", "LightGBM\nscikit-learn\nPyTorch\nMLflow", "model"),
    Step("Lock and lists", "Analysis lock\nDaily list job\nMerkle seal\nOpenTimestamps", "lock"),
    Step(
        "Serve and show",
        "Read-only FastAPI\nLive service\nDashboard: six pages\nThree AI agents, a person approves",
        "screen",
    ),
]
TIMELINE = [
    Step("Learn", "1 Jul 2024 to\n30 Sep 2025", "model"),
    Step("Tune", "1 Oct to\n31 Dec 2025", "tune"),
    Step("Analysis lock", "5 Dec 2026\nBitcoin block 978,902", "lock"),
    Step("Test", "1 Jan to 31 Oct 2026\nscored once", "target"),
    Step("Held-out days", "1 Nov to 4 Dec 2026\nscored once", "eye"),
    Step("Live lists", "From 5 Dec 2026", "seal"),
]
STATUS = [
    Step("Registry, benchmark", "1 and 2 December", "registry", "done"),
    Step("Lock and Test", "5 December", "lock", "done"),
    Step("Networks, off-ramps, held-out, rerun", "10 December", "target", "done"),
    Step("Dashboard", "Six pages, 11 December", "screen", "done"),
    Step("Daily lists", "One a day, to 14 December", "seal", "running"),
    Step(
        "Still to do",
        "Last checks 13 and 14 Dec\nThis talk 15 Dec\nFinal report\nLists judged after 30 days",
        "clock",
        "left",
    ),
]

# --- small line icons, 48 by 48, drawn in the current colour -------------------------------------

ICONS = {
    "data": '<ellipse cx="24" cy="11" rx="15" ry="5"/><path d="M9 11v26c0 3 7 5 15 5s15-2 '
    '15-5V11"/><path d="M9 24c0 3 7 5 15 5s15-2 15-5"/>',
    "registry": '<rect x="10" y="6" width="28" height="36" rx="3"/><path d="M16 16h16M16 24h16M16 '
    '32h9"/><path d="M28 33l3 3 6-7"/>',
    "compare": '<path d="M8 40V18M20 40V8M32 40V22M44 40V14"/><path d="M4 42h42"/>',
    "lock": '<rect x="10" y="21" width="28" height="21" rx="3"/><path d="M16 21v-6a8 8 0 0 1 16 '
    '0v6"/><circle cx="24" cy="31" r="2.5"/>',
    "target": '<circle cx="24" cy="24" r="17"/><circle cx="24" cy="24" r="10"/><circle cx="24" '
    'cy="24" r="3"/>',
    "seal": '<path d="M24 4l17 10v20L24 44 7 34V14z"/><path d="M16 24l6 6 10-12"/>',
    "clock": '<circle cx="24" cy="24" r="18"/><path d="M24 13v11l8 5"/>',
    "filter": '<path d="M6 8h36L28 26v14l-8 4V26z"/>',
    "salt": '<circle cx="14" cy="16" r="3"/><circle cx="30" cy="12" r="3"/><circle cx="22" cy="28" '
    'r="3"/><circle cx="36" cy="30" r="3"/><circle cx="12" cy="36" r="3"/>',
    "tree": '<circle cx="24" cy="8" r="4"/><circle cx="12" cy="24" r="4"/><circle cx="36" cy="24" '
    'r="4"/><circle cx="6" cy="40" r="3"/><circle cx="18" cy="40" r="3"/><circle cx="30" '
    'cy="40" r="3"/><circle cx="42" cy="40" r="3"/><path d="M21 11l-6 10M27 11l6 10M10 '
    '28l-3 9M14 28l3 9M34 28l-3 9M38 28l3 9"/>',
    "chain": '<rect x="3" y="16" width="14" height="14" rx="3"/><rect x="31" y="16" width="14" '
    'height="14" rx="3"/><rect x="17" y="16" width="14" height="14" rx="3"/>',
    "eye": '<path d="M3 24s8-13 21-13 21 13 21 13-8 13-21 13S3 24 3 24z"/><circle cx="24" cy="24" '
    'r="6"/>',
    "shield": '<path d="M24 4l16 6v12c0 11-7 18-16 22C15 40 8 33 8 22V10z"/><path d="M17 24l5 5 '
    '9-10"/>',
    "flow": '<rect x="4" y="18" width="11" height="11" rx="2"/><rect x="19" y="18" width="11" '
    'height="11" rx="2"/><rect x="34" y="18" width="11" height="11" rx="2"/><path d="M15 '
    '23h4M30 23h4"/>',
    "model": '<circle cx="10" cy="12" r="4"/><circle cx="10" cy="36" r="4"/><circle cx="38" '
    'cy="24" r="4"/><circle cx="24" cy="24" r="4"/><path d="M14 13l7 9M14 35l7-9M28 '
    '24h6"/>',
    "screen": '<rect x="4" y="7" width="40" height="27" rx="3"/><path d="M17 42h14M24 34v8"/><path '
    'd="M10 26l7-7 6 5 9-9"/>',
    "tune": '<path d="M10 6v36M24 6v36M38 6v36"/><circle cx="10" cy="30" r="4"/><circle cx="24" '
    'cy="15" r="4"/><circle cx="38" cy="26" r="4"/>',
    "flag": '<path d="M10 44V5"/><path d="M10 7h26l-6 8 6 8H10"/>',
    "route": '<circle cx="10" cy="38" r="4"/><circle cx="38" cy="10" r="4"/><path d="M13 35c10-10 '
    '4-20 16-22"/>',
    "scale": '<path d="M24 6v36M12 42h24M8 14h32"/><path d="M8 14l-5 12h10zM40 14l-5 12h10z"/>',
    "people": '<circle cx="17" cy="16" r="6"/><circle cx="33" cy="18" r="5"/><path d="M5 40c1-8 '
    '6-12 12-12s11 4 12 12M28 32c2-4 4-5 6-5 5 0 8 4 9 11"/>',
    "check": '<path d="M10 25l9 9 19-20"/>',
    "cross": '<path d="M13 13l22 22M35 13L13 35"/>',
}


def icon(name: str, size: int, colour: str, stroke: float = 2.6) -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 48 48" fill="none" stroke="{colour}" '
        f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">'
        f"{ICONS[name]}</svg>"
    )


# --- GS15's figures: SVG on white paper, rows of at most four boxes ------------------------------


def svg_flow(
    steps: list[Step], per_row: int = 4, room: int = 1200, title_size: int = 23, text_size: int = 19
) -> str:
    gap, pad, arrow, head = 34, 18, 34, 44
    n_rows = (len(steps) + per_row - 1) // per_row
    box_w = (room - (per_row - 1) * gap) / per_row
    inner = box_w - 2 * pad
    bodies = [
        (wrap(s.title, title_size, inner, bold=True), wrap(s.detail, text_size, inner))
        for s in steps
    ]

    def tall(t: list[str], d: list[str]) -> float:
        return pad + head + len(t) * (title_size + 6) + 8 + len(d) * (text_size + 6) + pad

    row_h = [max(tall(*b) for b in bodies[r * per_row : (r + 1) * per_row]) for r in range(n_rows)]
    total_h = sum(row_h) + (n_rows - 1) * (arrow + 26) + 4
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {room} {total_h:.0f}" '
        f'font-family="{FONT}">',
        '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        f'markerHeight="7" orient="auto"><path d="M0 0L10 5 0 10z" fill="{PAPER["arrow"]}"/>'
        "</marker></defs>",
    ]
    y = 2.0
    for r in range(n_rows):
        chunk = list(enumerate(steps))[r * per_row : (r + 1) * per_row]
        for col, (i, s) in enumerate(chunk):
            x = col * (box_w + gap)
            t_lines, d_lines = bodies[i]
            fill = {"running": "#e6fbff", "left": "#f7f9fb"}.get(s.state, PAPER["box"])
            dash = ' stroke-dasharray="7 6"' if s.state == "left" else ""
            out.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{box_w:.1f}" height="{row_h[r]:.1f}" '
                f'rx="16" fill="{fill}" stroke="{PAPER["edge"]}" stroke-width="2"{dash}/>'
            )
            out.append(
                f'<circle cx="{x + pad + 16:.1f}" cy="{y + pad + 16:.1f}" r="16" '
                f'fill="{PAPER["num"]}"/><text x="{x + pad + 16:.1f}" y="{y + pad + 22:.1f}" '
                f'font-size="17" font-weight="700" fill="#fff" text-anchor="middle">{i + 1}'
                "</text>"
            )
            if s.state:
                word = {"done": "DONE", "running": "RUNNING", "left": "LEFT"}[s.state]
                out.append(
                    f'<text x="{x + pad + 42:.1f}" y="{y + pad + 22:.1f}" font-size="15" '
                    f'font-weight="700" letter-spacing="2" fill="{PAPER["edge"]}">{word}</text>'
                )
            if s.icon:
                out.append(
                    f'<g transform="translate({x + box_w - pad - 34:.1f} {y + pad - 2:.1f}) '
                    f'scale(0.72)" fill="none" stroke="{PAPER["edge"]}" stroke-width="3" '
                    f'stroke-linecap="round" stroke-linejoin="round">{ICONS[s.icon]}</g>'
                )
            for k, line in enumerate(t_lines):
                by = y + pad + head + (k + 1) * (title_size + 6) - 6
                out.append(
                    f'<text x="{x + pad:.1f}" y="{by:.1f}" font-size="{title_size}" '
                    f'font-weight="700" fill="{PAPER["title"]}">{esc(line)}</text>'
                )
            top = y + pad + head + len(t_lines) * (title_size + 6) + 8
            for k, line in enumerate(d_lines):
                by = top + (k + 1) * (text_size + 6) - 6
                out.append(
                    f'<text x="{x + pad:.1f}" y="{by:.1f}" font-size="{text_size}" '
                    f'fill="{PAPER["text"]}">{esc(line)}</text>'
                )
            if col < len(chunk) - 1:
                ay = y + row_h[r] / 2
                out.append(
                    f'<line x1="{x + box_w + 4:.1f}" y1="{ay:.1f}" x2="{x + box_w + gap - 4:.1f}" '
                    f'y2="{ay:.1f}" stroke="{PAPER["arrow"]}" stroke-width="3" '
                    'marker-end="url(#a)"/>'
                )
        if r < n_rows - 1:
            last_x = (len(chunk) - 1) * (box_w + gap) + box_w / 2
            y1, y2 = y + row_h[r] + 4, y + row_h[r] + arrow + 22
            mid = (y1 + y2) / 2
            out.append(
                f'<path d="M{last_x:.1f} {y1:.1f} V{mid:.1f} H{box_w / 2:.1f} V{y2:.1f}" '
                f'fill="none" stroke="{PAPER["arrow"]}" stroke-width="3" marker-end="url(#a)"/>'
            )
        y += row_h[r] + arrow + 26
    out.append("</svg>")
    return "\n".join(out)


def svg_insights() -> str:
    """The three charts of S10, from Tables 12, 13 and 15."""
    w, h = 1200, 420
    col = (w - 2 * 40) / 3
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="{FONT}">']
    titles = [
        "Red flags, 7 days before the vote",
        "Where the USDT sent out goes",
        "Held-out days: the 61 public votes",
    ]
    for i, t in enumerate(titles):
        x = i * (col + 40)
        o.append(
            f'<text x="{x:.0f}" y="26" font-size="21" font-weight="700" fill="{PAPER["title"]}">'
            f"{esc(t)}</text>"
        )
    # 1. paired bars: later-frozen (amber) against Set B (slate)
    flags = [
        ("Many transfers a day", 47.5, 22.4),
        ("Many transfers in an hour", 37.3, 15.4),
        ("Many counterparties", 57.5, 24.2),
    ]
    x0, bar_room = 0, col - 70
    for k, (name, a, b) in enumerate(flags):
        y = 62 + k * 104
        o.append(f'<text x="{x0}" y="{y}" font-size="17" fill="{PAPER["text"]}">{esc(name)}</text>')
        for j, (v, c) in enumerate(((a, PAPER["amber"]), (b, "#7d93ab"))):
            by = y + 10 + j * 30
            o.append(
                f'<rect x="{x0}" y="{by}" width="{bar_room * v / 60:.1f}" height="22" rx="4" '
                f'fill="{c}"/><text x="{x0 + bar_room * v / 60 + 8:.1f}" y="{by + 17}" '
                f'font-size="17" fill="{PAPER["title"]}">{v}%</text>'
            )
    o.append(
        f'<rect x="{x0}" y="384" width="14" height="14" fill="{PAPER["amber"]}"/>'
        f'<text x="{x0 + 20}" y="397" font-size="16" fill="{PAPER["text"]}">later-frozen</text>'
        f'<rect x="{x0 + 130}" y="384" width="14" height="14" fill="#7d93ab"/>'
        f'<text x="{x0 + 150}" y="397" font-size="16" fill="{PAPER["text"]}">matched (Set B)</text>'
    )
    # 2. one bar of 100%: lower 0.2%, up to 25.0%, unlabelled 75.0%
    x1 = col + 40
    parts = [
        (0.2, "#0d6e94", "0.2% lower bound"),
        (24.8, "#79c7e6", "24.8% more, upper bound 25.0%"),
        (75.0, PAPER["dim"], "75.0% unlabelled"),
    ]
    bx = x1
    for v, c, _ in parts:
        o.append(f'<rect x="{bx:.1f}" y="80" width="{col * v / 100:.1f}" height="70" fill="{c}"/>')
        bx += col * v / 100
    for k, (_, c, label) in enumerate(parts):
        o.append(
            f'<rect x="{x1:.0f}" y="{186 + k * 36}" width="16" height="16" fill="{c}"/>'
            f'<text x="{x1 + 24:.0f}" y="{200 + k * 36}" font-size="17" '
            f'fill="{PAPER["title"]}">{esc(label)}</text>'
        )
    o.append(
        f'<text x="{x1:.0f}" y="330" font-size="16" fill="{PAPER["text"]}">By value; Test months; '
        "3,065 later-frozen wallets.</text>"
        f'<text x="{x1:.0f}" y="354" font-size="16" fill="{PAPER["text"]}">Lower: appears to reach '
        "a service labelled</text>"
        f'<text x="{x1:.0f}" y="376" font-size="16" fill="{PAPER["text"]}">as an exchange.</text>'
    )
    # 3. the 61 votes of the held-out days
    x2 = 2 * (col + 40)
    votes = [
        (2, "#0d6e94", "2 caught early"),
        (46, "#7d93ab", "46 missed, though scored"),
        (2, "#b8c6d4", "2 set aside (short history)"),
        (11, PAPER["dim"], "11 not active"),
    ]
    bx = x2
    for v, c, _ in votes:
        o.append(f'<rect x="{bx:.1f}" y="80" width="{col * v / 61:.1f}" height="70" fill="{c}"/>')
        bx += col * v / 61
    for k, (_, c, label) in enumerate(votes):
        o.append(
            f'<rect x="{x2:.0f}" y="{186 + k * 36}" width="16" height="16" fill="{c}"/>'
            f'<text x="{x2 + 24:.0f}" y="{200 + k * 36}" font-size="17" '
            f'fill="{PAPER["title"]}">{esc(label)}</text>'
        )
    o.append(
        f'<text x="{x2:.0f}" y="354" font-size="16" fill="{PAPER["text"]}">1 Nov to 4 Dec 2026, '
        f'scored once</text><text x="{x2:.0f}" y="376" font-size="16" fill="{PAPER["text"]}">'
        "after the lock.</text>"
    )
    o.append("</svg>")
    return "\n".join(o)


def write_figures() -> None:
    FIGURES.mkdir(exist_ok=True)
    figures = {
        "s05-solution.svg": svg_flow(SOLUTION),
        "s06-sealing.svg": svg_flow(SEALING, per_row=3),
        "s07-architecture.svg": svg_flow(ARCHITECTURE, per_row=3),
        "s08-timeline.svg": svg_flow(TIMELINE, per_row=3),
        "s10-insights.svg": svg_insights(),
        "s11-status.svg": svg_flow(STATUS, per_row=3),
    }
    for name, svg in figures.items():
        (FIGURES / name).write_text(svg + "\n", encoding="utf-8", newline="\n")


# --- GS15's PDF -----------------------------------------------------------------------------------

PDF_CSS = f"""
@page {{ size: A4; margin: 16mm 16mm 18mm 16mm; }}
body {{ font-family: {FONT}; font-size: 10.6pt; line-height: 1.45; color: #10223a; }}
h1 {{ font-size: 22pt; color: #0d2a4a; margin: 0 0 4pt; }}
h1 + p {{ color: #2f4a66; }}
h2 {{ font-size: 15pt; color: #0d2a4a; border-bottom: 2px solid #2f8fbf; padding-bottom: 3pt;
      margin-top: 18pt; break-after: avoid; }}
h1:not(:first-of-type) {{ break-before: page; margin-top: 0; }}
h2 {{ break-before: page; }}
h1 + h2 {{ break-before: avoid; }}
p, li {{ orphans: 3; widows: 3; }}
ul, ol {{ padding-left: 18pt; margin: 4pt 0 8pt; }}
li {{ margin: 2pt 0; }}
code {{ font-family: Consolas, monospace; font-size: 9pt; color: #134b6b; }}
strong {{ color: #0d2a4a; }}
img {{ display: block; width: 94%; margin: 6pt auto 8pt; break-inside: avoid; }}
.to {{ white-space: nowrap; }}
"""


def source_html() -> str:
    text = SOURCE.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "sane_lists"])
    # keep each "->" of the written flowcharts whole at a line break
    body = body.replace("-&gt;", '<span class="to">-&gt;</span>')
    base = HERE.as_uri() + "/"
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><base href="{base}">'
        f"<title>FrostLine Presentation Source</title><style>{PDF_CSS}</style></head>"
        f"<body>{body}</body></html>"
    )


def browser(given: str | None) -> str:
    for candidate in ([given] if given else []) + list(BROWSERS):
        if candidate and Path(candidate).exists():
            return candidate
    for name in ("msedge", "google-chrome", "chromium", "chrome"):
        if found := shutil.which(name):
            return found
    raise SystemExit("no Edge or Chrome found: give one with --browser")


def headless(exe: str, *args: str) -> None:
    with tempfile.TemporaryDirectory(prefix="frostline-deck-") as profile:
        cmd = [
            exe,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            f"--user-data-dir={profile}",
            "--hide-scrollbars",
            *args,
        ]
        subprocess.run(cmd, check=True, timeout=180, capture_output=True)


def build_pdf(exe: str) -> None:
    OUT.mkdir(exist_ok=True)
    page = OUT / "source.html"
    page.write_text(source_html(), encoding="utf-8")
    if PDF.exists():
        PDF.unlink()
    headless(
        exe,
        "--no-pdf-header-footer",
        "--print-to-pdf-no-header",
        f"--print-to-pdf={PDF}",
        page.as_uri(),
    )
    if not PDF.exists():
        raise SystemExit("the browser wrote no PDF")
    size = PDF.stat().st_size
    if size >= 1024 * 1024:
        raise SystemExit(
            f"the PDF is {size:,} bytes: over the 1 MB limit of the check on added files"
        )
    print(f"{PDF.relative_to(ROOT)}: {size:,} bytes")


# --- GS16's slides: one HTML page each, 1920 by 1080 ---------------------------------------

SLIDE_CSS = f"""
html, body {{ margin: 0; width: {W}px; height: {H}px; overflow: hidden; background: {NAVY}; }}
body {{ font-family: {FONT}; color: {FROST}; -webkit-font-smoothing: antialiased; }}
.slide {{ position: relative; width: {W}px; height: {H}px; overflow: hidden;
  background: radial-gradient(1500px 950px at 50% -12%, #143563 0%, #0a1a36 42%, \
#050c1c 72%, #02060f 100%); }}
.art {{ position: absolute; inset: 0; }}
.kicker {{ position: absolute; left: 110px; top: 74px; font-size: 24px; letter-spacing: .24em;
  text-transform: uppercase; color: {CYAN}; font-weight: 600; }}
h1 {{ position: absolute; left: 110px; top: 110px; margin: 0; font-size: 68px; font-weight: 600;
  letter-spacing: -.01em; color: #f4f9ff; text-shadow: 0 0 34px rgba(56,214,245,.22); }}
.foot {{ position: absolute; left: 110px; right: 110px; bottom: 38px; display: flex;
  justify-content: space-between; align-items: flex-end; font-size: 22px; color: #6f86a3; }}
.foot .sentence {{ max-width: 1400px; color: #8aa1bd; font-size: 22px; }}
.card {{ background: linear-gradient(180deg, rgba(22,48,86,.62), rgba(10,24,48,.55));
  border: 1.5px solid rgba(143,220,255,.30); border-radius: 26px;
  box-shadow: 0 0 46px rgba(56,214,245,.10), inset 0 1px 0 rgba(255,255,255,.10); }}
.big {{ font-weight: 700; color: {FROST}; text-shadow: 0 0 40px rgba(56,214,245,.45); }}
.ice {{ color: {ICE}; }} .cyan {{ color: {CYAN}; }} .amber {{ color: {AMBER}; }}
.slate {{ color: {SLATE}; }}
.flow {{ position: absolute; display: flex; align-items: stretch; }}
.flow .step {{ position: relative; flex: 1 1 0; min-width: 0; padding: 26px 22px 24px; }}
.flow .num {{ width: 44px; height: 44px; border-radius: 50%; background: rgba(56,214,245,.16);
  border: 1.5px solid {CYAN}; color: {FROST}; font-weight: 700; font-size: 22px; display: flex;
  align-items: center; justify-content: center; }}
.flow .head {{ display: flex; justify-content: space-between; align-items: center; \
margin-bottom: 18px; }}
.flow .t {{ font-size: 31px; font-weight: 650; line-height: 1.15; color: {FROST}; }}
.flow .d {{ font-size: 23px; line-height: 1.3; color: {SLATE}; margin-top: 10px; \
white-space: pre-line; }}
.flow .arrow {{ flex: 0 0 46px; display: flex; align-items: center; justify-content: center; }}
"""


def stars(rng: random.Random, n: int = 140) -> str:
    dots = []
    for _ in range(n):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r, o = rng.uniform(0.7, 1.9), rng.uniform(0.12, 0.55)
        dots.append(
            f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="#cfe9ff" opacity="{o:.2f}"/>'
        )
    return "".join(dots)


def crystal(
    cx: float,
    cy: float,
    r: float,
    rot: float,
    opacity: float,
    colour: str = ICE,
    stroke: float = 2.2,
) -> str:
    """A flat six-armed frost crystal."""
    arm = (
        f'<line x1="0" y1="0" x2="0" y2="{-r:.1f}"/>'
        f'<line x1="0" y1="{-r * 0.38:.1f}" x2="{-r * 0.2:.1f}" y2="{-r * 0.56:.1f}"/>'
        f'<line x1="0" y1="{-r * 0.38:.1f}" x2="{r * 0.2:.1f}" y2="{-r * 0.56:.1f}"/>'
        f'<line x1="0" y1="{-r * 0.64:.1f}" x2="{-r * 0.14:.1f}" y2="{-r * 0.78:.1f}"/>'
        f'<line x1="0" y1="{-r * 0.64:.1f}" x2="{r * 0.14:.1f}" y2="{-r * 0.78:.1f}"/>'
    )
    arms = "".join(f'<g transform="rotate({k * 60})">{arm}</g>' for k in range(6))
    hexagon = " ".join(
        f"{r * 0.14 * math.cos(math.radians(a)):.1f},{r * 0.14 * math.sin(math.radians(a)):.1f}"
        for a in range(30, 390, 60)
    )
    return (
        f'<g transform="translate({cx:.0f} {cy:.0f}) rotate({rot:.0f})" stroke="{colour}" '
        f'stroke-width="{stroke}" stroke-linecap="round" fill="none" opacity="{opacity:.2f}" '
        f'filter="url(#glow)">{arms}<polygon points="{hexagon}"/></g>'
    )


def frost(rng: random.Random, heavy: bool = False) -> str:
    """Crystals growing in from the slide's edges."""
    parts = []
    corners = [(0, 0), (W, 0), (0, H), (W, H)]
    for cx, cy in corners:
        for _ in range(3 if heavy else 2):
            x = cx + rng.uniform(-40, 230) * (1 if cx == 0 else -1)
            y = cy + rng.uniform(-40, 200) * (1 if cy == 0 else -1)
            parts.append(
                crystal(
                    x,
                    y,
                    rng.uniform(46, 120 if heavy else 92),
                    rng.uniform(0, 60),
                    rng.uniform(0.10, 0.26),
                )
            )
    for _ in range(6 if heavy else 3):
        edge = rng.choice(["l", "r"])
        x = rng.uniform(10, 120) if edge == "l" else W - rng.uniform(10, 120)
        parts.append(
            crystal(
                x,
                rng.uniform(200, H - 200),
                rng.uniform(14, 30),
                rng.uniform(0, 60),
                rng.uniform(0.12, 0.3),
            )
        )
    return "".join(parts)


def backdrop(seed: int, heavy: bool = False) -> str:
    rng = random.Random(seed)
    return (
        f'<svg class="art" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
        '<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%">'
        '<feGaussianBlur stdDeviation="3.2" result="b"/><feMerge><feMergeNode in="b"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
        f"{stars(rng)}{frost(rng, heavy)}</svg>"
    )


def page(
    n: int,
    kicker: str,
    title: str,
    body: str,
    sentence: bool = False,
    heavy: bool = False,
    plain: bool = False,
) -> str:
    head = (
        "" if plain else (f'<div class="kicker">{n:02d} · {esc(kicker)}</div><h1>{esc(title)}</h1>')
    )
    foot = (
        ""
        if plain
        else (
            '<div class="foot"><span class="sentence">'
            + (esc(SENTENCE) if sentence else "FrostLine · Group 2 · AI in Finance")
            + f"</span><span>{n} / 14</span></div>"
        )
    )
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>FrostLine, slide {n}'
        f'</title><style>{SLIDE_CSS}</style></head><body><div class="slide">'
        f"{backdrop(n * 7919, heavy)}{head}{body}{foot}</div></body></html>"
    )


def flow_html(
    steps: list[Step],
    left: int,
    top: int,
    wide: int,
    tall: int,
    title_px: int = 31,
    detail_px: int = 23,
    states: bool = False,
    gap: int = 46,
    pad: int = 22,
) -> str:
    arrow = (
        f'<div class="arrow" style="flex-basis:{gap}px"><svg width="{gap - 6}" height="28" '
        f'viewBox="0 0 40 28"><path d="M2 14h30" '
        f'stroke="{CYAN}" stroke-width="3.4" stroke-linecap="round"/><path d="M26 5l11 9-11 9" '
        f'fill="none" stroke="{CYAN}" stroke-width="3.4" stroke-linecap="round" '
        'stroke-linejoin="round"/></svg></div>'
    )
    cells = []
    for i, s in enumerate(steps):
        style = ""
        if states and s.state == "left":
            style = "border-style:dashed;background:rgba(10,24,48,.35);"
        elif states and s.state == "running":
            style = f"border-color:{CYAN};box-shadow:0 0 60px rgba(56,214,245,.30);"
        style += f"padding-left:{pad}px;padding-right:{pad}px;"
        tag = ""
        if states:
            word = {"done": "Done", "running": "Running", "left": "Left"}[s.state]
            colour = {"done": ICE, "running": CYAN, "left": SLATE}[s.state]
            tag = (
                f'<div style="font-size:21px;letter-spacing:.14em;text-transform:uppercase;'
                f'color:{colour};font-weight:700;margin-bottom:8px">{word}</div>'
            )
        cells.append(
            f'<div class="step card" style="{style}"><div class="head"><div '
            f'class="num">{i + 1}</div>'
            f"{icon(s.icon, 46, ICE) if s.icon else ''}</div>{tag}"
            f'<div class="t" style="font-size:{title_px}px">{esc(s.title)}</div>'
            f'<div class="d" style="font-size:{detail_px}px">{esc(s.detail)}</div></div>'
        )
    return (
        f'<div class="flow" style="left:{left}px;top:{top}px;width:{wide}px;height:{tall}px">'
        + arrow.join(cells)
        + "</div>"
    )


def blocks_chain(x: int, y: int, n: int, size: int, gap: int, opacity: float = 0.9) -> str:
    out = []
    for i in range(n):
        bx = x + i * (size + gap)
        out.append(
            f'<rect x="{bx}" y="{y}" width="{size}" height="{size}" rx="{size * 0.18:.0f}" '
            f'fill="rgba(56,214,245,.10)" stroke="{CYAN}" stroke-width="2.4" '
            f'opacity="{opacity}" filter="url(#g2)"/>'
        )
        # three short rows inside each block: the transfers it holds
        rows = "".join(
            f"M{bx + size * 0.24:.0f} {y + size * f:.0f}h{size * w:.0f}"
            for f, w in ((0.34, 0.52), (0.5, 0.38), (0.66, 0.46))
        )
        out.append(
            f'<path d="{rows}" stroke="{ICE}" stroke-width="2.2" stroke-linecap="round" '
            'opacity=".6"/>'
        )
        if i < n - 1:
            out.append(
                f'<line x1="{bx + size}" y1="{y + size / 2}" x2="{bx + size + gap}" '
                f'y2="{y + size / 2}" stroke="{ICE}" stroke-width="2.4" opacity=".7"/>'
            )
    return "".join(out)


GLOW_DEFS = (
    '<defs><filter id="g2" x="-60%" y="-60%" width="220%" height="220%">'
    '<feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/>'
    '<feMergeNode in="SourceGraphic"/></feMerge></filter>'
    '<radialGradient id="iceball" cx="50%" cy="40%" r="60%"><stop offset="0" '
    'stop-color="#dff6ff" stop-opacity=".95"/><stop offset=".55" stop-color="#8fdcff" '
    'stop-opacity=".55"/><stop offset="1" stop-color="#38d6f5" stop-opacity=".12"/>'
    "</radialGradient></defs>"
)


def s01() -> str:
    team = [
        ("Kartik Joshi", "Project Lead, Solution Architect and Lead Developer"),
        ("Prem Kukreja", "Dashboard and DevOps"),
        ("Samuel Alex", "Research and Quality Assurance"),
        ("Gagandeep Singh", "Data Engineering"),
    ]
    cards = "".join(
        f'<div class="card" style="flex:1 1 0;padding:30px 30px 28px">'
        f'<div style="font-size:36px;font-weight:650">{esc(n)}</div>'
        f'<div style="font-size:23px;color:{SLATE};margin-top:10px;line-height:1.3">{esc(r)}</div>'
        "</div>"
        for n, r in team
    )
    art = (
        f'<svg class="art" width="{W}" height="{H}">{GLOW_DEFS}'
        f"{blocks_chain(560, 118, 8, 64, 38, 0.55)}"
        f"{crystal(1520, 360, 150, 12, 0.22)}{crystal(380, 330, 90, 40, 0.16)}</svg>"
    )
    body = (
        art + '<div style="position:absolute;left:0;right:0;top:250px;text-align:center">'
        '<div class="big" style="font-size:176px;letter-spacing:-.02em;line-height:1">'
        'Frost<span class="ice">Line</span></div>'
        '<div style="font-size:46px;margin-top:26px;color:#dceeff;font-weight:500">'
        "Early Warning of Issuer Freezes of USDT Wallets on TRON</div></div>"
        '<div style="position:absolute;left:150px;right:150px;top:640px;display:flex;gap:30px">'
        f"{cards}</div>"
        '<div style="position:absolute;left:0;right:0;bottom:70px;text-align:center;'
        "font-size:26px;"
        f'color:{SLATE};letter-spacing:.02em">AI in Finance (MAIB AI 217) · Master of Artificial '
        "Intelligence in Business · Group 2</div>"
    )
    return page(1, "", "", body, heavy=True, plain=True)


def s02() -> str:
    # money leaves a wallet along the timeline; the wallet freezes after it has gone
    rng = random.Random(2)
    pts = [
        (1060 + rng.uniform(-40, 40), 330 + rng.uniform(-30, 30)),
        (1250, 250),
        (1350, 420),
        (1180, 520),
        (1420, 290),
        (1520, 470),
        (1300, 600),
    ]
    edges = "".join(
        f'<line x1="1100" y1="430" x2="{x:.0f}" y2="{y:.0f}" stroke="{ICE}" stroke-width="2.2" '
        f'opacity=".35"/>'
        for x, y in pts[1:]
    )
    coins = "".join(
        f'<circle cx="{1100 + (x - 1100) * f:.0f}" cy="{430 + (y - 430) * f:.0f}" r="8" '
        f'fill="{CYAN}" '
        f'opacity="{0.9 - f * 0.5:.2f}" filter="url(#g2)"/>'
        for x, y in pts[1:]
        for f in (0.45, 0.8)
    )
    nodes = "".join(
        f'<circle cx="{x:.0f}" cy="{y:.0f}" r="20" fill="#0d2342" stroke="{ICE}" '
        f'stroke-width="2.4"/>'
        for x, y in pts[1:]
    )
    frozen = (
        f'<circle cx="1640" cy="430" r="76" fill="url(#iceball)" filter="url(#g2)"/>'
        f'<circle cx="1640" cy="430" r="76" fill="none" stroke="{AMBER}" stroke-width="4"/>'
        f"{crystal(1640, 430, 54, 0, 0.95, '#ffffff', 3)}"
    )
    timeline = (
        f'<line x1="1000" y1="760" x2="1780" y2="760" stroke="{SLATE}" stroke-width="3" '
        'opacity=".7"/>'
        f'<circle cx="1100" cy="760" r="10" fill="{CYAN}"/><circle cx="1520" cy="760" r="10" '
        f'fill="{ICE}"/>'
        f'<circle cx="1640" cy="760" r="12" fill="{AMBER}"/>'
        f'<text x="1100" y="808" fill="{SLATE}" font-size="25" text-anchor="middle">money '
        "leaves</text>"
        f'<text x="1500" y="808" fill="{SLATE}" font-size="25" text-anchor="middle">public '
        "vote</text>"
        f'<text x="1650" y="808" fill="{AMBER}" font-size="25" text-anchor="middle" '
        'dx="18">freeze</text>'
    )
    art = (
        f'<svg class="art" width="{W}" height="{H}">{GLOW_DEFS}{edges}{coins}{nodes}'
        f'<circle cx="1100" cy="430" r="34" fill="#0d2342" stroke="{CYAN}" stroke-width="3"/>'
        f'<path d="M1100 430 Q1370 330 1560 430" fill="none" stroke="{SLATE}" stroke-width="2" '
        f'stroke-dasharray="6 9" opacity=".6"/>{frozen}{timeline}</svg>'
    )
    body = (
        art + '<div style="position:absolute;left:110px;top:270px;width:860px">'
        '<div class="big ice" style="font-size:150px;line-height:1">US$721M</div>'
        '<div style="font-size:52px;font-weight:600;margin-top:6px">of US$808M</div>'
        f'<div style="font-size:30px;color:{SLATE};margin-top:22px;line-height:1.35">had left 151 '
        "wallets "
        "before Tether froze them (June 2025; BlockSec, 2025)</div></div>"
        '<div style="position:absolute;left:110px;top:720px;width:820px;font-size:31px;'
        'line-height:1.45">'
        '<div>A freeze is the <span class="amber">issuer\'s decision</span>, and a public vote '
        "comes before it</div>"
        '<div style="margin-top:18px">Tested fairly, a published benchmark falls from AUROC '
        '<span class="ice" style="font-weight:700">0.947</span> to <span class="ice" '
        'style="font-weight:700">0.871</span></div></div>'
    )
    return page(2, "The problem", "Freezes come after the money has moved", body)


def s03() -> str:
    rqs = [
        (
            "RQ1",
            "compare",
            "How different are later-frozen wallets before the freeze?",
            "76 of 87 features differ",
        ),
        (
            "RQ2",
            "clock",
            "How early do the differences show?",
            "AUROC 0.849 at 90 days, 0.851 at 7 days",
        ),
        ("RQ3", "flag", "Do they match documented red flags?", "3 of 11 red flags more common"),
        (
            "RQ4",
            "scale",
            "How much of the signal is sanctions?",
            "7.5% to 10.6% on dated public lists",
        ),
        (
            "RQ5",
            "route",
            "How much value reaches an apparent off-ramp?",
            "0.2% to 25.0% appears to reach an exchange",
        ),
    ]
    cards = "".join(
        '<div class="card" style="flex:1 1 0;min-width:0;padding:30px '
        '22px;display:flex;flex-direction:column">'
        f'<div style="display:flex;justify-content:space-between;align-items:center">'
        f'<div style="font-size:40px;font-weight:700" class="ice">{q}</div>'
        f"{icon(ic, 52, CYAN)}</div>"
        '<div style="font-size:31px;line-height:1.25;margin-top:26px;font-weight:600;'
        f'min-height:200px">{esc(t)}</div>'
        f'<div style="font-size:28px;line-height:1.3;color:{ICE};margin-top:18px;flex:1">'
        f"{esc(a)}</div>"
        '<div style="display:flex;align-items:center;gap:8px;margin-top:24px;font-size:21px;'
        f"color:{CYAN};"
        "white-space:nowrap;border:1.5px solid rgba(56,214,245,.45);border-radius:40px;"
        "padding:8px 12px;"
        f'align-self:flex-start">{icon("check", 22, CYAN, 4)}Answered: Test months</div></div>'
        for q, ic, t, a in rqs
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:270px;bottom:150px;display:flex;'
        f'gap:22px">{cards}</div>'
    )
    return page(
        3,
        "Research questions",
        "Five questions, all answered on the Test months",
        body,
        sentence=True,
    )


def s04() -> str:
    strands = [
        "Monitoring and blockchain forensics",
        "TRON and stablecoins",
        "Freezes as enforcement",
        "Early warning of frozen wallets",
        "Honest evaluation of machine learning",
        "Planted transfers, manipulation and sealing",
    ]
    pos = [(150, 270), (150, 470), (150, 670), (1290, 270), (1290, 470), (1290, 670)]
    tiles = "".join(
        f'<div class="card" style="position:absolute;left:{x}px;top:{y}px;width:480px;height:150px;'
        f"display:flex;align-items:center;padding:0 30px;box-sizing:border-box;font-size:30px;"
        'font-weight:600;line-height:1.25"><span class="cyan" '
        'style="font-size:24px;margin-right:22px;'
        f'font-weight:700">{i + 1}</span>{esc(s)}</div>'
        for i, (s, (x, y)) in enumerate(zip(strands, pos, strict=True))
    )
    lines = "".join(
        f'<line x1="960" y1="535" x2="{x + (480 if x < 900 else 0)}" y2="{y + 75}" '
        f'stroke="{ICE}" stroke-width="2" opacity=".35"/>'
        for x, y in pos
    )
    art = (
        f'<svg class="art" width="{W}" height="{H}">{GLOW_DEFS}{lines}'
        f'<circle cx="960" cy="535" r="170" fill="url(#iceball)" opacity=".35" filter="url(#g2)"/>'
        f'<circle cx="960" cy="535" r="150" fill="#0b1d3a" stroke="{CYAN}" stroke-width="3"/>'
        f"{crystal(960, 535, 128, 0, 0.18)}</svg>"
    )
    body = (
        art
        + tiles
        + '<div style="position:absolute;left:810px;top:430px;width:300px;text-align:center">'
        '<div class="big" style="font-size:120px;line-height:1">37</div>'
        f'<div style="font-size:32px;color:{ICE};margin-top:6px">works</div></div>'
        '<div style="position:absolute;left:150px;right:150px;top:870px;text-align:center;'
        "font-size:33px;"
        'font-weight:700;line-height:1.35">The gap: no test, under rules fixed in advance, of '
        "whether a "
        "warning before the public vote is useful at the network's real scale</div>"
    )
    return page(4, "Literature review", "37 works, six strands, one gap", body)


def s05() -> str:
    body = flow_html(SOLUTION, 110, 390, 1700, 350, title_px=30, detail_px=25, gap=36, pad=18)
    return page(5, "Our solution", "From public data to a warning list, checked later", body)


def s06() -> str:
    cards = [
        (
            "clock",
            "Before the vote, at real scale",
            "Data stop one hour before the public vote; wrong warnings counted network-wide",
        ),
        (
            "lock",
            "Locked in advance",
            "Rules stamped on Bitcoin before any Test score: block 978,902",
        ),
        (
            "seal",
            "Sealed daily lists",
            "Published before anyone can check them; revealed only if frozen",
        ),
    ]
    top = "".join(
        '<div class="card" style="flex:1 1 0;padding:28px '
        '32px;display:flex;gap:24px;align-items:flex-start">'
        f'{icon(ic, 60, CYAN)}<div><div style="font-size:35px;font-weight:650">{esc(t)}</div>'
        f'<div style="font-size:25px;color:{SLATE};margin-top:10px;line-height:1.3">{esc(d)}</div>'
        "</div></div>"
        for ic, t, d in cards
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:255px;display:flex;gap:28px">'
        f"{top}</div>"
        '<div style="position:absolute;left:110px;top:520px;font-size:30px;font-weight:600" '
        'class="ice">'
        "We found no published tool that does all of these.</div>"
        f'<div style="position:absolute;left:110px;top:585px;font-size:24px;letter-spacing:.18em;'
        f"text-transform:uppercase;color:{SLATE}\">How each day's list is sealed</div>"
        + flow_html(SEALING, 110, 630, 1700, 310, title_px=29, detail_px=23, gap=40, pad=20)
    )
    return page(6, "What is new", "The combination is new, and it changes the answer", body)


def s07() -> str:
    cols = []
    for i, s in enumerate(ARCHITECTURE):
        chips = "".join(
            f'<div style="font-size:23px;line-height:1.25;padding:12px 14px;margin-top:12px;'
            "border-radius:14px;background:rgba(56,214,245,.07);border:1px solid "
            'rgba(143,220,255,.22)">'
            f"{esc(c)}</div>"
            for c in s.detail.split("\n")
        )
        cols.append(
            f'<div class="card" style="flex:1 1 0;padding:22px 18px">'
            f'<div style="display:flex;align-items:center;gap:12px">{icon(s.icon, 42, CYAN)}'
            f'<div style="font-size:21px;color:{CYAN};font-weight:700;letter-spacing:.1em">'
            f"{i + 1}</div></div>"
            '<div style="font-size:29px;font-weight:650;margin-top:12px;line-height:1.15;'
            'min-height:68px">'
            f"{esc(s.title)}</div>{chips}</div>"
        )
    arrow = (
        f'<div style="flex:0 0 30px;display:flex;align-items:center;justify-content:center">'
        f'<svg width="30" height="24"><path d="M2 12h20M16 4l9 8-9 8" fill="none" stroke="{CYAN}" '
        'stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:250px;height:600px;'
        'display:flex">' + arrow.join(cols) + "</div>"
        '<div class="card" style="position:absolute;left:110px;right:110px;top:880px;padding:20px '
        "30px;"
        f'font-size:26px;display:flex;align-items:center;gap:18px">{icon("shield", 40, CYAN)}'
        "<span><b>Checks at every layer:</b> 472 automated tests · Ruff · pre-commit hooks · "
        "GitHub Actions</span></div>"
    )
    return page(7, "Tech architecture", "Working software, in layers", body)


def s08() -> str:
    data = [
        ("data", "Freeze, release and vote events", "TronGrid"),
        ("chain", "22,186,484 USDT transfers", "Jan 2024 to Oct 2026, BigQuery"),
        ("scale", "Four dated sanctions lists", "and court labels"),
        ("target", "The published benchmark", "Early Detection dataset"),
        ("route", "15 service contracts", "list F: 10 swap, 5 bridge"),
    ]
    left = "".join(
        '<div style="display:flex;gap:20px;align-items:center;margin-bottom:26px">'
        f"{icon(ic, 54, CYAN)}"
        f'<div><div style="font-size:28px;font-weight:600">{esc(a)}</div>'
        f'<div style="font-size:23px;color:{SLATE};margin-top:2px">{esc(b)}</div></div></div>'
        for ic, a, b in data
    )
    # the timeline: six stops on one line, left to right
    x0, x1, y = 790, 1690, 520
    stops = []
    for i, s in enumerate(TIMELINE):
        x = x0 + i * (x1 - x0) / (len(TIMELINE) - 1)
        lock = s.icon == "lock"
        colour = CYAN if lock else ICE
        dot = (
            f'<div style="position:absolute;left:{x - 40:.0f}px;top:{y - 40}px;width:80px;'
            "height:80px;"
            "border-radius:50%;background:#0b1d3a;border:3px solid "
            f"{colour};display:flex;align-items:center;"
            f"justify-content:center;box-shadow:0 0 {50 if lock else 24}px "
            f'rgba(56,214,245,{0.5 if lock else 0.25})">'
            f"{icon(s.icon, 40, colour)}</div>"
        )
        above = i % 2 == 0
        label = (
            f'<div style="position:absolute;left:{x - 110:.0f}px;width:220px;text-align:center;'
            f'top:{y - 200 if above else y + 62}px">'
            f'<div style="font-size:28px;font-weight:650;color:{CYAN if lock else FROST}">'
            f"{esc(s.title)}</div>"
            f'<div style="font-size:22px;color:{SLATE};white-space:pre-line;margin-top:4px;'
            'line-height:1.3">'
            f"{esc(s.detail)}</div></div>"
        )
        stops.append(dot + label)
    line = (
        f'<svg class="art" width="{W}" height="{H}"><line x1="{x0}" y1="{y}" x2="{x1 + 50}" '
        f'y2="{y}" '
        f'stroke="{ICE}" stroke-width="4" opacity=".45"/><path d="M{x1 + 40} {y - 10}l14 10-14 10" '
        f'fill="none" stroke="{ICE}" stroke-width="4" opacity=".6"/></svg>'
    )
    body = (
        f'<div style="position:absolute;left:110px;top:270px;width:560px">{left}</div>'
        + line
        + "".join(stops)
        + f'<div class="card" style="position:absolute;left:{x0 - 60}px;right:110px;top:745px;'
        "padding:24px 30px;"
        f'font-size:27px;line-height:1.4">The label is a freeze: <span class="amber">the issuer\'s '
        "decision</span>. Data stop one hour before the public vote. 14 leakage checks pass.</div>"
    )
    return page(8, "Data and formulation", "Public data, and time kept in order", body)


def s09() -> str:
    stats = [
        (
            "0.851 vs 0.753",
            "AUROC 7 days before the vote: our model against the strongest single number",
        ),
        ("17 vs 14", "Public votes caught early in the Test months"),
        ("4.4 in 1,000", "Right warnings, at the line for 1,000 warnings a month"),
    ]
    tiles = "".join(
        '<div class="card" style="flex:1 1 0;padding:28px 30px"><div class="big ice" '
        'style="font-size:64px">'
        f'{esc(v)}</div><div style="font-size:25px;color:{SLATE};margin-top:12px;line-height:1.3">'
        f"{esc(t)}</div></div>"
        for v, t in stats
    )
    checks = [("Real", True), ("Better", False), ("Useful", False), ("Strong", False)]
    pills = "".join(
        '<div style="display:flex;align-items:center;gap:12px;padding:12px '
        "26px;border-radius:40px;"
        f"font-size:28px;font-weight:600;border:2px solid {CYAN if ok else 'rgba(157,176,200,.45)'}"
        ";"
        f'color:{FROST if ok else SLATE}">'
        f"{icon('check' if ok else 'cross', 30, CYAN if ok else SLATE, 4)}"
        f"{name}{'' if ok else ': not passed'}</div>"
        for name, ok in checks
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:250px;text-align:center">'
        '<div style="font-size:84px;font-weight:600;line-height:1.15;color:#f4f9ff;'
        'text-shadow:0 0 46px rgba(56,214,245,.35)"><span class="cyan">“</span>It is real, but no '
        "better "
        'than a checklist.<span class="cyan">”</span></div>'
        f'<div style="font-size:25px;color:{SLATE};margin-top:14px">One of six verdicts fixed '
        "before the Test</div></div>"
        '<div style="position:absolute;left:110px;right:110px;top:520px;display:flex;gap:26px">'
        f"{tiles}</div>"
        f'<div style="position:absolute;left:110px;right:110px;top:830px;display:flex;gap:22px;'
        f'justify-content:center">{pills}</div>'
    )
    return page(9, "The verdict", "The Test, scored once under the lock", body, sentence=True)


def mini_bars() -> str:
    rows = [
        ("Many transfers a day", 47.5, 22.4),
        ("Many transfers in an hour", 37.3, 15.4),
        ("Many counterparties", 57.5, 24.2),
    ]
    out = []
    for k, (name, a, b) in enumerate(rows):
        y = k * 92
        out.append(f'<text x="0" y="{y + 22}" fill="{SLATE}" font-size="22">{esc(name)}</text>')
        for j, (v, c) in enumerate(((a, AMBER), (b, "#6f86a3"))):
            yy = y + 32 + j * 26
            out.append(
                f'<rect x="0" y="{yy}" width="{v * 7:.0f}" height="20" rx="4" fill="{c}"/>'
                f'<text x="{v * 7 + 10:.0f}" y="{yy + 18}" fill="{FROST}" '
                f'font-size="21">{v}%</text>'
            )
    out.append(
        f'<rect x="0" y="289" width="18" height="18" fill="{AMBER}"/><text x="26" y="305" '
        f'fill="{SLATE}" font-size="21">later-frozen</text><rect x="170" y="289" width="18" '
        f'height="18" fill="#6f86a3"/><text x="196" y="305" fill="{SLATE}" font-size="21">'
        "matched (Set B)</text>"
    )
    return f'<svg width="480" height="314">{"".join(out)}</svg>'


def stacked(parts: list[tuple[float, str, str]], total: float) -> str:
    out, x = [], 0.0
    for v, c, _ in parts:
        w = 480 * v / total
        out.append(f'<rect x="{x:.1f}" y="0" width="{w:.1f}" height="64" fill="{c}"/>')
        x += w
    for k, (_, c, label) in enumerate(parts):
        out.append(
            f'<rect x="0" y="{96 + k * 40}" width="18" height="18" fill="{c}"/>'
            f'<text x="30" y="{113 + k * 40}" fill="{FROST}" font-size="22">{esc(label)}</text>'
        )
    return f'<svg width="480" height="{96 + len(parts) * 40}">{"".join(out)}</svg>'


def s10() -> str:
    cols = [
        (
            "4.24",
            "the odds ratio: many counterparties in 30 days, 57.5% of later-frozen wallets against "
            "24.2% of matched wallets",
            mini_bars(),
        ),
        (
            "0.2% to 25.0%",
            "of the USDT sent out before the vote appears to reach a service labelled as an "
            "exchange",
            stacked(
                [
                    (0.2, CYAN, "0.2% lower bound"),
                    (24.8, "#4f8fb3", "24.8% more: upper bound"),
                    (75.0, "#26364f", "75.0% unlabelled"),
                ],
                100,
            ),
        ),
        (
            "2 of 61",
            "public votes on the held-out days caught early, scored once after the lock",
            stacked(
                [
                    (2, CYAN, "2 caught early"),
                    (46, "#4f6a8a", "46 missed, though scored"),
                    (2, "#7d93ab", "2 set aside (short history)"),
                    (11, "#26364f", "11 not active"),
                ],
                61,
            ),
        ),
    ]
    cards = "".join(
        '<div class="card" style="flex:1 1 0;min-width:0;padding:30px;display:flex;'
        'flex-direction:column">'
        f'<div class="big ice" style="font-size:76px;line-height:1">{esc(n)}</div>'
        '<div style="font-size:25px;line-height:1.32;margin-top:16px;min-height:132px">'
        f"{esc(t)}</div>"
        f'<div style="margin-top:18px">{chart}</div></div>'
        for n, t, chart in cols
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:255px;bottom:120px;display:flex;'
        f'gap:28px">{cards}</div>'
    )
    return page(10, "Insights", "Three findings that stand out", body, sentence=True)


def s11() -> str:
    days = []
    for d in range(5, 12):
        on = d == 11
        days.append(
            f'<div style="flex:1 1 0;text-align:center;padding:14px 6px;border-radius:16px;'
            f"border:2px {'solid' if on else 'dashed'} {CYAN if on else 'rgba(157,176,200,.40)'};"
            f'background:{"rgba(56,214,245,.12)" if on else "transparent"}">'
            f'<div style="font-size:26px;font-weight:650">{d} Dec</div>'
            f'<div style="font-size:23px;color:{ICE if on else SLATE};margin-top:4px">'
            f"{'Sealed, 18 wallets' if on else 'No list'}</div></div>"
        )
    body = (
        flow_html(
            STATUS, 110, 245, 1700, 380, title_px=27, detail_px=22, states=True, gap=40, pad=20
        )
        + '<div style="position:absolute;left:110px;right:110px;top:660px">'
        f'<div style="font-size:23px;letter-spacing:.16em;text-transform:uppercase;color:{SLATE};'
        'margin-bottom:12px">The live lists so far · Bitcoin block of 11 December pending</div>'
        f'<div style="display:flex;gap:14px">{"".join(days)}</div></div>'
        '<div class="card" style="position:absolute;left:110px;right:110px;top:845px;padding:18px '
        "28px;"
        'font-size:25px;line-height:1.35"><b class="ice">Rerun from raw, 10 December:</b> every '
        "data step "
        "reproduced; retrained on a second laptop, the neural network would be kept over LightGBM "
        '<span class="slate">(exploratory; the Test results stand)</span></div>'
    )
    return page(11, "Where it stands", "Done, running, left", body)


def s12() -> str:
    pages_ = [
        "Live on TRON",
        "Before the vote",
        "The honest count",
        "Does it hold up?",
        "The live trial",
        "The verdict",
    ]
    # an illustration of the dashboard: its six page tabs, transfers streaming by, one freeze
    rng = random.Random(12)
    river = "".join(
        f'<circle cx="{rng.uniform(190, 1320):.0f}" '
        f'cy="{650 + 75 * math.sin(i / 11) + rng.uniform(-30, 30):.0f}" '
        f'r="{rng.uniform(2.5, 6):.1f}" fill="{CYAN}" opacity="{rng.uniform(0.3, 0.9):.2f}"/>'
        for i in range(220)
    )
    bars = "".join(
        f'<rect x="{1430 + i * 46}" y="{870 - h}" width="30" height="{h}" rx="5" fill="{ICE}" '
        f'opacity=".7"/>'
        for i, h in enumerate([70, 110, 88, 150, 120, 180, 140])
    )
    tabs = "".join(
        f'<rect x="{150 + i * 266}" y="380" width="250" height="54" rx="27" '
        f'fill="{"rgba(56,214,245,.25)" if i == 0 else "rgba(143,220,255,.07)"}" stroke="{ICE}" '
        f'stroke-opacity=".4"/><text x="{275 + i * 266}" y="415" fill="{FROST}" font-size="23" '
        f'text-anchor="middle">{esc(p)}</text>'
        for i, p in enumerate(pages_)
    )
    art = (
        f'<svg class="art" width="{W}" height="{H}">{GLOW_DEFS}'
        f'<rect x="110" y="345" width="1700" height="610" rx="28" fill="#06122a" stroke="{ICE}" '
        f'stroke-opacity=".45" stroke-width="2" filter="url(#g2)"/>'
        f'<rect x="110" y="345" width="1700" height="610" rx="28" fill="#071430" stroke="{ICE}" '
        f'stroke-opacity=".35" stroke-width="1.5"/>{tabs}{river}{bars}'
        f'<circle cx="900" cy="650" r="20" fill="{AMBER}" filter="url(#g2)"/>'
        f"{crystal(900, 650, 38, 0, 0.95, '#ffffff', 2.4)}"
        f'<text x="150" y="915" fill="{SLATE}" font-size="23">live · read-only</text></svg>'
    )
    body = (
        art + '<div style="position:absolute;left:110px;top:250px;font-size:44px;font-weight:600;'
        'width:1700px">'
        "The dashboard, live on TRON: six pages, read-only</div>"
    )
    return page(12, "Live demo", "Live demo", body)


def s13() -> str:
    rules = [
        "A freeze is the issuer's decision, not a finding of crime",
        "No score for any wallet never frozen; list entries stay sealed",
    ]
    limits = [
        "The label is a mix: 89.4% of frozen wallets are on none of the four public lists",
        "Precision is a lower bound; the held-out counts are small",
        "The live lists are a demonstration of the method, not a trial",
    ]

    def block(title: str, items: list[str], ic: str, colour: str) -> str:
        rows = "".join(
            f'<div style="display:flex;gap:18px;margin-top:22px;font-size:31px;line-height:1.3">'
            f'<span style="color:{colour};font-weight:700">—</span><span>{esc(t)}</span></div>'
            for t in items
        )
        return (
            f'<div class="card" style="padding:30px 40px 34px;border-left:6px solid {colour}">'
            f'<div style="display:flex;gap:16px;align-items:center">{icon(ic, 46, colour)}'
            '<div style="font-size:26px;letter-spacing:.16em;text-transform:uppercase;'
            f"color:{colour};"
            f'font-weight:700">{title}</div></div>{rows}</div>'
        )

    body = (
        '<div style="position:absolute;left:110px;right:110px;top:250px;display:flex;'
        'flex-direction:column;gap:28px">'
        f"{block('Fair use', rules, 'shield', ICE)}{block('Limits', limits, 'flag', AMBER)}</div>"
    )
    return page(13, "Limits and fair use", "What FrostLine does not claim", body)


def s14() -> str:
    art = (
        f'<svg class="art" width="{W}" height="{H}">{GLOW_DEFS}'
        f"{crystal(960, 540, 300, 0, 0.10)}{crystal(330, 300, 120, 20, 0.22)}"
        f"{crystal(1600, 790, 140, 40, 0.22)}{crystal(1660, 260, 70, 10, 0.2)}"
        f"{crystal(270, 820, 80, 30, 0.2)}</svg>"
    )
    body = (
        art + '<div style="position:absolute;left:0;right:0;top:420px;text-align:center">'
        '<div class="big" style="font-size:190px;line-height:1;letter-spacing:-.01em;'
        'text-shadow:0 0 60px rgba(56,214,245,.65),0 0 120px rgba(56,214,245,.35)">Thank '
        "You</div></div>"
    )
    return page(14, "", "", body, heavy=True, plain=True)


SLIDE_BUILDERS = [s01, s02, s03, s04, s05, s06, s07, s08, s09, s10, s11, s12, s13, s14]


def write_slides() -> list[Path]:
    SLIDES.mkdir(exist_ok=True)
    paths = []
    for n, build in enumerate(SLIDE_BUILDERS, start=1):
        path = SLIDES / f"s{n:02d}.html"
        path.write_text(build() + "\n", encoding="utf-8", newline="\n")
        paths.append(path)
    return paths


def pictures(exe: str, pages: list[Path]) -> list[Path]:
    OUT.mkdir(exist_ok=True)
    out = []
    for p in pages:
        png = OUT / (p.stem + ".png")
        if png.exists():
            png.unlink()
        headless(
            exe,
            f"--window-size={W},{H}",
            "--force-device-scale-factor=1",
            f"--screenshot={png}",
            p.as_uri(),
        )
        with Image.open(png) as im:
            if im.size != (W, H):
                raise SystemExit(f"{png.name} is {im.size}, not {W}x{H}")
        out.append(png)
    return out


# --- the speaker notes: each slide's "Say" in the source ------------------------------------------


def says() -> list[str]:
    text = SOURCE.read_text(encoding="utf-8")
    found = re.findall(r"^## S(\d+)\..*?^\*\*Say:\*\* (.+?)$", text, re.S | re.M)
    notes = [say for _, say in sorted(found, key=lambda f: int(f[0]))]
    if len(notes) != 14:
        raise SystemExit(f"the source gives {len(notes)} slides with a Say, not 14")
    return notes


def messages() -> list[str]:
    text = SOURCE.read_text(encoding="utf-8")
    found = re.findall(r"^## S(\d+)\.[^\n]*\n\n\*\*Message:\*\* (.+?)$", text, re.M)
    return [m for _, m in sorted(found, key=lambda f: int(f[0]))]


# --- GS16's .pptx: Office Open XML, written with the standard library -----------------------

NS = (
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
)
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT = "application/vnd.openxmlformats-officedocument.presentationml"
EMU_W, EMU_H = 12192000, 6858000
GROUP = (
    '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr>'
    '<a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" '
    'cy="0"/>'
    "</a:xfrm></p:grpSpPr>"
)
CLRMAP = (
    '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
    'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" '
    'folHlink="folHlink"/>'
)


def theme(name: str) -> str:
    colours = {
        "dk1": "000000",
        "lt1": "FFFFFF",
        "dk2": "0B1A33",
        "lt2": "EEF6FF",
        "accent1": "38D6F5",
        "accent2": "8FDCFF",
        "accent3": "F5B54A",
        "accent4": "9DB0C8",
        "accent5": "4F8FB3",
        "accent6": "26364F",
        "hlink": "38D6F5",
        "folHlink": "8FDCFF",
    }
    scheme = "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in colours.items())
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    line = '<a:ln w="{w}"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
    font = '<a:latin typeface="Segoe UI"/><a:ea typeface=""/><a:cs typeface=""/>'
    return (
        f'{XML}<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        f'name="{name}">'
        f'<a:themeElements><a:clrScheme name="FrostLine">{scheme}</a:clrScheme>'
        f'<a:fontScheme name="FrostLine"><a:majorFont>{font}</a:majorFont><a:minorFont>{font}'
        f'</a:minorFont></a:fontScheme><a:fmtScheme name="FrostLine"><a:fillStyleLst>{fill * 3}'
        f"</a:fillStyleLst><a:lnStyleLst>{''.join(line.format(w=w) for w in (6350, 12700, 19050))}"
        "</a:lnStyleLst><a:effectStyleLst>"
        + "<a:effectStyle><a:effectLst/></a:effectStyle>"
        * 3
        + f"</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme>"
        "</a:themeElements><a:objectDefaults/><a:extraClrSchemeLst/></a:theme>"
    )


def rels(items: list[tuple[str, str, str]]) -> str:
    body = "".join(f'<Relationship Id="{i}" Type="{t}" Target="{esc(tg)}"/>' for i, t, tg in items)
    return (
        f'{XML}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{body}</Relationships>"
    )


def runs(text: str) -> str:
    return f'<a:p><a:r><a:rPr lang="en-GB" dirty="0"/><a:t>{esc(text)}</a:t></a:r></a:p>'


def write_pptx(pngs: list[Path], notes: list[str], alts: list[str]) -> None:
    n = len(pngs)
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    parts: dict[str, str | bytes] = {}
    over = [
        ("/ppt/presentation.xml", f"{CT}.presentation.main+xml"),
        ("/ppt/slideMasters/slideMaster1.xml", f"{CT}.slideMaster+xml"),
        ("/ppt/slideLayouts/slideLayout1.xml", f"{CT}.slideLayout+xml"),
        ("/ppt/notesMasters/notesMaster1.xml", f"{CT}.notesMaster+xml"),
        ("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
        ("/ppt/theme/theme2.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
        ("/ppt/presProps.xml", f"{CT}.presProps+xml"),
        ("/ppt/viewProps.xml", f"{CT}.viewProps+xml"),
        ("/ppt/tableStyles.xml", f"{CT}.tableStyles+xml"),
        ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml"),
        (
            "/docProps/app.xml",
            "application/vnd.openxmlformats-officedocument.extended-properties+xml",
        ),
    ]
    over += [(f"/ppt/slides/slide{i}.xml", f"{CT}.slide+xml") for i in range(1, n + 1)]
    over += [
        (f"/ppt/notesSlides/notesSlide{i}.xml", f"{CT}.notesSlide+xml") for i in range(1, n + 1)
    ]
    parts["[Content_Types].xml"] = (
        f'{XML}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationship'
        's+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        + "".join(f'<Override PartName="{p}" ContentType="{c}"/>' for p, c in over)
        + "</Types>"
    )
    parts["_rels/.rels"] = rels(
        [
            ("rId1", f"{REL}/officeDocument", "ppt/presentation.xml"),
            (
                "rId2",
                "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-propert"
                "ies",
                "docProps/core.xml",
            ),
            ("rId3", f"{REL}/extended-properties", "docProps/app.xml"),
        ]
    )
    parts["docProps/core.xml"] = (
        f'{XML}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata'
        '/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-'
        'instance">'
        "<dc:title>FrostLine: Early Warning of Issuer Freezes of USDT Wallets on TRON</dc:title>"
        "<dc:creator>FrostLine, Group 2</dc:creator>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{stamp}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{stamp}</dcterms:modified>'
        "</cp:coreProperties>"
    )
    parts["docProps/app.xml"] = (
        f'{XML}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-pr'
        'operties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        f"<PresentationFormat>Widescreen</PresentationFormat><Slides>{n}</Slides><Notes>{n}</Notes>"
        "</Properties>"
    )
    slide_ids = "".join(f'<p:sldId id="{255 + i}" r:id="rId{10 + i}"/>' for i in range(1, n + 1))
    parts["ppt/presentation.xml"] = (
        f'{XML}<p:presentation {NS} saveSubsetFonts="1">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        '<p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst>'
        f'<p:sldIdLst>{slide_ids}</p:sldIdLst><p:sldSz cx="{EMU_W}" cy="{EMU_H}"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )
    parts["ppt/_rels/presentation.xml.rels"] = rels(
        [
            ("rId1", f"{REL}/slideMaster", "slideMasters/slideMaster1.xml"),
            ("rId2", f"{REL}/notesMaster", "notesMasters/notesMaster1.xml"),
            ("rId3", f"{REL}/presProps", "presProps.xml"),
            ("rId4", f"{REL}/viewProps", "viewProps.xml"),
            ("rId5", f"{REL}/theme", "theme/theme1.xml"),
            ("rId6", f"{REL}/tableStyles", "tableStyles.xml"),
        ]
        + [(f"rId{10 + i}", f"{REL}/slide", f"slides/slide{i}.xml") for i in range(1, n + 1)]
    )
    parts["ppt/presProps.xml"] = f"{XML}<p:presentationPr {NS}/>"
    parts["ppt/viewProps.xml"] = (
        f'{XML}<p:viewPr {NS}><p:normalViewPr><p:restoredLeft sz="15620"/>'
        '<p:restoredTop sz="94660"/></p:normalViewPr>'
        '<p:gridSpacing cx="76200" cy="76200"/></p:viewPr>'
    )
    parts["ppt/tableStyles.xml"] = (
        f'{XML}<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/'
        'drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>'
    )
    parts["ppt/theme/theme1.xml"] = theme("FrostLine")
    parts["ppt/theme/theme2.xml"] = theme("FrostLine notes")
    parts["ppt/slideMasters/slideMaster1.xml"] = (
        f'{XML}<p:sldMaster {NS}><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="040A17"/>'
        f"</a:solidFill><a:effectLst/></p:bgPr></p:bg><p:spTree>{GROUP}</p:spTree></p:cSld>{CLRMAP}"
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        '<p:txStyles><p:titleStyle><a:lvl1pPr><a:defRPr sz="4400"/></a:lvl1pPr></p:titleStyle>'
        '<p:bodyStyle><a:lvl1pPr><a:defRPr sz="2800"/></a:lvl1pPr></p:bodyStyle>'
        '<p:otherStyle><a:lvl1pPr><a:defRPr sz="1800"/></a:lvl1pPr></p:otherStyle></p:txStyles>'
        "</p:sldMaster>"
    )
    parts["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = rels(
        [
            ("rId1", f"{REL}/slideLayout", "../slideLayouts/slideLayout1.xml"),
            ("rId2", f"{REL}/theme", "../theme/theme1.xml"),
        ]
    )
    parts["ppt/slideLayouts/slideLayout1.xml"] = (
        f'{XML}<p:sldLayout {NS} type="blank" preserve="1"><p:cSld name="Blank"><p:spTree>{GROUP}'
        "</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>"
    )
    parts["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = rels(
        [("rId1", f"{REL}/slideMaster", "../slideMasters/slideMaster1.xml")]
    )
    parts["ppt/notesMasters/notesMaster1.xml"] = (
        f'{XML}<p:notesMaster {NS}><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/>'
        f"</a:solidFill><a:effectLst/></p:bgPr></p:bg><p:spTree>{GROUP}"
        '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Slide Image Placeholder 1"/><p:cNvSpPr><a:spLocks '
        'noGrp="1" '
        'noRot="1" noChangeAspect="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldImg" '
        'idx="2"/></p:nvPr></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="381000" y="685800"/><a:ext cx="6096000" cy="3429000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr></p:sp>'
        '<p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes Placeholder 2"/><p:cNvSpPr><a:spLocks '
        'noGrp="1"/>'
        '</p:cNvSpPr><p:nvPr><p:ph type="body" sz="quarter" '
        'idx="3"/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm>'
        '<a:off x="685800" y="4343400"/><a:ext cx="5486400" cy="4114800"/></a:xfrm><a:prstGeom '
        'prst="rect">'
        "<a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr "
        'lang="en-GB"/>'
        f"</a:p></p:txBody></p:sp></p:spTree></p:cSld>{CLRMAP}"
        '<p:notesStyle><a:lvl1pPr marL="0" algn="l" defTabSz="914400" rtl="0" eaLnBrk="1" '
        'latinLnBrk="0" '
        'hangingPunct="1"><a:defRPr sz="1400" kern="1200"><a:solidFill><a:schemeClr '
        'val="tx1"/></a:solidFill>'
        '<a:latin typeface="+mn-lt"/><a:ea typeface="+mn-ea"/><a:cs typeface="+mn-cs"/></a:defRPr>'
        "</a:lvl1pPr></p:notesStyle></p:notesMaster>"
    )
    parts["ppt/notesMasters/_rels/notesMaster1.xml.rels"] = rels(
        [("rId1", f"{REL}/theme", "../theme/theme2.xml")]
    )
    for i, (png, note, alt) in enumerate(zip(pngs, notes, alts, strict=True), start=1):
        parts[f"ppt/media/image{i}.png"] = png.read_bytes()
        parts[f"ppt/slides/slide{i}.xml"] = (
            f"{XML}<p:sld {NS}><p:cSld><p:spTree>{GROUP}<p:pic><p:nvPicPr>"
            f'<p:cNvPr id="2" name="Slide {i}" descr="{esc(alt)}"/><p:cNvPicPr><a:picLocks '
            'noChangeAspect="1"/>'
            "</p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip "
            'r:embed="rId2"/><a:stretch><a:fillRect/>'
            f'</a:stretch></p:blipFill><p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{EMU_W}" '
            f'cy="{EMU_H}"/>'
            '</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic></p:spTree>'
            "</p:cSld>"
            "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>"
        )
        parts[f"ppt/slides/_rels/slide{i}.xml.rels"] = rels(
            [
                ("rId1", f"{REL}/slideLayout", "../slideLayouts/slideLayout1.xml"),
                ("rId2", f"{REL}/image", f"../media/image{i}.png"),
                ("rId3", f"{REL}/notesSlide", f"../notesSlides/notesSlide{i}.xml"),
            ]
        )
        parts[f"ppt/notesSlides/notesSlide{i}.xml"] = (
            f"{XML}<p:notes {NS}><p:cSld><p:spTree>{GROUP}"
            '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Slide Image Placeholder '
            '1"/><p:cNvSpPr><a:spLocks noGrp="1" '
            'noRot="1" noChangeAspect="1"/></p:cNvSpPr><p:nvPr><p:ph '
            'type="sldImg"/></p:nvPr></p:nvSpPr>'
            "<p:spPr/></p:sp>"
            '<p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes Placeholder 2"/><p:cNvSpPr><a:spLocks '
            'noGrp="1"/>'
            '</p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/><p:txBody>'
            "<a:bodyPr/>"
            f"<a:lstStyle/>{runs(note)}</p:txBody></p:sp></p:spTree></p:cSld>"
            "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>"
        )
        parts[f"ppt/notesSlides/_rels/notesSlide{i}.xml.rels"] = rels(
            [
                ("rId1", f"{REL}/notesMaster", "../notesMasters/notesMaster1.xml"),
                ("rId2", f"{REL}/slide", f"../slides/slide{i}.xml"),
            ]
        )
    tmp = PPTX.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", parts.pop("[Content_Types].xml"))
        for name, data in parts.items():
            z.writestr(name, data)
    os.replace(tmp, PPTX)
    print(f"{PPTX.name}: {n} slides, {PPTX.stat().st_size:,} bytes")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--browser", help="Edge or Chrome to use (found by itself when left out)")
    ap.add_argument("--only", choices=("pdf", "slides"), help="build one of the two")
    args = ap.parse_args(argv)
    exe = browser(args.browser)
    if args.only in (None, "pdf"):
        write_figures()
        build_pdf(exe)
    if args.only in (None, "slides"):
        notes, alts = says(), messages()
        pngs = pictures(exe, write_slides())
        write_pptx(pngs, notes, alts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
