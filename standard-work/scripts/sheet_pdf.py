"""Print a standard work sheet to a one-page PDF with a headless Edge or Chrome.

The sheet's print layout is compact. This script then looks for the largest zoom at which the whole
sheet still fits on one page, so the text is as large as the page allows. Use --paper ledger (11 x 17
in) or a3 for larger text on a dense sheet.

    uv run python scripts/sheet_pdf.py ../data/seed/documents/SW-LAP-010.rev-C.yaml \
        --out ../SW-LAP-010.rev-C.pdf

Needs Microsoft Edge or Google Chrome; set BROWSER to the executable to use another browser.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from standard_work.render import render_html
from standard_work.yamlio import load_document

CANDIDATES = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "microsoft-edge",
    "google-chrome",
    "chromium",
    "chrome",
)
PAGE = re.compile(rb"/Type\s*/Page(?!s)")
PAPERS = ("letter", "legal", "ledger", "a4", "a3")


def find_browser() -> str:
    given = os.environ.get("BROWSER")
    if given:
        return given
    for candidate in CANDIDATES:
        found = candidate if Path(candidate).is_file() else shutil.which(candidate)
        if found:
            return found
    raise SystemExit("no Edge or Chrome found; set BROWSER to the browser executable")


TOO_MANY = 99  # what a print that never finishes counts as: certainly not one page


def print_pdf(browser: str, html: str, pdf: Path, work: Path) -> int:
    """Print the HTML to the PDF and return its page count once the file is complete.

    At a zoom where a single row is taller than the page, Chromium can stall, so a print that does
    not finish in time is reported as too many pages and the zoom search moves on.
    """
    page = work / "sheet.html"
    page.write_text(html, encoding="utf-8")
    pdf.unlink(missing_ok=True)
    try:
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--user-data-dir={work / 'profile'}",
                f"--print-to-pdf={pdf}",
                page.as_uri(),
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return TOO_MANY
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        data = pdf.read_bytes() if pdf.exists() else b""
        if data.rstrip().endswith(b"%%EOF"):
            return len(PAGE.findall(data))
        time.sleep(0.25)
    raise SystemExit("the browser did not finish writing the PDF")


def with_zoom(html: str, zoom: float, paper: str) -> str:
    style = f"html {{ zoom: {zoom:.3f}; }} @page {{ size: {paper} landscape; margin: 10mm; }}"
    return html.replace("</head>", f"<style>{style}</style>\n</head>", 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("document", type=Path, help="a standard work YAML file")
    parser.add_argument("--out", type=Path, required=True, help="the PDF to write")
    parser.add_argument(
        "--paper",
        choices=PAPERS,
        default="letter",
        help="landscape paper size; a larger sheet gives larger text (default: letter)",
    )
    parser.add_argument(
        "--image-base",
        help="where the sheet's relative picture paths resolve (default: the document's folder)",
    )
    args = parser.parse_args()

    out = args.out.resolve()
    document = args.document.resolve()
    base = args.image_base or document.parent.as_uri()
    html = render_html(load_document(document), image_base=base)
    browser = find_browser()
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        trial = work / "trial.pdf"
        low, high = 0.3, 2.0

        def pages_at(zoom: float, target: Path) -> int:
            return print_pdf(browser, with_zoom(html, zoom, args.paper), target, work)

        if pages_at(high, trial) == 1:
            low = high
        elif pages_at(low, trial) != 1:
            print("the sheet does not fit one page even at 30% zoom", file=sys.stderr)
            return 1
        else:
            for _ in range(8):
                mid = (low + high) / 2
                if pages_at(mid, trial) == 1:
                    low = mid
                else:
                    high = mid
        pages = pages_at(low, out)
    print(f"wrote {out} ({pages} page, {args.paper} landscape, zoom {low:.0%})")
    return 0 if pages == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
