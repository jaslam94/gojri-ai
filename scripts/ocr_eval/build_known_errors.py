"""Local page for the Kahawat-Kosh fields with a known error (found by Claude, 2026-11-28), for the speaker to fix.

Fields: 111|8 (colon), 120|1 (a stray mark before قران), 156|1 (quote mark instead of the print's small mark), six fields
with unmatched brackets, 82|5 (year sign under ۸ھ). Key `page|entry|field`, entry counted from 0, as in the other review
pages. Same page style and buttons as build_release_outliers.py (the speaker corrects the text and clicks OK or Wrong).

Run: py -3 -X utf8 scripts/ocr_eval/build_known_errors.py [--run data/ocr/kahawat-final3] [--site DIR]
Output: <run>/known_errors.html (local; the page holds book crops).
With --site DIR: writes DIR/kahawat-errors/index.html and DIR/kahawat-errors/img/.
"""
import argparse
import base64
import html
import json
import shutil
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

SITE_SLUG = "kahawat-errors"
SITE_KEY = "kahawat_known_errors_v1"
SITE_TITLE = "Kahawat-Kosh known errors"
SITE_TITLE_UR = "کہاوت کوش کی معلوم غلطیاں چیک کریں"
SOURCE = "Kahawat-Kosh (proverbs), 10 fields with a known error."
BOOK_PDF = "anjumshanasi/Kahawat-Kosh.pdf"
EXAMPLE_KEY = "32|2|idiom"
MARK_VALUES = ("ok", "wrong", "unsure")
TYPE_VALUES = ()


def card_ids() -> list[str]:
    """Card ids from the builder's own field list."""
    return [key for key, _note in FIELDS]


def field_images(doc, run: Path, key: str) -> list[bytes]:
    p, ei, field = key.split("|")
    p, ei = int(p), int(ei)
    j = json.loads((run / f"page_{p:03d}.json").read_text(encoding="utf-8"))
    e = j["entries"][ei]
    rows, lo, hi = (e["yr"], 215, None) if field == "idiom" else (e["yl"], 0, 215)
    page = doc[p - 1]
    out = []
    for ya, yb in rows:
        clip = fitz.Rect(lo, ya * 72 / 200 - 3, hi or page.rect.width, yb * 72 / 200 + 3)
        out.append(page.get_pixmap(clip=clip, dpi=300).tobytes("png"))
    return out


