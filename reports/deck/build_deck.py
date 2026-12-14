"""FrostLine's deck (list GS, items GS15 and GS16): the PDF source for NotebookLM, and a sample
deck in which every slide is one picture.

    uv run --all-extras python reports/deck/build_deck.py [--browser PATH] [--only pdf|slides]

- GS15: draws the source's flowcharts and charts (figures/*.svg), turns
  FrostLine-Presentation-Source.md into HTML, and prints it to FrostLine-Presentation-Source.pdf
  with a headless Edge or Chrome.
- GS16: writes each slide as one HTML page (slides/s01.html to s12.html), saves it as a
  1920x1080 picture with the same browser (out/, not in git), and puts the 12 pictures into
  FrostLine-Final-Deck-sample.pptx at the repository's root (not in git), with each slide's
  "Say", the live demo's cues and "If asked" from the source in its speaker notes. No
  transitions or animations.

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


# --- the flowcharts and diagrams, in the order of the source -------------------------------------


@dataclass(frozen=True)
class Step:
    title: str
    detail: str
    icon: str = ""
    state: str = ""  # for the status timeline: done, running or left


@dataclass(frozen=True)
class Move:
    """One step of the solution (S3): its name, what it does, and why."""

    name: str
    what: str
    why: str
    icon: str


@dataclass(frozen=True)
class Part:
    """One part of the architecture (S5): its name, what it does or holds, and its tools."""

    name: str
    does: str
    tools: str
    icon: str


# S3: the five steps, in the order the speaker tells them
IDEA = ("The idea:", "score each wallet by how closely it resembles wallets Tether froze before")
SOLUTION = [
    Move(
        "Collect",
        "Freezes, public votes and USDT transfers",
        "Public data: anyone can check it",
        "data",
    ),
    Move(
        "Compare",
        "Later-frozen wallets beside matched wallets",
        "Alike in activity and size, so behaviour stands out",
        "compare",
    ),
    Move(
        "Learn",
        "Models compared on past months; LightGBM kept",
        "The choice is made before the Test",
        "model",
    ),
    Move(
        "Lock, then test",
        "Every rule fixed, then the Test scored once",
        "No rule can change after the result",
        "lock",
    ),
    Move(
        "Warn",
        "One sealed list a day, stamped on Bitcoin",
        "Sealed first, then checked 30 days later",
        "seal",
    ),
]
SEALING = [
    Step("Screen", "The wallets that moved the most USDT in 7 days", "filter"),
    Step("Score", "With the locked model", "target"),
    Step("Salt", "A random value for each entry", "salt"),
    Step("Merkle root", "One fingerprint for the whole list", "tree"),
    Step("Stamp", "Root published, stamped on Bitcoin", "chain"),
    Step("Reveal", "An entry only if Tether freezes the wallet", "eye"),
]
# S5: the system as built, as three paths from the public data to the dashboard (interim report,
# section 3.8 and its table of tools; pyproject.toml; dashboard/package.json;
# pipelines/definitions.py; src/frostline/ai/notes.py; src/frostline/live/service.py)
SOURCES = (
    Part("BigQuery", "USDT transfers", "", "transfer"),
    Part("Sanctions lists", "OFAC, UK, EU, NBCTF", "", "scale"),
    Part("Zenodo", "Published benchmark", "", "doc"),
    Part("TronGrid", "Votes and freezes", "", "chain"),
)
STUDY = (
    Part("Ingest", "Raw files kept, checked and fingerprinted", "Pandera, SHA-256", "data"),
    Part(
        "Pipeline",
        "Registry, matching, features; a failed check stops it",
        "Dagster, Polars",
        "flow",
    ),
    Part("Model", "LightGBM kept, then every rule locked", "LightGBM, MLflow", "lock"),
    Part(
        "Daily list", "Scored, sealed and stamped on Bitcoin", "Merkle tree, OpenTimestamps", "seal"
    ),
)
EXPLAIN = Part(
    "AI case notes",
    "Three agents draft a note on a frozen wallet; a person approves it",
    "LangGraph,\nQwen on Ollama",
    "spark",
)
LIVE = Part(
    "Live service",
    "Votes, freezes and transfer counts, as they happen",
    "Server-Sent Events",
    "bolt",
)
PATHS = ("Study path", "Explain path", "Live path")
HANDOVER = "facts on frozen wallets"  # what the pipeline passes to the AI agents
SHOWN = ("Results and sealed lists", "Approved notes", "Live feed")  # what each path gives
SERVED = "React, TypeScript; served by FastAPI"
CHECKS = ("pytest", "Ruff", "pre-commit hooks", "GitHub Actions CI", "pinned lock files")
# S7: the six strands of the review (interim report, section 2): each strand with two of its
# works, what the strand showed, and what FrostLine takes from it
STRANDS = (
    (
        "Monitoring and blockchain forensics",
        "Axelsson, 2000; Bank Policy Institute, 2018",
        "When the event is rare, most alarms are wrong",
        "Right and wrong warnings counted at the network's real scale",
    ),
    (
        "TRON and stablecoins",
        "Mao et al., 2025; Li et al., 2025",
        "TRON is little studied, and its labels are tags or mixed lists",
        "A freeze registry built from Tether's own contract events",
    ),
    (
        "Freezes as enforcement",
        "BlockSec, 2025; Wu et al., 2026",
        "Freezes come late: most of the money has already left",
        "Warn early: from 90 days to 1 hour before the public vote",
    ),
    (
        "Early warning of frozen wallets",
        "Muhammad et al., 2026; FreezeCheck, 2026",
        "Freeze labels can be learned, with data up to the freeze",
        "Their benchmark rebuilt, then re-tested before the vote",
    ),
    (
        "Honest evaluation of machine learning",
        "Kapoor & Narayanan, 2023; Hofman et al., 2023",
        "Leaked future data and after-the-fact choices inflate results",
        "14 leakage checks; rules locked before any Test score",
    ),
    (
        "Planted transfers and sealing",
        "Tsuchiya et al., 2025; Gracia, 2026",
        "Anyone can write into a wallet's history; a forecast can be sealed",
        "A planted-payment test; daily lists sealed on Bitcoin",
    ),
)
STRAND_HEADS = ("37 works, six strands", "What it showed", "What FrostLine takes from it")
GAP = (
    "The gap:",
    "no test, under rules fixed in advance, of whether a warning before the public vote is "
    "useful at the network's real scale",
)
# S6: the five research questions (interim report, section 1.4; unchanged since the proposal), what
# we did to answer each, and its answer in one word and one line
FINDINGS = (
    (
        "RQ1",
        "compare",
        "How different are later-frozen wallets before the freeze?",
        "Compared their behaviour with matched wallets",
        "Clearly",
        "Most features differ from matched wallets",
    ),
    (
        "RQ2",
        "clock",
        "How early do the differences show?",
        "Scored them from 90 days to 1 hour before the vote",
        "90 days",
        "before the vote, the signal is already there",
    ),
    (
        "RQ3",
        "flag",
        "Do they match documented red flags?",
        "Checked red flags and transfer networks",
        "Some",
        "Bursts of transfers and many counterparties",
    ),
    (
        "RQ4",
        "scale",
        "How much of the signal is sanctions?",
        "Matched freezes to four public lists; trained without them",
        "Little",
        "At most about 1 in 10 frozen wallets is on a public list",
    ),
    (
        "RQ5",
        "route",
        "How much value reaches an apparent off‑ramp?",
        "Followed the USDT they sent out before the vote",
        "Unclear",
        "Three quarters of the USDT goes to wallets with no label",
    ),
)
FINDING_HEADS = ("The question", "What we did", "What we found")
BOTTOM_LINE = (
    "The bottom line",
    "As a ranking, the model beats simple rules.",
    "As an alarm at the network's real scale, it does not yet.",
    "Tested once, under rules locked in advance. Questions unchanged since the proposal.",
)
# S8's first chart: how often a later-frozen wallet ranks above a matched one, in 100, for the
# model and for the strongest single number (reports/tables.md, Table 5)
LEAD = (
    ("90 days", 84.9, 74.0),
    ("60 days", 83.4, 73.8),
    ("30 days", 84.5, 74.5),
    ("14 days", 84.6, 75.0),
    ("7 days", 85.1, 75.3),
    ("3 days", 85.2, 75.8),
    ("1 day", 87.2, 78.2),
    ("1 hour", 87.6, 78.9),
)
# S9's timeline: each period's name, its dates, its drawn width, and when it was used
PERIODS = [
    ("Learn", "Jul 2024 to Sep 2025", 500, "before"),
    ("Tune", "Oct to Dec 2025", 210, "before"),
    ("Test", "Jan to Oct 2026", 450, "after"),
    ("Held-out days", "1 Nov to 4 Dec 2026", 290, "after"),
    ("Live lists", "to 14 Dec 2026", 250, "live"),
]
# S10: where the project stands, as a timeline (progress.md, sections 3, 8 and 10)
STATUS = [
    Step("Data, registry, features", "1 and 2 December", "registry", "done"),
    Step("Rules locked, Test scored", "5 December", "lock", "done"),
    Step("Studies and checks", "Held-out days, rerun\n10 December", "target", "done"),
    Step("Dashboard", "Six pages\n11 December", "screen", "done"),
    Step(
        "Daily sealed lists",
        "One a day\nto 14 December\nJudged after 30 days",
        "seal",
        "running",
    ),
    Step("Final report", "After the talk", "doc", "left"),
]
STATE_WORDS = {"done": "Done", "running": "Running", "left": "To do"}

# S12: what can follow the course (Kartik, 14 December 2026): one path of three steps, each
# started only once the one before it has passed, and what waits. Options, not results.
NEXT_PATH = [
    (
        "Now",
        "doc",
        "Write the research paper",
        (
            "Our final report becomes the paper",
            "A preprint first, then peer review",
            "Once the last list is judged, in January 2027",
        ),
    ),
    (
        "Next",
        "target",
        "Run a real trial",
        (
            "Every active wallet, every day, not 3,000",
            "Find out why wallets are frozen",
            "Rules locked in advance, as before",
        ),
    ),
    (
        "Only if step 2 passes",
        "people",
        "Pilot with a compliance team",
        (
            "A review aid for an exchange or the issuer",
            "People decide; it never blocks anyone on its own",
            "A legal review first: it would score wallets never frozen",
        ),
    ),
]
NOT_NOW = (
    "Not now: selling it as a product, to Tether or anyone else",
    (
        "Most warnings are wrong: 4.4 in 1,000 were right",
        "Tether already works with Chainalysis: a task force announced on 12 November 2026",
        "One data source's licence forbids commercial use",
    ),
)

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
    "chain": '<rect x="3" y="17" width="24" height="14" rx="7"/><rect x="21" y="17" width="24" '
    'height="14" rx="7"/>',
    "transfer": '<path d="M8 16h30M31 9l7 7-7 7"/><path d="M40 32H10M17 25l-7 7 7 7"/>',
    "snow": '<path d="M24 5v38M7.5 14.5l33 19M7.5 33.5l33-19"/><path d="M19 9l5 4 5-4M19 39l5-4 '
    '5 4"/>',
    "repeat": '<path d="M39 19A16 16 0 0 0 10 15M9 29a16 16 0 0 0 29 4"/><path d="M9 7v8h8M39 '
    '41v-8h-8"/>',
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
    "api": '<path d="M16 14L6 24l10 10M32 14l10 10-10 10M27 9l-6 30"/>',
    "bolt": '<path d="M27 4L10 27h13l-3 17 18-24H25z"/>',
    "spark": '<path d="M24 5l4 13 13 4-13 4-4 13-4-13-13-4 13-4z"/><path d="M39 5v8M35 9h8"/>',
    "doc": '<path d="M12 5h17l9 9v29H12z"/><path d="M29 5v9h9M18 24h14M18 31h14M18 38h9"/>',
    "hash": '<path d="M19 6l-4 36M33 6l-4 36M8 17h34M6 31h34"/>',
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
                word = STATE_WORDS[s.state].upper()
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


def palette(dark: bool) -> dict[str, str]:
    """The colours of a figure: on the slides' dark navy, or on the PDF's white paper."""
    if dark:
        return {
            "panel": "#0c1f3e",
            "panel_op": "0.78",
            "edge": ICE,
            "edge_op": "0.36",
            "box": "#112b52",
            "box_op": "0.85",
            "box_edge": ICE,
            "box_edge_op": "0.26",
            "num_fill": CYAN,
            "num_fill_op": "0.16",
            "num_edge": CYAN,
            "num_text": FROST,
            "title": FROST,
            "note": SLATE,
            "tool": "#b9cce2",
            "icon": CYAN,
            "arrow": CYAN,
            "key": ICE,
            "text": FROST,
            "muted": SLATE,
            "before": ICE,
            "before_op": "0.16",
            "after": CYAN,
            "after_op": "0.30",
            "live": CYAN,
            "live_op": "0.55",
            "amber": AMBER,
            "other": "#6f86a3",
            "dim": "#3a5479",
            "lit": CYAN,
        }
    return {
        "panel": "#f4f9fd",
        "panel_op": "1",
        "edge": PAPER["edge"],
        "edge_op": "0.55",
        "box": "#ffffff",
        "box_op": "1",
        "box_edge": "#9cc6de",
        "box_edge_op": "1",
        "num_fill": PAPER["num"],
        "num_fill_op": "1",
        "num_edge": PAPER["num"],
        "num_text": "#ffffff",
        "title": PAPER["title"],
        "note": PAPER["text"],
        "tool": PAPER["text"],
        "icon": PAPER["edge"],
        "arrow": PAPER["arrow"],
        "key": PAPER["edge"],
        "text": PAPER["title"],
        "muted": PAPER["text"],
        "before": "#cfe8f5",
        "before_op": "1",
        "after": "#8ccbe6",
        "after_op": "1",
        "live": PAPER["edge"],
        "live_op": "1",
        "amber": PAPER["amber"],
        "other": "#7d93ab",
        "dim": PAPER["dim"],
        "lit": "#0d6e94",
    }


def put(
    lines: list[str],
    x: float,
    y: float,
    size: int,
    colour: str,
    weight: int = 400,
    step: int = 7,
) -> str:
    """Lines of text one under the other; y is the top of the first one."""
    return "".join(
        f'<text x="{x:.1f}" y="{y + k * (size + step) + size * 0.9:.1f}" font-size="{size}" '
        f'font-weight="{weight}" fill="{colour}">{esc(line)}</text>'
        for k, line in enumerate(lines)
    )


def deep(lines: list[str], size: int, step: int = 7) -> float:
    return len(lines) * (size + step)


def badge(n: int, x: float, y: float, p: dict[str, str], r: int = 20) -> str:
    """A step's number in a circle; x and y are its left and top."""
    return (
        f'<circle cx="{x + r:.1f}" cy="{y + r:.1f}" r="{r}" fill="{p["num_fill"]}" '
        f'fill-opacity="{p["num_fill_op"]}" stroke="{p["num_edge"]}" stroke-width="2"/>'
        f'<text x="{x + r:.1f}" y="{y + r + 8:.1f}" font-size="22" font-weight="700" '
        f'fill="{p["num_text"]}" text-anchor="middle">{n}</text>'
    )


