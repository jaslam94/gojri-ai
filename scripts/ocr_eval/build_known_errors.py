"""Local page for the Kahawat-Kosh fields with a known error (found by Claude, 2026-11-28), for the speaker to fix.

Fields: 111|8 (colon), 120|1 (a stray mark before قران), 156|1 (quote mark instead of the print's small mark), six fields
with unmatched brackets, 82|5 (year sign under ۸ھ). Key `page|entry|field`, entry counted from 0, as in the other review
pages. Same page style and buttons as build_release_outliers.py (the speaker corrects the text and clicks OK or Wrong).

Run: py -3 -X utf8 scripts/ocr_eval/build_known_errors.py [--run data/ocr/kahawat-final3]
Output: <run>/known_errors.html (local; the page holds book crops).
"""
import argparse
import base64
import html
import json
import sys
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_prose_review import CSS, JS  # noqa: E402

FIELDS = [
    ("111|8|idiom", "Claude thinks the colon at the end is missing (the text has a space before it)."),
    ("120|1|idiom", "Claude thinks the text should start with قُران and has no ’ mark."),
    ("156|1|idiom", "The text ends with “ where the print seems to have a small mark."),
    ("82|5|meaning", "The print has a year sign under ۸ھ. The text has none. Add it if you see it."),
    ("26|0|meaning", "Unmatched bracket."),
    ("31|8|meaning", "Unmatched bracket."),
    ("34|3|meaning", "Unmatched bracket."),
    ("38|10|meaning", "Unmatched bracket."),
    ("73|7|idiom", "Unmatched bracket."),
    ("105|3|meaning", "Unmatched bracket."),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "data/ocr/kahawat-final3"))
    a = ap.parse_args()
    run = Path(a.run)
    doc = fitz.open(ROOT / "pdfs/anjumshanasi/Kahawat-Kosh.pdf")
    cards = []
    for key, note in FIELDS:
        p, ei, field = key.split("|")
        p, ei = int(p), int(ei)
        j = json.loads((run / f"page_{p:03d}.json").read_text(encoding="utf-8"))
        e = j["entries"][ei]
        rows, lo, hi = (e["yr"], 215, None) if field == "idiom" else (e["yl"], 0, 215)
        page = doc[p - 1]
        imgs = ""
        for ya, yb in rows:
            clip = fitz.Rect(lo, ya * 72 / 200 - 3, hi or page.rect.width, yb * 72 / 200 + 3)
            imgs += f'<img src="data:image/png;base64,{base64.b64encode(page.get_pixmap(clip=clip, dpi=300).tobytes("png")).decode()}" alt="row">'
        cards.append(
            f'<section class="card" data-id="{html.escape(key, quote=True)}">'
            f'<div class="meta">PDF page {p}, entry {ei + 1}, {field} &middot; {html.escape(note)}</div>{imgs}'
            f'<textarea rows="2" spellcheck="false">{html.escape(e[field])}</textarea>'
            '<div><button data-m="ok">OK</button><button data-m="wrong">Wrong (I fixed the text)</button>'
            '<button data-m="unsure">Unsure</button> <span class="state"></span></div></section>')
    out = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>Kahawat known errors</title><style>{CSS}</style></head><body>'
           '<header><b>Kahawat: known errors</b> &middot; <span id="count"></span> <button id="dl">Download review_marks.json</button></header><main>'
           f'<p>{len(cards)} fields with an error that Claude found. Compare the picture with the text box, write the right text and click <b>Wrong</b>, '
           'or click <b>OK</b> if the text is right.</p>' + "\n".join(cards) + '</main><script>const KEY="kahawat_known_errors_v1";' + JS + '</script></body></html>')
    (run / "known_errors.html").write_text(out, encoding="utf-8")
    print(len(cards), "cards ->", run / "known_errors.html")


if __name__ == "__main__":
    main()