def write_site(site_dir: Path, run: Path, doc, rows: list[dict]) -> Path:
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    from review_site import check_cards, credits, shell
    from review_site.assets import write_picture

    task_dir = site_dir / SITE_SLUG
    if task_dir.exists():
        shutil.rmtree(task_dir)
    img_dir = task_dir / "img"
    img_dir.mkdir(parents=True, exist_ok=True)

    cards = []
    for i, r in enumerate(rows):
        pics = []
        for k, png in enumerate(r["img_bytes"]):
            name, w, h = write_picture(png, img_dir, f"{i:02d}_{r['key'].replace('|', '_')}_{k}")
            pics.append(shell.picture(f"img/{name}", w, h, f"Row crop for {r['key']}"))
        meta = (
            f'Kahawat-Kosh &middot; PDF page {r["p"]}, entry {r["ei"] + 1}, '
            f'{html.escape(r["field"])} &middot; {shell.bidi(r["note"])}'
        )
        cards.append(
            f'<section class="card" data-id="{html.escape(r["key"], quote=True)}">'
            + shell.card_top(i + 1, len(rows), meta)
            + "".join(pics)
            + shell.keys_row()
            + f'<textarea rows="2" spellcheck="false" dir="rtl" lang="ur" aria-label="Text for PDF page {r["p"]} entry {r["ei"] + 1}">'
            f'{html.escape(r["text"])}</textarea>'
            '<div class="card-actions">'
            '<button type="button" class="btn" data-m="ok">Correct as shown</button>'
            '<button type="button" class="btn" data-m="wrong">I fixed it</button>'
            '<button type="button" class="btn" data-m="unsure">Not sure</button>'
            '<button type="button" class="link-btn" data-reset>Reset text</button>'
            "</div></section>"
        )

    check_records = check_cards.load_check_cards()["tasks"]["kahawat-errors"]
    check_html = []
    for j, rec in enumerate(check_records):
        key = rec["id"]
        p_s, ei_s, field = key.split("|")
        p, ei = int(p_s), int(ei_s)
        pics = []
        for k, png in enumerate(field_images(doc, run, key)):
            name, w, h = write_picture(png, img_dir, f"{len(rows) + j:02d}_{key.replace('|', '_')}_{k}")
            pics.append(shell.picture(f"img/{name}", w, h, f"Row crop for {key}"))
        meta = (
            f'Kahawat-Kosh &middot; PDF page {p}, entry {ei + 1}, {html.escape(field)} '
            f'&middot; {shell.bidi("Read the picture and check the text.")}'
        )
        check_html.append(
            f'<section class="card" data-id="{html.escape(key, quote=True)}">'
            + shell.card_top(0, 0, meta)
            + "".join(pics)
            + shell.keys_row()
            + f'<textarea rows="2" spellcheck="false" dir="rtl" lang="ur" aria-label="Text for PDF page {p} entry {ei + 1}">'
            f'{html.escape(rec["shown"])}</textarea>'
            '<div class="card-actions">'
            '<button type="button" class="btn" data-m="ok">Correct as shown</button>'
            '<button type="button" class="btn" data-m="wrong">I fixed it</button>'
            '<button type="button" class="btn" data-m="unsure">Not sure</button>'
            '<button type="button" class="link-btn" data-reset>Reset text</button>'
            "</div></section>"
        )
    all_cards = check_cards.merge_cards(cards, check_html)
    total = len(all_cards)

    review = json.loads((ROOT / "data/reviews/kahawat-allah/review_marks_20261126.json").read_text(encoding="utf-8"))
    ex = review[EXAMPLE_KEY]
    if ex.get("m") != "wrong" or not ex.get("text"):
        raise ValueError("example field is not a reviewed correction: " + EXAMPLE_KEY)
    ex_truth = ex["text"]
    ex_pics = []
    for k, png in enumerate(field_images(doc, run, EXAMPLE_KEY)):
        name, w, h = write_picture(png, img_dir, f"example_kahawat_allah_{k}")
        ex_pics.append(shell.picture(f"img/{name}", w, h, "Example row crop from Kahawat-Kosh page 32 entry 3"))
    ex_page, ex_ei, _ = EXAMPLE_KEY.split("|")
    example = (
        '<div class="example">'
        f'<div>{"".join(ex_pics)}</div>'
        "<div>"
        f'<p class="meta">Example from Kahawat-Kosh, PDF page {ex_page}, entry {int(ex_ei) + 1}. Reviewed Allah spelling check.</p>'
        "<p>The reviewer corrected the letters and spaces in the right answer.</p>"
        '<div class="answer"><b>Right answer</b>'
        f'<p class="ur" dir="rtl" lang="ur">{html.escape(ex_truth)}</p></div>'
        "</div></div>"
    )

    credits_section = (
        '<h2 id="credits">Credits</h2><ul>'
        f"<li>{credits.credit_html(BOOK_PDF)}</li>"
        f"<li>Example field: Kahawat-Kosh, page {ex_page}, entry {int(ex_ei) + 1} (idiom). "
        "The example is a reviewed field from another page, not one of the task cards.</li>"
        "</ul>" + credits.note_html()
    )
    lead = (
        "Compare the picture with the text box. If the text is right, choose <b>Correct as shown</b>. If not, write the "
        "right text and choose <b>I fixed it</b>. If you cannot tell, choose <b>Not sure</b>. Your work saves in this browser by itself."
    )
    howto = (
        "<p>Start with one card. Read the note and look at the picture. Write the right text in the box. If you changed the "
        "text, <b>I fixed it</b> is chosen for you. Then check the button. If the text is already right, choose "
        "<b>Correct as shown</b>.</p>" + example
    )
    task_js = shell.ok_wrong_js(SITE_KEY, SITE_SLUG)
    page_html = shell.task_page(
        SITE_TITLE,
        SITE_SLUG,
        SITE_TITLE_UR,
        credits.source_titles([BOOK_PDF]) + ", " + credits.source_link(),
        lead,
        howto,
        total,
        "\n".join(all_cards),
        credits_section,
        task_js,
    )
    out = task_dir / "index.html"
    out.write_text(page_html, encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "data/ocr/kahawat-final3"))
    ap.add_argument("--site", help="write the review site page to this folder")
    a = ap.parse_args()
    run = Path(a.run)
    doc = fitz.open(ROOT / "pdfs/anjumshanasi/Kahawat-Kosh.pdf")
    cards = []
    site_rows = []
    for key, note in FIELDS:
        p, ei, field = key.split("|")
        p, ei = int(p), int(ei)
        j = json.loads((run / f"page_{p:03d}.json").read_text(encoding="utf-8"))
        e = j["entries"][ei]
        rows, lo, hi = (e["yr"], 215, None) if field == "idiom" else (e["yl"], 0, 215)
        page = doc[p - 1]
        imgs = ""
        img_bytes = []
        for ya, yb in rows:
            clip = fitz.Rect(lo, ya * 72 / 200 - 3, hi or page.rect.width, yb * 72 / 200 + 3)
            png = page.get_pixmap(clip=clip, dpi=300).tobytes("png")
            img_bytes.append(png)
            imgs += f'<img src="data:image/png;base64,{base64.b64encode(png).decode()}" alt="row">'
        cards.append(
            f'<section class="card" data-id="{html.escape(key, quote=True)}">'
            f'<div class="meta">PDF page {p}, entry {ei + 1}, {field} &middot; {html.escape(note)}</div>{imgs}'
            f'<textarea rows="2" spellcheck="false">{html.escape(e[field])}</textarea>'
            '<div><button data-m="ok">OK</button><button data-m="wrong">Wrong (I fixed the text)</button>'
            '<button data-m="unsure">Unsure</button> <span class="state"></span></div></section>')
        if a.site:
            site_rows.append({"key": key, "p": p, "ei": ei, "field": field, "note": note,
                              "text": e[field], "img_bytes": img_bytes})
    out = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>Kahawat known errors</title><style>{CSS}</style></head><body>'
           '<header><b>Kahawat: known errors</b> &middot; <span id="count"></span> <button id="dl">Download review_marks.json</button></header><main>'
           f'<p>{len(cards)} fields with an error that Claude found. Compare the picture with the text box, write the right text and click <b>Wrong</b>, '
           'or click <b>OK</b> if the text is right.</p>' + "\n".join(cards) + '</main><script>const KEY="kahawat_known_errors_v1";' + JS + '</script></body></html>')
    (run / "known_errors.html").write_text(out, encoding="utf-8")
    print(len(cards), "cards ->", run / "known_errors.html")
    if a.site:
        site_out = write_site(Path(a.site), run, doc, site_rows)
        print(len(site_rows), "cards ->", site_out)


if __name__ == "__main__":
    main()