def glyph(name: str, x: float, y: float, size: float, colour: str) -> str:
    return (
        f'<g transform="translate({x:.1f} {y:.1f}) scale({size / 48:.3f})" fill="none" '
        f'stroke="{colour}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">'
        f"{ICONS[name]}</g>"
    )


def panel(x: float, y: float, w: float, h: float, p: dict[str, str], r: int = 22) -> str:
    return (
        f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{w - 2:.1f}" height="{h - 2:.1f}" rx="{r}" '
        f'fill="{p["panel"]}" fill-opacity="{p["panel_op"]}" stroke="{p["edge"]}" '
        f'stroke-opacity="{p["edge_op"]}" stroke-width="2"/>'
    )


def box(x: float, y: float, w: float, h: float, p: dict[str, str]) -> str:
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="16" '
        f'fill="{p["box"]}" fill-opacity="{p["box_op"]}" stroke="{p["box_edge"]}" '
        f'stroke-opacity="{p["box_edge_op"]}" stroke-width="1.5"/>'
    )


def arrow(x1: float, y1: float, x2: float, y2: float, colour: str, dashed: bool = False) -> str:
    """A level arrow to the right, or an upright one down, with an open head."""
    dash = ' stroke-dasharray="9 9"' if dashed else ""
    x3, y3 = (x2 - 10, y2 + 10) if y1 == y2 else (x2 + 10, y2 - 10)
    return (
        f'<g fill="none" stroke="{colour}" stroke-width="4" stroke-linecap="round" '
        f'stroke-linejoin="round"><path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}"{dash}/>'
        f'<path d="M{x2 - 10:.1f} {y2 - 10:.1f}L{x2:.1f} {y2:.1f}L{x3:.1f} {y3:.1f}"/></g>'
    )


