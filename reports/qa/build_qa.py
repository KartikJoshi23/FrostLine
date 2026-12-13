"""The team's questions-and-answers PDF for the final presentation (Kartik, 13 December 2026).

    uv run --all-extras python reports/qa/build_qa.py [--browser PATH]

Reads FrostLine-QA-Prep.md beside this file, turns it into one HTML page and prints it to
FrostLine-QA-Prep.pdf with headless Edge or Chrome, as reports/deck/build_deck.py prints the deck's
PDF source. The PDF must stay under 1 MB, the limit of the check on added files.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "FrostLine-QA-Prep.md"
PDF = HERE / "FrostLine-QA-Prep.pdf"
LIMIT = 1024 * 1024
BROWSERS = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)
FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
CSS = f"""
@page {{
  size: A4; margin: 13mm 15mm 15mm;
  @bottom-right {{ content: counter(page) " / " counter(pages); font: 8pt {FONT}; color: #5b6b80; }}
  @bottom-left {{ content: "FrostLine: questions and answers"; font: 8pt {FONT}; color: #5b6b80; }}
}}
body {{ font-family: {FONT}; font-size: 10pt; line-height: 1.42; color: #13243b; }}
h1 {{ font-size: 21pt; color: #0b3a5c; margin: 0 0 2pt; }}
.sub {{ color: #4a5d75; margin: 0 0 12pt; }}
h2 {{ font-size: 15pt; color: #0b3a5c; border-bottom: 2px solid #2f7fb5; padding-bottom: 3pt;
      margin: 18pt 0 9pt; break-after: avoid; }}
p {{ margin: 0 0 6pt; }}
p.q {{ margin: 12pt 0 4pt; padding: 3pt 7pt; background: #eaf3fa; border-left: 3px solid #2f7fb5;
       break-after: avoid; }}
p.q strong {{ color: #0b3a5c; }}
ul, ol {{ margin: 0 0 6pt; padding-left: 17pt; }}
li {{ margin: 2pt 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 4pt 0 8pt; font-size: 8.8pt;
         break-inside: auto; }}
tr {{ break-inside: avoid; }}
th {{ background: #dcebf6; color: #0b3a5c; text-align: left; }}
th, td {{ border: 1px solid #b9cadb; padding: 2.5pt 4pt; vertical-align: top; }}
code {{ font-family: Consolas, monospace; font-size: 8.6pt; color: #0f4c75; }}
pre {{ background: #f3f6f9; border: 1px solid #c9d6e3; padding: 5pt 7pt; white-space: pre-wrap;
       word-break: break-all; font-size: 8.2pt; }}
.box {{ border: 1px solid #2f7fb5; background: #f5f9fc; padding: 6pt 10pt; margin: 0 0 10pt; }}
.pb {{ break-after: page; }}
"""
QUESTION = re.compile(r"<p><strong>([A-N]\d+\. )")


def page_html() -> str:
    text = SOURCE.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "sane_lists", "fenced_code", "md_in_html"])
    body = QUESTION.sub(r'<p class="q"><strong>\1', body)
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f"<title>FrostLine: questions and answers</title><style>{CSS}</style></head>"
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


def build(exe: str) -> int:
    with tempfile.TemporaryDirectory(prefix="frostline-qa-") as tmp:
        page = Path(tmp) / "qa.html"
        page.write_text(page_html(), encoding="utf-8")
        if PDF.exists():
            PDF.unlink()
        subprocess.run(
            [
                exe,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-extensions",
                f"--user-data-dir={Path(tmp) / 'profile'}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={PDF}",
                page.as_uri(),
            ],
            check=True,
            timeout=180,
            capture_output=True,
        )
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
    size = build(browser(args.browser))
    print(f"{PDF.name}: {size:,} bytes")


if __name__ == "__main__":
    main()
