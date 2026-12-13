"""The talk's script as a PDF: what each slide means, in simple words, and what to say
(Gagandeep, 13 December 2026).

    uv run --all-extras python reports/deck/build_script.py [--browser PATH]

The explanations, the words and the times come from FrostLine-Presentation-Script.md beside this
file. The words to say come from the "Say" texts of FrostLine-Presentation-Source.md, read with
build_deck's own reader, so this PDF and the deck's speaker notes cannot differ. Each slide's
picture is the one build_deck makes; the pictures of the dashboard's pages (demo/*.jpg) were taken
on 13 December 2026. Printed with headless Edge or Chrome to FrostLine-Presentation-Script.pdf,
which must stay under 1 MB, the limit of the check on added files.
"""

from __future__ import annotations

import argparse
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import build_deck as deck
import markdown
from PIL import Image

HERE = Path(__file__).resolve().parent
GUIDE = HERE / "FrostLine-Presentation-Script.md"
DEMO = HERE / "demo"
PDF = HERE / "FrostLine-Presentation-Script.pdf"
LIMIT = 1024 * 1024
PICTURE = (880, 495)  # each slide's picture in the PDF: readable when zoomed in, small on disk
PAGES = ("Live", "Timing", "Accuracy", "Robustness", "Trial", "Verdict")  # the dashboard's, 1 to 6

CSS = f"""
@page {{
  size: A4; margin: 12mm 15mm 14mm;
  @bottom-left {{ content: "FrostLine: the script, slide by slide"; font: 8pt {deck.FONT};
                  color: #5b6b80; }}
  @bottom-right {{ content: counter(page) " / " counter(pages); font: 8pt {deck.FONT};
                   color: #5b6b80; }}
}}
body {{ font-family: {deck.FONT}; font-size: 10pt; line-height: 1.42; color: #13243b; margin: 0; }}
h1 {{ font-size: 21pt; color: #0b3a5c; margin: 0 0 2pt; }}
.sub {{ color: #4a5d75; margin: 0 0 10pt; }}
h2 {{ font-size: 16pt; color: #0b3a5c; border-bottom: 2px solid #2f7fb5; margin: 0 0 8pt;
      padding-bottom: 3pt; }}
h2 .time {{ float: right; font-size: 9.5pt; font-weight: 400; color: #4a5d75; padding-top: 5pt; }}
h3 {{ font-size: 8.6pt; letter-spacing: 0.06em; text-transform: uppercase; color: #2f7fb5;
      margin: 0 0 3pt; break-after: avoid; }}
p {{ margin: 0 0 5pt; }}
ul, ol {{ margin: 0 0 6pt; padding-left: 16pt; }}
li {{ margin: 2.5pt 0; }}
code {{ font-family: Consolas, monospace; font-size: 8.8pt; }}
.slide {{ break-before: page; }}
.slide.joined {{ break-before: avoid; margin-top: 13pt; }}
.mean {{ display: flow-root; }}
.mean img {{ float: left; width: 88mm; margin: 2pt 6mm 4pt 0; border-radius: 3px; }}
.joined .mean img {{ width: 58mm; }}
.one {{ font-size: 11pt; font-weight: 600; color: #0b3a5c; }}
.words {{ background: #f1f7fb; border-radius: 4px; padding: 6pt 9pt; margin: 6pt 0 0; }}
.words ul {{ columns: 2; column-gap: 7mm; list-style: none; padding: 0; margin: 0; }}
.words li {{ font-size: 9pt; line-height: 1.36; margin: 0 0 3.5pt; break-inside: avoid; }}
.say {{ border-left: 3px solid #2f7fb5; padding: 0 0 0 9pt; margin: 10pt 0 0; }}
.say p {{ font-size: 12pt; line-height: 1.42; margin: 0 0 5.5pt; color: #0c1a2b; }}
.joined .say {{ margin-top: 5pt; }}
.say p, .step {{ break-inside: avoid; }}
.say p.cue, .step p.cue {{ font-size: 9.6pt; font-style: italic; color: #1f6fa8; margin: 2pt 0 1pt;
                          break-after: avoid; }}
table {{ border-collapse: collapse; width: 100%; }}
th {{ background: #dcebf6; color: #0b3a5c; text-align: left; font-size: 9.2pt; }}
th, td {{ border: 1px solid #b9cadb; padding: 3.2pt 6pt; vertical-align: top; }}
.intro {{ margin-bottom: 9pt; }}
.plan td:nth-child(2), .plan td:nth-child(3) {{ width: 17mm; }}
.plan td:nth-child(4) {{ width: 58mm; }}
.steps td:nth-child(1) {{ width: 47mm; }}
.steps td:nth-child(2) {{ width: 43mm; font-size: 9.2pt; line-height: 1.38; }}
.steps b {{ display: block; font-size: 10.4pt; color: #0b3a5c; margin-bottom: 2pt; }}
.steps img {{ display: block; max-width: 100%; max-height: 26mm; border-radius: 2px; }}
.steps .none {{ font-size: 8.6pt; color: #5b6b80; }}
.steps p:last-child {{ margin-bottom: 1pt; }}
.steps td:nth-child(3) p:not(.cue) {{ font-size: 11.2pt; line-height: 1.38; }}
"""