def svg_solution(dark: bool) -> str:
    """S3: the five steps from left to right, each with what it does and why."""
    p = palette(dark)
    wide, gap, pad, n = 1700, 40, 24, len(SOLUTION)
    col = (wide - gap * (n - 1)) / n
    room = col - 2 * pad
    name_px, what_px, why_px, tag_px, name_y = 37, 29, 27, 21, 124
    laid = [
        (wrap(m.name, name_px, room, True), wrap(m.what, what_px, room), wrap(m.why, why_px, room))
        for m in SOLUTION
    ]
    what_y = name_y + max(deep(a, name_px) for a, _, _ in laid) + 14
    rule_y = what_y + max(deep(b, what_px, 9) for _, b, _ in laid) + 26
    why_y = rule_y + 30 + tag_px + 16
    high = why_y + max(deep(c, why_px, 9) for _, _, c in laid) + 26
    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide}" height="{high:.0f}" '
        f'viewBox="0 0 {wide} {high:.0f}" font-family="{FONT}">'
    ]
    for i, (m, (name, what, why)) in enumerate(zip(SOLUTION, laid, strict=True)):
        x = i * (col + gap)
        left = x + pad
        o.append(panel(x, 0, col, high, p, 26))
        o.append(badge(i + 1, left, 36, p, 25))
        o.append(glyph(m.icon, x + col - pad - 60, 31, 60, p["icon"]))
        o.append(put(name, left, name_y, name_px, p["title"], 700))
        o.append(put(what, left, what_y, what_px, p["text"], step=9))
        o.append(
            f'<path d="M{left:.1f} {rule_y:.1f}H{x + col - pad:.1f}" stroke="{p["edge"]}" '
            f'stroke-opacity="{p["edge_op"]}" stroke-width="2"/>'
            f'<text x="{left:.1f}" y="{rule_y + 30 + tag_px * 0.9:.1f}" font-size="{tag_px}" '
            f'font-weight="700" letter-spacing="3" fill="{p["icon"]}">WHY</text>'
        )
        o.append(put(why, left, why_y, why_px, p["tool"], step=9))
        if i < n - 1:
            o.append(arrow(x + col + 7, high / 2, x + col + gap - 7, high / 2, p["arrow"]))
    o.append("</svg>")
    return "\n".join(o)


def svg_architecture(dark: bool) -> str:
    """S5: the public data on the left, the dashboard on the right, and the three paths between
    them; under all of it, the checks. The numbers are the order in which the speaker tells it.
    Text is measured, so nothing spills."""
    p = palette(dark)
    wide, left_w, right_w, gap, pad = 1700, 262, 268, 50, 18
    mid, mid_w = left_w + gap, wide - left_w - right_w - 2 * gap
    end = wide - right_w
    name_px, does_px, tool_px, tag_px, between = 28, 23, 22, 20, 34
    # the study path's four boxes, all as tall as the fullest one
    cell = (mid_w - 2 * pad - 3 * between) / 4
    room = cell - 32
    laid = [
        (
            wrap(s.name, name_px, room, True),
            wrap(s.does, does_px, room),
            wrap(s.tools, tool_px, room),
        )
        for s in STUDY
    ]
    does_y = 16 + 40 + 14 + max(deep(a, name_px) for a, _, _ in laid) + 6
    tools_y = does_y + max(deep(b, does_px) for _, b, _ in laid) + 14
    cell_h = tools_y + max(deep(c, tool_px) for _, _, c in laid) + 12
    cells_y = 58
    study_h = cells_y + cell_h + pad
    slim = 116
    explain_y = study_h + 50
    live_y = explain_y + slim + 26
    high = live_y + slim
    bar_y, bar_h = high + 30, 60
    total = bar_y + bar_h + 2
    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide}" height="{total:.0f}" '
        f'viewBox="0 0 {wide} {total:.0f}" font-family="{FONT}">'
    ]

    def tag(text: str, x: float, y: float) -> str:
        return (
            f'<text x="{x:.1f}" y="{y + tag_px * 0.9:.1f}" font-size="{tag_px}" font-weight="700" '
            f'letter-spacing="3" fill="{p["icon"]}">{esc(text.upper())}</text>'
        )

    # 1: the public data; its last box stands at the height of the live path it feeds
    o.append(panel(0, 0, left_w, high, p))
    o.append(badge(1, 16, 16, p))
    o.append(put(["Public data"], 68, 20, name_px, p["title"], 700))
    tops = cells_y + 14
    each = (live_y - 26 - tops - 2 * 14) / 3
    places = [(tops + k * (each + 14), each) for k in range(3)] + [(live_y + 8, slim - 16)]
    for s, (y, h) in zip(SOURCES, places, strict=True):
        o.append(box(14, y, left_w - 28, h, p))
        does = wrap(s.does, tool_px, left_w - 28 - 30)
        block = 34 + 8 + deep(does, tool_px)
        ty = y + (h - block) / 2 + 2
        o.append(glyph(s.icon, 28, ty, 32, p["icon"]))
        o.append(put([s.name], 70, ty + 3, 25, p["title"], 700))
        o.append(put(does, 29, ty + 34 + 8, tool_px, p["tool"]))

    # 2 to 5: the study path
    o.append(panel(mid, 0, mid_w, study_h, p))
    o.append(tag(PATHS[0], mid + pad + 4, 22))
    for k, (s, (name, does, tools)) in enumerate(zip(STUDY, laid, strict=True)):
        x = mid + pad + k * (cell + between)
        o.append(box(x, cells_y, cell, cell_h, p))
        o.append(badge(k + 2, x + 16, cells_y + 16, p))
        o.append(glyph(s.icon, x + cell - 16 - 36, cells_y + 18, 36, p["icon"]))
        o.append(put(name, x + 16, cells_y + 70, name_px, p["title"], 700))
        o.append(put(does, x + 16, cells_y + does_y, does_px, p["text"]))
        o.append(put(tools, x + 16, cells_y + tools_y, tool_px, p["key"], 600))
        if k < 3:
            ay = cells_y + cell_h / 2
            o.append(arrow(x + cell + 6, ay, x + cell + between - 6, ay, p["arrow"]))

    # 6 and 7: the explain path and the live path, one slim row each
    for k, (s, y) in enumerate(((EXPLAIN, explain_y), (LIVE, live_y))):
        o.append(panel(mid, y, mid_w, slim, p))
        o.append(badge(6 + k, mid + pad, y + slim / 2 - 20, p))
        o.append(tag(PATHS[1 + k], mid + 76, y + 24))
        o.append(put([s.name], mid + 76, y + 24 + tag_px + 12, name_px, p["title"], 700))
        does = wrap(s.does, does_px + 1, 386)
        o.append(
            put(
                does,
                mid + 320,
                y + (slim - deep(does, does_px + 1)) / 2 + 2,
                does_px + 1,
                p["text"],
            )
        )
        tools = wrap(s.tools, tool_px, mid_w - 800 - pad)
        o.append(
            put(tools, mid + 800, y + (slim - deep(tools, tool_px)) / 2 + 2, tool_px, p["key"], 600)
        )

    # 8: the dashboard, with what each path gives it at that path's height
    o.append(panel(end, 0, right_w, high, p))
    o.append(badge(8, end + 16, 16, p))
    o.append(put(["Dashboard"], end + 68, 20, name_px, p["title"], 700))
    served = wrap(SERVED, tool_px, right_w - 36)
    o.append(put(served, end + 18, 74, tool_px, p["key"], 600))
    top = 74 + deep(served, tool_px) + 14
    shown = [(top, cells_y + cell_h - top), (explain_y + 8, slim - 16), (live_y + 8, slim - 16)]
    for text, name, (y, h) in zip(SHOWN, ("screen", "doc", "bolt"), shown, strict=True):
        o.append(box(end + 14, y, right_w - 28, h, p))
        lines = wrap(text, 25, right_w - 28 - 30 - 46, True)
        o.append(glyph(name, end + 28, y + h / 2 - 17, 34, p["icon"]))
        o.append(put(lines, end + 74, y + (h - deep(lines, 25)) / 2 + 2, 25, p["title"], 700))

    # the arrows: into each path, from the pipeline to the agents, and on to the dashboard
    in_y, out_y = cells_y + cell_h / 2, shown[0][0] + shown[0][1] / 2
    live_mid, explain_mid = live_y + slim / 2, explain_y + slim / 2
    o.append(arrow(left_w + 7, in_y, mid - 7, in_y, p["arrow"]))
    o.append(arrow(left_w + 7, live_mid, mid - 7, live_mid, p["arrow"], dashed=True))
    o.append(arrow(mid + mid_w + 7, out_y, end - 7, out_y, p["arrow"]))
    o.append(arrow(mid + mid_w + 7, explain_mid, end - 7, explain_mid, p["arrow"]))
    o.append(arrow(mid + mid_w + 7, live_mid, end - 7, live_mid, p["arrow"], dashed=True))
    down = mid + pad + cell + between + cell / 2
    o.append(arrow(down, cells_y + cell_h + 6, down, explain_y - 6, p["arrow"]))
    o.append(put([HANDOVER], down + 22, study_h + 12, tool_px, p["tool"]))

    # the checks, under everything
    o.append(panel(0, bar_y, wide, bar_h, p, 18))
    o.append(glyph("shield", 26, bar_y + 12, 36, p["icon"]))
    o.append(
        f'<text x="76" y="{bar_y + 39:.1f}" font-size="25"><tspan font-weight="700" '
        f'fill="{p["key"]}">Checks on every change:</tspan><tspan fill="{p["text"]}"> '
        f"{esc(' · '.join(CHECKS))}</tspan></text>"
    )
    o.append("</svg>")
    return "\n".join(o)