@dataclass
class Part:
    """One section of the guide: a slide, or the live demo."""

    name: str  # "Slide 4", or "Live demo"
    title: str
    seconds: int
    html: str  # what it means, in simple words
    words: str  # the words to know, or ""
    pages: list[str]  # the demo: what each of the dashboard's pages shows


def to_html(text: str) -> str:
    return markdown.markdown(text.strip(), extensions=["sane_lists"])


def clock(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}"


def guide() -> tuple[str, list[Part]]:
    """The guide's opening sections, and its parts in the order of the talk."""
    text = GUIDE.read_text(encoding="utf-8")
    opening, parts = "", []
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        head, body = section.split("\n", 1)
        time = re.search(r"^\*\*Time:\*\* (\d+):(\d\d)$", body, re.M)
        if not time:
            opening += f'<div class="intro"><h3>{head}</h3>{to_html(body)}</div>'
            continue
        body = re.sub(r"^\*\*Time:\*\* .+\n", "", body, flags=re.M)
        body, _, words = body.partition("**Words:**")
        body, _, pages = body.partition("**Pages:**")
        body = re.sub(r"^\*\*In one line:\*\* (.+)$", r'<p class="one">\1</p>', body, flags=re.M)
        name, title = re.sub(r"^S(?=\d)", "Slide ", head).split(". ", 1)
        parts.append(
            Part(
                name=name,
                title=title,
                seconds=60 * int(time[1]) + int(time[2]),
                html=to_html(body),
                words=to_html(words) if words else "",
                pages=[to_html(p) for p in re.findall(r"^\d\. (.+)$", pages, re.M)],
            )
        )
    return opening, parts


def talk() -> tuple[list[list[str]], list[list[str]]]:
    """Each slide's words, and each step of the demo's, as paragraphs; a cue is in brackets."""
    slides, demo = [], []
    for note in deck.says():
        said = note[: note.index("If asked:")] if "If asked:" in note else note
        live = next((i for i, p in enumerate(said) if p.startswith("Then the live demo")), None)
        if live is not None:
            for p in said[live + 1 :]:
                if p.startswith("["):
                    demo.append([])
                demo[-1].append(p)
            said = said[:live]
        slides.append(said)
    return slides, demo


def spoken(paragraphs: list[str]) -> str:
    return "".join(
        f'<p class="cue">{deck.esc(p)}</p>' if p.startswith("[") else f"<p>{deck.esc(p)}</p>"
        for p in paragraphs
    )


def demo_steps(part: Part, demo: list[list[str]]) -> str:
    """The dashboard's pages in one table: what each shows, and what to say there."""
    if len(part.pages) != len(PAGES) or len(demo) != len(PAGES) + 1:
        raise SystemExit(f"the demo has {len(part.pages)} pages and {len(demo)} steps")
    rows = ""
    for n, (name, shows, said) in enumerate(
        zip(PAGES, part.pages, demo[:-1], strict=True), start=1
    ):
        shot = DEMO / f"{n}-{name.lower()}.jpg"
        picture = f'<img src="{shot.as_uri()}" alt="The {name} page">'
        if not shot.exists():
            picture = '<p class="none">No picture: this page moves all the time.</p>'
        rows += (
            f'<tr class="step"><td><b>{n} · {name}</b>{picture}</td><td>{shows}</td>'
            f"<td>{spoken(said)}</td></tr>"
        )
    return (
        '<table class="steps"><thead><tr><th>The page</th><th>What it shows</th>'
        "<th>What to say</th></tr>"
        f'</thead><tbody>{rows}</tbody></table><div class="say">{spoken(demo[-1])}</div>'
    )


def page_html(images: list[Path]) -> str:
    opening, parts = guide()
    slides, demo = talk()
    if [p.name for p in parts if p.name.startswith("Slide")] != [
        f"Slide {n}" for n in range(1, len(slides) + 1)
    ]:
        raise SystemExit("the guide's slides are not the source's")
    alts = deck.messages()
    now, plan, body, n = 0, [], [], 0
    for part in parts:
        now += part.seconds
        plan.append(
            f"<tr><td>{part.name}. {part.title}</td><td>{clock(part.seconds)}</td>"
            f"<td>{clock(now)}</td><td></td></tr>"
        )
        head = (
            f'<h2><span class="time">{clock(part.seconds)} · finish by {clock(now)}</span>'
            f"{part.name}. {part.title}</h2>"
        )
        picture, say = "", ""
        if part.pages:
            say = demo_steps(part, demo)
        else:
            picture = f'<img src="{images[n].as_uri()}" alt="{deck.esc(alts[n])}">'
            say = f'<div class="say"><h3>What to say</h3>{spoken(slides[n])}</div>'
            n += 1
        what = "What this part means" if part.pages else "What this slide means"
        words = f'<div class="words"><h3>Words to know</h3>{part.words}</div>' if part.words else ""
        joined = " joined" if n == len(slides) else ""
        body.append(
            f'<section class="slide{joined}">{head}<div class="mean">{picture}<h3>{what}</h3>'
            f"{part.html}</div>{words}{say}</section>"
        )
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f"<title>FrostLine: the script, slide by slide</title><style>{CSS}</style></head><body>"
        "<h1>FrostLine: the script, slide by slide</h1>"
        '<p class="sub">What each slide means, in very simple words, and what to say · Group 2 · '
        f"talk of 15 December 2026 · about {now / 60:.1f} minutes with the live demo</p>"
        f'{opening}<h3>The plan</h3><table class="plan"><thead><tr>'
        "<th>Part</th><th>Time</th><th>Finish by</th><th>Who speaks</th></tr></thead>"
        f"<tbody>{''.join(plan)}</tbody></table>{''.join(body)}</body></html>"
    )


def slide_pictures(exe: str) -> list[Path]:
    """build_deck's pictures of the slides, made again when one is missing or older than it."""
    pngs = [deck.OUT / f"s{n:02d}.png" for n in range(1, len(deck.SLIDE_BUILDERS) + 1)]
    made = min(p.stat().st_mtime if p.exists() else 0.0 for p in pngs)
    if made < Path(deck.__file__).stat().st_mtime:
        pngs = deck.pictures(exe, deck.write_slides())
    return pngs


def build(exe: str) -> int:
    pngs = slide_pictures(exe)
    with tempfile.TemporaryDirectory(prefix="frostline-script-") as tmp:
        images = []
        for png in pngs:
            jpg = Path(tmp) / f"{png.stem}.jpg"
            with Image.open(png) as im:
                small = im.convert("RGB").resize(PICTURE, Image.Resampling.LANCZOS)
            small.save(jpg, quality=74, optimize=True)
            images.append(jpg)
        page = Path(tmp) / "script.html"
        page.write_text(page_html(images), encoding="utf-8")
        PDF.unlink(missing_ok=True)
        deck.headless(exe, "--no-pdf-header-footer", f"--print-to-pdf={PDF}", page.as_uri())
    if not PDF.exists():
        raise SystemExit("the browser wrote no PDF")
    size = PDF.stat().st_size
    if size >= LIMIT:
        raise SystemExit(
            f"the PDF is {size:,} bytes: over the 1 MB limit of the check on added files"
        )
    return size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--browser", help="path to Edge or Chrome")
    args = parser.parse_args()
    print(f"{PDF.name}: {build(deck.browser(args.browser)):,} bytes")


if __name__ == "__main__":
    main()