def svg_timeline(dark: bool) -> str:
    """S9: the periods in calendar order as one bar, the lock where the live lists begin, and
    what each part of the bar was used for."""
    p = palette(dark)
    wide, height, bar_y, bar_h = 1700, 304, 112, 72
    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide}" height="{height}" '
        f'viewBox="0 0 {wide} {height}" font-family="{FONT}">',
        GLOW_DEFS if dark else "",
    ]
    x = 0.0
    for name, dates, w, phase in PERIODS:
        fill, op = p[phase], p[phase + "_op"]
        colour = "#ffffff" if (phase == "live" and not dark) else p["text"]
        o.append(
            f'<rect x="{x + 2:.1f}" y="{bar_y}" width="{w - 4:.1f}" height="{bar_h}" rx="12" '
            f'fill="{fill}" fill-opacity="{op}" stroke="{p["edge"]}" '
            f'stroke-opacity="{p["edge_op"]}" stroke-width="1.5"/>'
            f'<text x="{x + w / 2:.1f}" y="{bar_y + 46}" font-size="27" font-weight="700" '
            f'fill="{colour}" text-anchor="middle">{esc(name)}</text>'
            f'<text x="{x + w / 2:.1f}" y="{bar_y + bar_h + 36}" font-size="22" '
            f'fill="{p["muted"]}" text-anchor="middle">{esc(dates)}</text>'
        )
        x += w
    # the lock, on the day the live lists begin
    lx = sum(w for _, _, w, phase in PERIODS if phase != "live")
    glow = ' filter="url(#g2)"' if dark else ""
    o.append(
        f'<line x1="{lx}" y1="74" x2="{lx}" y2="{bar_y + bar_h + 8}" stroke="{p["arrow"]}" '
        'stroke-width="3" stroke-dasharray="7 6"/>'
        f'<circle cx="{lx}" cy="40" r="34" fill="{p["panel"]}" stroke="{p["arrow"]}" '
        f'stroke-width="3"{glow}/>'
        f'<g transform="translate({lx - 20} 20) scale(0.833)" fill="none" stroke="{p["arrow"]}" '
        f'stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round">{ICONS["lock"]}</g>'
        f'<text x="{lx - 52}" y="36" font-size="26" font-weight="700" fill="{p["key"]}" '
        'text-anchor="end">Rules locked on 5 Dec 2026</text>'
        f'<text x="{lx - 52}" y="66" font-size="22" fill="{p["muted"]}" text-anchor="end">'
        "before any Test score; stamped on Bitcoin</text>"
    )
    # what each part of the bar was used for
    split = PERIODS[0][2] + PERIODS[1][2]
    by = bar_y + bar_h + 58
    for a, b, label in (
        (0, split, "Used to build and tune the model"),
        (split, lx, "Scored once, after the lock"),
    ):
        o.append(
            f'<path d="M{a + 6:.1f} {by}v12H{b - 6:.1f}v-12" fill="none" stroke="{p["edge"]}" '
            'stroke-opacity=".8" stroke-width="2"/>'
            f'<text x="{(a + b) / 2:.1f}" y="{by + 44}" font-size="23" fill="{p["text"]}" '
            f'text-anchor="middle">{esc(label)}</text>'
        )
    o.append("</svg>")
    return "\n".join(o)


def chart_pair(dark: bool, w: int) -> tuple[str, float]:
    """S8, second chart (Table 12): many counterparties in the past 30 days, 7 days before the
    vote, in later-frozen wallets and in matched wallets."""
    p = palette(dark)
    rows = [("Later-frozen wallets", 57.5, p["amber"]), ("Matched wallets", 24.2, p["other"])]
    room = w - 96
    o = []
    for k, (name, v, colour) in enumerate(rows):
        y, bar = k * 86, room * v / 60
        o.append(
            f'<text x="0" y="{y + 24}" font-size="22" fill="{p["muted"]}">{esc(name)}</text>'
            f'<rect x="0" y="{y + 36}" width="{bar:.1f}" height="32" rx="6" fill="{colour}"/>'
            f'<text x="{bar + 12:.1f}" y="{y + 61}" font-size="24" font-weight="700" '
            f'fill="{p["text"]}">{v}%</text>'
        )
    return "".join(o), 2 * 86 - 12


def chart_split(dark: bool, w: int) -> tuple[str, float]:
    """S8, third chart (Table 13): where the USDT sent out before the vote went, by value."""
    p = palette(dark)
    parts = [
        (25.0, p["dim"], "25.0%: a named swap or bridge, or a deposit-like wallet"),
        (75.0, p["lit"], "75.0%: wallets with no label"),
    ]
    o, x = [], 0.0
    for v, colour, _ in parts:
        o.append(
            f'<rect x="{x:.1f}" y="0" width="{w * v / 100:.1f}" height="58" fill="{colour}" '
            f'stroke="{p["edge"]}" stroke-opacity="{p["edge_op"]}"/>'
        )
        x += w * v / 100
    y = 100.0
    for _, colour, label in reversed(parts):
        lines = wrap(label, 22, w - 34)
        o.append(f'<rect x="0" y="{y - 18:.1f}" width="20" height="20" rx="4" fill="{colour}"/>')
        for k, line in enumerate(lines):
            o.append(
                f'<text x="32" y="{y + k * 29:.1f}" font-size="22" fill="{p["text"]}">'
                f"{esc(line)}</text>"
            )
        y += len(lines) * 29 + 14
    return "".join(o), y - 14


def chart_lead(dark: bool, w: int) -> tuple[str, float]:
    """S8, first chart (Table 5): how often, in 100, a later-frozen wallet ranks above a matched
    one at the eight moments before the vote, for the model and for the strongest single number.
    The bottom of the plot is the coin toss."""
    p = palette(dark)
    plot, foot, floor, roof = 220, 40, 50, 92
    x0, x1 = 48.0, w - 10.0
    step = (x1 - x0) / (len(LEAD) - 1)

    def at(v: float) -> float:
        return plot - (v - floor) / (roof - floor) * plot

    o = [
        f'<path d="M0 {plot}H{w}" stroke="{p["muted"]}" stroke-opacity=".8" stroke-width="2" '
        f'stroke-dasharray="7 6"/><text x="{w}" y="{plot - 10}" font-size="20" '
        f'fill="{p["muted"]}" text-anchor="end">a coin toss: 50</text>'
    ]
    for k, (name, colour, weight, drop) in enumerate(
        (("FrostLine", p["lit"], 5, -18), ("Strongest single number", p["other"], 4, 34))
    ):
        pts = [(x0 + i * step, at(row[k + 1])) for i, row in enumerate(LEAD)]
        path = "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        o.append(
            f'<path d="M{path}" fill="none" stroke="{colour}" stroke-width="{weight}" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
        for i in (0, len(LEAD) - 1):
            x, y = pts[i]
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{colour}"/>')
        o.append(
            f'<text x="{x0 - 14:.1f}" y="{pts[0][1] + 8:.1f}" font-size="26" font-weight="700" '
            f'fill="{p["text"]}" text-anchor="end">{LEAD[0][k + 1]:.0f}</text>'
        )
        o.append(
            f'<text x="{pts[1][0]:.1f}" y="{pts[1][1] + drop:.1f}" font-size="21" '
            f'fill="{p["text"]}">{esc(name)}</text>'
        )
    for i in range(len(LEAD)):
        o.append(
            f'<path d="M{x0 + i * step:.1f} {plot}v8" stroke="{p["muted"]}" stroke-width="2"/>'
        )
    for x, text, anchor in (
        (x0 - 8, LEAD[0][0], "start"),
        ((x0 + x1) / 2, "before the public vote", "middle"),
        (x1 + 8, LEAD[-1][0], "end"),
    ):
        o.append(
            f'<text x="{x:.1f}" y="{plot + 34}" font-size="21" fill="{p["muted"]}" '
            f'text-anchor="{anchor}">{text}</text>'
        )
    return "".join(o), plot + foot


def svg_insights() -> str:
    """S8's three charts on white paper, for the PDF."""
    colw, gap = 420, 60
    titles = [
        "85 in 100: a later-frozen wallet ranks above a matched one, already 90 days before",
        "57.5% against 24.2%: many counterparties in the past 30 days",
        "75.0%: sent out before the vote to wallets with no label",
    ]
    charts = [chart_lead(False, colw), chart_pair(False, colw), chart_split(False, colw)]
    heads = [wrap(t, 21, colw, bold=True) for t in titles]
    top = max(len(h) for h in heads) * 28 + 22
    height = top + max(h for _, h in charts) + 8
    wide = 3 * colw + 2 * gap
    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {height:.0f}" '
        f'font-family="{FONT}">'
    ]
    for i, (head, (body, _)) in enumerate(zip(heads, charts, strict=True)):
        x = i * (colw + gap)
        for k, line in enumerate(head):
            o.append(
                f'<text x="{x}" y="{24 + k * 28}" font-size="21" font-weight="700" '
                f'fill="{PAPER["title"]}">{esc(line)}</text>'
            )
        o.append(f'<g transform="translate({x} {top})">{body}</g>')
    o.append("</svg>")
    return "\n".join(o)


def write_figures() -> None:
    FIGURES.mkdir(exist_ok=True)
    figures = {
        "solution.svg": svg_solution(dark=False),
        "sealing.svg": svg_flow(SEALING, per_row=3),
        "architecture.svg": svg_architecture(dark=False),
        "timeline.svg": svg_timeline(dark=False),
        "insights.svg": svg_insights(),
        "status.svg": svg_flow(STATUS, per_row=3),
    }
    for old in FIGURES.glob("*.svg"):
        if old.name not in figures:
            old.unlink()
    for name, svg in figures.items():
        (FIGURES / name).write_text(svg + "\n", encoding="utf-8", newline="\n")


# --- GS15's PDF -----------------------------------------------------------------------------------

PDF_CSS = f"""
@page {{ size: A4; margin: 10mm 16mm; }}
body {{ font-family: {FONT}; font-size: 10.1pt; line-height: 1.37; color: #10223a; }}
h1 {{ font-size: 22pt; color: #0d2a4a; margin: 0 0 4pt; }}
h1 + p {{ color: #2f4a66; }}
h2 {{ font-size: 15pt; color: #0d2a4a; border-bottom: 2px solid #2f8fbf; padding-bottom: 3pt;
      margin: 0 0 7pt; break-after: avoid; }}
h1:not(:first-of-type) {{ break-before: page; margin-top: 0; }}
h2 {{ break-before: page; }}
h1 + h2 {{ break-before: avoid; margin-top: 12pt; }}
p {{ margin: 0 0 6pt; }}
p, li {{ break-inside: avoid; }}
p:has(+ ul), p:has(+ ol) {{ break-after: avoid; }}
ul, ol {{ padding-left: 18pt; margin: 0 0 7pt; }}
li {{ margin: 1.5pt 0; }}
code {{ font-family: Consolas, monospace; font-size: 8.8pt; color: #134b6b; }}
strong {{ color: #0d2a4a; }}
img {{ display: block; width: 88%; margin: 3pt auto 6pt; break-inside: avoid; }}
.to {{ white-space: nowrap; }}
.say p {{ margin-bottom: 1.5pt; }}
em {{ color: #1f6fa8; }}
"""


def source_html() -> str:
    text = SOURCE.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "sane_lists"])
    # keep each "->" of the written flowcharts whole at a line break
    body = body.replace("-&gt;", '<span class="to">-&gt;</span>')
    # the words of the talk stand closer together than the rest
    body = re.sub(
        r"<p><strong>Say:</strong>.*?(?=\n<p><strong>|\n<h\d|\Z)",
        lambda m: f'<div class="say">{m[0]}</div>',
        body,
        flags=re.S,
    )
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


# Where no crystal may grow, as left, top, right, bottom: the title, the content and the foot of a
# normal slide; the name, the team and the course on the title slide; the words of the last one.
CLEAR = ((90, 60, 1560, 205), (100, 225, 1820, 990), (90, 1008, 1830, 1062))
CLEAR_TITLE = ((340, 90, 1580, 530), (140, 630, 1780, 830), (450, 960, 1470, 1020))
CLEAR_LAST = ((480, 400, 1440, 640),)


def free(x: float, y: float, r: float, clear: tuple[tuple[int, int, int, int], ...]) -> bool:
    """Whether a crystal at x, y with arms of r stays off the slide's text."""
    return all(
        math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)) >= r for x0, y0, x1, y1 in clear
    )


def frost(
    rng: random.Random, clear: tuple[tuple[int, int, int, int], ...], heavy: bool = False
) -> str:
    """Crystals growing in from the slide's edges, behind no text."""
    parts = []
    for cx, cy in [(0, 0), (W, 0), (0, H), (W, H)]:
        found = 0
        for _ in range(400):
            if found == (3 if heavy else 2):
                break
            x = cx + rng.uniform(-60, 230) * (1 if cx == 0 else -1)
            y = cy + rng.uniform(-60, 200) * (1 if cy == 0 else -1)
            r = rng.uniform(46, 120 if heavy else 92)
            if free(x, y, r, clear):
                found += 1
                parts.append(crystal(x, y, r, rng.uniform(0, 60), rng.uniform(0.10, 0.26)))
    found = 0
    for _ in range(400):
        if found == (6 if heavy else 3):
            break
        x = rng.choice([rng.uniform(10, 120), W - rng.uniform(10, 120)])
        y, r = rng.uniform(200, H - 200), rng.uniform(14, 30)
        if free(x, y, r, clear):
            found += 1
            parts.append(crystal(x, y, r, rng.uniform(0, 60), rng.uniform(0.12, 0.3)))
    return "".join(parts)


def backdrop(
    seed: int, clear: tuple[tuple[int, int, int, int], ...] = CLEAR, heavy: bool = False
) -> str:
    rng = random.Random(seed)
    return (
        f'<svg class="art" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
        '<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%">'
        '<feGaussianBlur stdDeviation="3.2" result="b"/><feMerge><feMergeNode in="b"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
        f"{stars(rng)}{frost(rng, clear, heavy)}</svg>"
    )


def page(
    n: int,
    kicker: str,
    title: str,
    body: str,
    sentence: bool = False,
    clear: tuple[tuple[int, int, int, int], ...] = CLEAR,
) -> str:
    """One slide. The title slide and the last one have no heading and no foot, and more frost;
    a slide that shows a result carries the sentence of plan 10.2 at its foot."""
    plain = not title
    head = (
        "" if plain else (f'<div class="kicker">{n:02d} · {esc(kicker)}</div><h1>{esc(title)}</h1>')
    )
    foot = (
        ""
        if plain
        else (
            '<div class="foot"><span class="sentence">'
            + (esc(SENTENCE) if sentence else "FrostLine · Group 2 · AI in Finance")
            + f"</span><span>{n} / {len(SLIDE_BUILDERS)}</span></div>"
        )
    )
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>FrostLine, slide {n}'
        f'</title><style>{SLIDE_CSS}</style></head><body><div class="slide">'
        f"{backdrop(FROST_SEED[n] * 7919, clear, heavy=plain)}{head}{body}{foot}"
        "</div></body></html>"
    )


def flow_arrow(gap: int) -> str:
    """The arrow between two steps of a flow."""
    return (
        f'<div class="arrow" style="flex-basis:{gap}px"><svg width="{gap - 6}" height="28" '
        f'viewBox="0 0 40 28"><path d="M2 14h30" '
        f'stroke="{CYAN}" stroke-width="3.4" stroke-linecap="round"/><path d="M26 5l11 9-11 9" '
        f'fill="none" stroke="{CYAN}" stroke-width="3.4" stroke-linecap="round" '
        'stroke-linejoin="round"/></svg></div>'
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
    arrow = flow_arrow(gap)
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
            word = STATE_WORDS[s.state]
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


def s_title(n: int) -> str:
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
        f"{crystal(1718, 372, 128, 12, 0.22)}{crystal(196, 350, 104, 40, 0.16)}</svg>"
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
    return page(n, "", "", body, clear=CLEAR_TITLE)


def s_problem(n: int) -> str:
    # money leaves a wallet along the timeline; the wallet freezes after it has gone
    pts = [(1250, 250), (1350, 420), (1150, 590), (1420, 290), (1520, 470), (1300, 600)]
    edges = "".join(
        f'<line x1="1100" y1="430" x2="{x:.0f}" y2="{y:.0f}" stroke="{ICE}" stroke-width="2.2" '
        f'opacity=".35"/>'
        for x, y in pts
    )
    coins = "".join(
        f'<circle cx="{1100 + (x - 1100) * f:.0f}" cy="{430 + (y - 430) * f:.0f}" r="8" '
        f'fill="{CYAN}" '
        f'opacity="{0.9 - f * 0.5:.2f}" filter="url(#g2)"/>'
        for x, y in pts
        for f in (0.45, 0.8)
    )
    nodes = "".join(
        f'<circle cx="{x:.0f}" cy="{y:.0f}" r="20" fill="#0d2342" stroke="{ICE}" '
        f'stroke-width="2.4"/>'
        for x, y in pts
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
        f'<text x="1520" y="808" fill="{SLATE}" font-size="25" text-anchor="middle">public '
        "vote</text>"
        f'<text x="1640" y="808" fill="{AMBER}" font-size="25" text-anchor="middle">'
        "freeze</text>"
    )
    art = (
        f'<svg class="art" width="{W}" height="{H}">{GLOW_DEFS}{edges}{coins}{nodes}'
        f'<circle cx="1100" cy="430" r="34" fill="#0d2342" stroke="{CYAN}" stroke-width="3"/>'
        f'<path d="M1137 416 Q1370 330 1557 422" fill="none" stroke="{SLATE}" stroke-width="2" '
        f'stroke-dasharray="6 9" opacity=".6"/>{frozen}'
        f'<text x="1640" y="546" fill="{SLATE}" font-size="25" text-anchor="middle">the same '
        f"wallet, later</text>{timeline}</svg>"
    )
    body = (
        art + '<div style="position:absolute;left:110px;top:255px;width:860px">'
        '<div class="big ice" style="font-size:150px;line-height:1">US$721M</div>'
        '<div style="font-size:52px;font-weight:600;margin-top:6px">of US$808M</div>'
        f'<div style="font-size:30px;color:{SLATE};margin-top:22px;line-height:1.35">had already '
        'left 151 wallets before Tether froze them <span style="white-space:nowrap">(June 2025; '
        "BlockSec, 2025)</span></div></div>"
        '<div style="position:absolute;left:110px;top:690px;width:840px;font-size:31px;'
        'line-height:1.4">A freeze is the <span class="amber">issuer\'s decision</span>; on TRON, '
        "a public vote comes just before it</div>"
        '<div class="card" style="position:absolute;left:110px;top:820px;width:780px;'
        'padding:22px 30px;font-size:31px;line-height:1.35"><b class="ice">Our question:</b> can '
        "these wallets be told apart earlier, from public data alone?</div>"
    )
    return page(n, "The problem", "Freezes come after the money has moved", body)


def s_solution(n: int) -> str:
    lead, rest = IDEA
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:244px;font-size:37px;'
        f'line-height:1.3"><b class="ice">{esc(lead)}</b> {esc(rest)}</div>'
        f'<div style="position:absolute;left:110px;top:364px">{svg_solution(dark=True)}</div>'
    )
    return page(n, "Our solution", "From past freezes to a daily warning list", body)


def s_novelty(n: int) -> str:
    cards = [
        (
            "target",
            "An honest test",
            "Data cut before the vote; matched wallets; wrong warnings counted at real scale",
        ),
        (
            "lock",
            "Locked in advance",
            "Rules fixed before any Test score; the lock file stamped on Bitcoin",
        ),
        (
            "seal",
            "Sealed daily lists",
            "Sealed before the outcome is known; each warning judged 30 days later",
        ),
    ]
    top = "".join(
        '<div class="card" style="flex:1 1 0;min-width:0;padding:26px 30px">'
        f'<div style="display:flex;gap:18px;align-items:center">{icon(ic, 52, CYAN)}'
        f'<div style="font-size:35px;font-weight:650">{esc(t)}</div></div>'
        f'<div style="font-size:25px;color:{SLATE};margin-top:14px;line-height:1.32">{esc(d)}</div>'
        "</div>"
        for ic, t, d in cards
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:250px;display:flex;gap:28px">'
        f"{top}</div>"
        '<div style="position:absolute;left:110px;right:110px;top:462px;display:flex;'
        'align-items:center;gap:40px">'
        '<div class="card" style="padding:18px 30px;display:flex;align-items:center;gap:26px">'
        '<div class="big ice" style="font-size:54px;line-height:1;white-space:nowrap">0.965 → '
        "0.871</div>"
        f'<div style="font-size:23px;color:{SLATE};line-height:1.3;white-space:nowrap">a published '
        "benchmark's AUROC: as reported, then<br>7 days before the vote, against matched wallets"
        "</div></div>"
        '<div class="ice" style="font-size:30px;font-weight:600">We found no published tool that '
        "does all of these.</div></div>"
        f'<div style="position:absolute;left:110px;top:612px;font-size:24px;letter-spacing:.18em;'
        f"text-transform:uppercase;color:{SLATE}\">How each day's list is sealed</div>"
        + flow_html(SEALING, 110, 656, 1700, 276, title_px=29, detail_px=23, gap=40, pad=20)
    )
    return page(
        n,
        "What is new",
        "The combination is new, and it changes the answer",
        body,
        sentence=True,
    )


def s_architecture(n: int) -> str:
    body = (
        f'<div style="position:absolute;left:110px;top:226px">{svg_architecture(dark=True)}</div>'
    )
    return page(n, "Tech architecture", "Three paths from public data to one dashboard", body)


def s_literature(n: int) -> str:
    cols = "display:grid;grid-template-columns:600px 1fr 64px 1fr;align-items:center"
    heads = (
        f'<div style="{cols};padding:0 26px">'
        + "".join(
            f'<div style="font-size:19px;font-weight:700;letter-spacing:.16em;color:{CYAN};'
            f'text-transform:uppercase">{esc(h)}</div>'
            for h in (STRAND_HEADS[0], STRAND_HEADS[1], "", STRAND_HEADS[2])
        )
        + "</div>"
    )
    rows = "".join(
        f'<div class="card" style="{cols};padding:10px 26px;min-height:84px;box-sizing:border-box;'
        'border-radius:20px"><div style="display:flex;align-items:center;gap:18px">'
        '<div style="flex:0 0 40px;height:40px;border-radius:50%;background:rgba(56,214,245,.16);'
        f"border:1.5px solid {CYAN};font-size:20px;font-weight:700;display:flex;"
        f'align-items:center;justify-content:center">{i + 1}</div><div>'
        f'<div style="font-size:25px;font-weight:650;line-height:1.2">{esc(strand)}</div>'
        f'<div style="font-size:19px;color:{SLATE};margin-top:5px">{esc(works)}</div></div></div>'
        f'<div style="font-size:24px;line-height:1.3;color:#dce9f7;padding-right:12px">'
        f"{esc(showed)}</div>"
        '<div style="display:flex;justify-content:center"><svg width="40" height="28" '
        f'viewBox="0 0 40 28"><path d="M2 14h30" stroke="{CYAN}" stroke-width="3.4" '
        f'stroke-linecap="round"/><path d="M26 5l11 9-11 9" fill="none" stroke="{CYAN}" '
        'stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'
        f'<div style="font-size:24px;line-height:1.3;color:{ICE};font-weight:600">{esc(takes)}'
        "</div></div>"
        for i, (strand, works, showed, takes) in enumerate(STRANDS)
    )
    lead, gap = GAP
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:236px;display:flex;'
        f'flex-direction:column;gap:10px">{heads}{rows}'
        '<div class="card" style="margin-top:12px;padding:20px 34px;font-size:29px;'
        f'line-height:1.36;border-left:6px solid {CYAN}"><b class="cyan">{esc(lead)}</b> '
        f"{esc(gap)}</div></div>"
    )
    return page(n, "Literature review", "What others have shown, and what we build on", body)


def s_findings(n: int) -> str:
    cols = "display:grid;grid-template-columns:150px 500px 420px 1fr;align-items:center"
    rule = "border-left:1.5px solid rgba(143,220,255,.22);padding-left:22px"
    heads = (
        f'<div style="{cols};padding:0 24px">'
        + "".join(
            f'<div style="font-size:19px;font-weight:700;letter-spacing:.16em;color:{CYAN};'
            f'text-transform:uppercase;padding-left:{24 if k >= 2 else 0}px">{esc(h)}</div>'
            for k, h in enumerate(("", *FINDING_HEADS))
        )
        + "</div>"
    )
    rows = "".join(
        f'<div class="card" style="{cols};padding:10px 24px;min-height:92px;box-sizing:border-box;'
        'border-radius:20px"><div style="display:flex;align-items:center;gap:14px">'
        f'<div class="ice" style="font-size:30px;font-weight:700">{q}</div>{icon(ic, 40, CYAN)}'
        '</div><div style="font-size:26px;font-weight:600;line-height:1.25;padding-right:24px">'
        f"{esc(ask)}</div>"
        f'<div style="font-size:23px;line-height:1.3;color:#c9d9ec;padding-right:20px;{rule}">'
        f"{esc(did)}</div>"
        f'<div style="display:flex;align-items:center;gap:18px;{rule}">'
        '<div class="big ice" style="font-size:40px;line-height:1;flex:0 0 170px;'
        f'white-space:nowrap">{esc(word)}</div>'
        f'<div style="font-size:23px;line-height:1.3">{esc(found)}</div></div></div>'
        for q, ic, ask, did, word, found in FINDINGS
    )
    lead, first, second, aside = BOTTOM_LINE
    bottom = (
        '<div class="card" style="margin-top:12px;display:flex;align-items:center;gap:36px;'
        f'padding:22px 36px;border-left:6px solid {CYAN}"><div style="flex:0 0 380px">'
        f'<div style="font-size:22px;font-weight:700;letter-spacing:.16em;color:{CYAN};'
        f'text-transform:uppercase">{esc(lead)}</div>'
        f'<div class="slate" style="font-size:20px;line-height:1.35;margin-top:10px">{esc(aside)}'
        '</div></div><div style="font-size:34px;font-weight:600;line-height:1.36">'
        f"{esc(first)}<br>{esc(second)}</div></div>"
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:236px;display:flex;'
        f'flex-direction:column;gap:10px">{heads}{rows}{bottom}</div>'
    )
    return page(
        n,
        "Research questions and findings",
        "Five questions, and what we found",
        body,
        sentence=True,
    )


def s_data(n: int) -> str:
    data = [
        ("snow", "Freeze and vote events", "TronGrid"),
        ("transfer", "22.2 million USDT transfers", "BigQuery\nJan 2024 to Oct 2026"),
        ("scale", "Sanctions lists and court labels", "OFAC, UK, EU, NBCTF\nTaiwanese courts"),
        ("doc", "The published benchmark", "Zenodo"),
        ("route", "Swap and bridge contracts", "The services' own\ndocuments"),
    ]
    cards = "".join(
        '<div class="card" style="flex:1 1 0;min-width:0;padding:22px 24px 20px">'
        f"{icon(ic, 44, CYAN)}"
        '<div style="font-size:26px;font-weight:650;line-height:1.2;margin-top:12px">'
        f"{esc(a)}</div>"
        f'<div style="font-size:22px;color:{SLATE};margin-top:8px;line-height:1.3;'
        f'white-space:pre-line">{esc(b)}</div>'
        "</div>"
        for ic, a, b in data
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:245px;display:flex;gap:20px">'
        f"{cards}</div>"
        f'<div style="position:absolute;left:110px;top:505px">{svg_timeline(dark=True)}</div>'
        '<div class="card" style="position:absolute;left:110px;right:110px;top:845px;'
        'padding:20px 30px;font-size:27px;line-height:1.4">The label is a freeze: <span '
        'class="amber">the issuer\'s decision</span>. Only data public before the vote are used, '
        "under automated leakage checks.</div>"
    )
    return page(n, "Data and formulation", "Public data, and time kept in order", body)


def s_insights(n: int) -> str:
    cols = [
        (
            "85 in 100",
            "times, already 90 days before the vote, the model ranks a later-frozen wallet above "
            "a matched one",
            chart_lead(True, 480),
        ),
        (
            "57.5%",
            "of later-frozen wallets had many counterparties in the past 30 days, against 24.2% "
            "of matched wallets",
            chart_pair(True, 480),
        ),
        (
            "75.0%",
            "of the USDT they sent out before the vote went to wallets with no label",
            chart_split(True, 480),
        ),
    ]
    cards = "".join(
        '<div class="card" style="flex:1 1 0;min-width:0;padding:34px 30px 30px;display:flex;'
        'flex-direction:column">'
        f'<div class="big ice" style="font-size:78px;line-height:1">{esc(n)}</div>'
        '<div style="font-size:27px;line-height:1.34;margin-top:20px;min-height:150px">'
        f"{esc(t)}</div>"
        f'<svg width="480" height="{h:.0f}" style="margin-top:24px;overflow:visible">'
        f"{GLOW_DEFS}{chart}</svg></div>"
        for n, t, (chart, h) in cols
    )
    body = (
        '<div style="position:absolute;left:110px;right:110px;top:250px;height:640px;display:flex;'
        f'gap:28px">{cards}</div>'
    )
    return page(n, "Insights", "Three findings that stand out", body, sentence=True)


def s_status(n: int) -> str:
    def line(ic: str, lead: str, rest: str, aside: str = "") -> str:
        tail = f' <span class="slate">{esc(aside)}</span>' if aside else ""
        return (
            '<div class="card" style="padding:22px 30px;display:flex;gap:22px;align-items:center;'
            f'font-size:27px;line-height:1.35">{icon(ic, 46, CYAN)}<div><b class="ice">'
            f"{esc(lead)}</b> {esc(rest)}{tail}</div></div>"
        )

    body = (
        flow_html(
            STATUS, 110, 255, 1700, 330, title_px=27, detail_px=22, states=True, gap=40, pad=20
        )
        + '<div style="position:absolute;left:110px;right:110px;top:640px;display:flex;'
        'flex-direction:column;gap:24px">'
        + line(
            "seal",
            "Live lists:",
            "publishing began on 11 December; none on 5 to 10 or 12 December, each day "
            "logged and never filled in later",
        )
        + line(
            "repeat",
            "Rerun from raw on a second laptop:",
            "every data step reproduced; the close model choice came out differently",
            "(exploratory)",
        )
        + "</div>"
    )
    return page(n, "Where it stands", "Done, running, still to do", body)


def s_limits(n: int) -> str:
    rules = [
        "A freeze is the issuer's decision, not a finding of crime",
        "No score is shown for any wallet that was never frozen",
    ]
    limits = [
        "The label is a mix: 89.4% of frozen wallets are on none of the four public lists",
        "Most warnings are wrong at real scale: 4.4 in 1,000 were right, a lower bound",
        "The free API quota limits the daily screen to 3,000 wallets",
        "The live lists are a demonstration of the method, not a trial",
    ]

    def block(title: str, items: list[str], ic: str, colour: str) -> str:
        rows = "".join(
            f'<div style="display:flex;gap:18px;margin-top:18px;font-size:30px;line-height:1.3">'
            f'<span style="color:{colour};font-weight:700">—</span><span>{esc(t)}</span></div>'
            for t in items
        )
        return (
            f'<div class="card" style="padding:28px 40px 32px;border-left:6px solid {colour}">'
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
    return page(n, "Limits and fair use", "What FrostLine does not claim", body, sentence=True)


def s_next(n: int) -> str:
    tags = (CYAN, ICE, SLATE)  # now, next, only if step 2 passes
    looks = (
        f"border-color:{CYAN};box-shadow:0 0 60px rgba(56,214,245,.30);",
        "",
        "border-style:dashed;background:rgba(10,24,48,.35);",
    )
    cells = []
    for i, (tag, ic, title, lines) in enumerate(NEXT_PATH):
        rows = "".join(
            '<div style="display:flex;gap:14px;margin-top:12px;font-size:24px;line-height:1.3;'
            f'color:#dce9f7"><span style="color:{tags[i]};font-weight:700">—</span>'
            f"<span>{esc(t)}</span></div>"
            for t in lines
        )
        cells.append(
            f'<div class="step card" style="{looks[i]}padding:26px 26px 24px">'
            f'<div class="head"><div class="num">{i + 1}</div>{icon(ic, 46, ICE)}</div>'
            '<div style="font-size:21px;letter-spacing:.14em;text-transform:uppercase;'
            f'color:{tags[i]};font-weight:700;margin-bottom:8px">{esc(tag)}</div>'
            f'<div class="t">{esc(title)}</div>{rows}</div>'
        )
    head, reasons = NOT_NOW
    items = "".join(
        '<div style="display:flex;gap:16px;font-size:27px;line-height:1.3">'
        f'<span style="color:{AMBER};font-weight:700">—</span><span>{esc(t)}</span></div>'
        for t in reasons
    )
    body = (
        f'<div style="position:absolute;left:110px;top:240px;font-size:24px;letter-spacing:.18em;'
        f'text-transform:uppercase;color:{SLATE}">Our pick: a combination, one step at a time'
        "</div>"
        '<div class="flow" style="left:110px;top:284px;width:1700px;height:404px">'
        + flow_arrow(46).join(cells)
        + "</div>"
        '<div class="card" style="position:absolute;left:110px;right:110px;top:732px;'
        f'padding:26px 40px 30px;border-left:6px solid {AMBER}">'
        f'<div style="display:flex;gap:16px;align-items:center">{icon("flag", 44, AMBER)}'
        '<div style="font-size:25px;letter-spacing:.16em;text-transform:uppercase;'
        f'color:{AMBER};font-weight:700">{esc(head)}</div></div>'
        '<div style="display:grid;grid-template-columns:1fr 1.2fr 1fr;gap:40px;margin-top:18px">'
        f"{items}</div></div>"
    )
    return page(n, "What comes next", "Publish, run a real trial, then pilot", body, sentence=True)


def s_thanks(n: int) -> str:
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
    return page(n, "", "", body, clear=CLEAR_LAST)


# The slides in the order of the talk; each is numbered by its place here.
SLIDE_BUILDERS = [
    s_title,
    s_problem,
    s_solution,
    s_novelty,
    s_architecture,
    s_findings,
    s_literature,
    s_insights,
    s_data,
    s_status,
    s_limits,
    s_next,
    s_thanks,
]

# Each slide keeps the frost it was drawn with in the order of 13 December (Kartik moved slides
# on 13 December without changing them, and added "What comes next" on 14 December), so a move
# changes only the slide's number.
FROST_ORDER = (
    s_title,
    s_problem,
    s_solution,
    s_novelty,
    s_architecture,
    s_literature,
    s_findings,
    s_data,
    s_insights,
    s_status,
    s_limits,
    s_thanks,
    s_next,
)
FROST_SEED = {n: FROST_ORDER.index(b) + 1 for n, b in enumerate(SLIDE_BUILDERS, start=1)}


def write_slides() -> list[Path]:
    SLIDES.mkdir(exist_ok=True)
    paths = []
    for n, build in enumerate(SLIDE_BUILDERS, start=1):
        path = SLIDES / f"s{n:02d}.html"
        path.write_text(build(n) + "\n", encoding="utf-8", newline="\n")
        paths.append(path)
    # a slide that was dropped or moved leaves no page behind
    for old in SLIDES.glob("s*.html"):
        if old not in paths:
            old.unlink()
    return paths


def pictures(exe: str, pages: list[Path]) -> list[Path]:
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("s*.png"):
        old.unlink()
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


# --- the speaker notes: each slide's "Say" in the source, then its "If asked" -------------------


def spoken(text: str) -> list[str]:
    """A paragraph of the talk for the notes: a cue in square brackets gets a line of its own."""
    cue, words = re.fullmatch(r"(?:\*(\[.+?\])\* )?(.+)", text).groups()
    return [cue, words] if cue else [words]


def says() -> list[list[str]]:
    """Each slide's notes as paragraphs: what the speaker says, then, where the source has them,
    the demo's words and the answers to likely questions."""
    text = SOURCE.read_text(encoding="utf-8").split("\n# Part B")[0]
    notes = []
    for section in re.split(r"^## S\d+\. ", text, flags=re.M)[1:]:
        # what is said runs over several paragraphs, up to the section's next bold label
        say = re.search(r"^\*\*Say:\*\* (.+?)(?=\n\n\*\*|\n*\Z)", section, re.M | re.S)
        if not say:
            raise SystemExit(f"no Say under: {section.splitlines()[0]}")
        paragraphs = [line for p in say.group(1).split("\n\n") for line in spoken(p)]
        if demo := re.search(
            r"^\*\*(Then the live demo\b[^*]*)\*\*(.*)\n\n((?:- .+\n?)+)", section, re.M
        ):
            paragraphs.append((demo.group(1) + demo.group(2)).strip())
            for line in demo.group(3).strip().splitlines():
                paragraphs += spoken(line[2:])
        if asked := re.search(r"^\*\*If asked:\*\*\n\n((?:- .+\n?)+)", section, re.M):
            paragraphs.append("If asked:")
            for line in asked.group(1).strip().splitlines():
                # the files behind an answer are named in the PDF, not in the notes
                cited = re.sub(r" \([^()]*`[^()]*\)", "", line[2:])
                paragraphs.append(cited.replace("**", ""))
        notes.append(paragraphs)
    if len(notes) != len(SLIDE_BUILDERS):
        raise SystemExit(
            f"the source gives {len(notes)} slides with a Say, not {len(SLIDE_BUILDERS)}"
        )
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


def write_pptx(pngs: list[Path], notes: list[list[str]], alts: list[str]) -> None:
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
            f"<a:lstStyle/>{''.join(map(runs, note))}</p:txBody></p:sp></p:spTree></p:cSld>"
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
