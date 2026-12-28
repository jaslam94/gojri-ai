"""Page for the speaker to check (and fix) the word spaces of the Arabic-script parts in the 200 reviewed dictionary lines.

Why: the 2.1% letter error of UTRNet-Large on these lines (data/utrnet-test/README.md) drops spaces before it scores, so it says nothing
about spacing. The truth text of the 200 lines (`text_fix`) holds only 83 spaces inside Arabic runs (342 Arabic words in 195 lines), and the speaker
doubts that those spaces were marked with care. Cards: the 195 lines that hold Arabic letters, lines with 2 or more Arabic words first.
Each card shows the printed line (embedded image) and the truth text in an edit box. Spaces follow meaning; the English part needs no check.
The result file review_marks.json uses the same layout as the other review pages (OK, Wrong, Unsure; "ocr" = the old truth, "text" = the new one).

Run: py -3 -X utf8 scripts/ocr_eval/build_dictionary_spacing_review.py [--site DIR]
Output: data/ocr/dict-spacing/spacing_review.html (holds book crops: keep it local).
With --site DIR: writes DIR/dictionary-spaces/index.html and DIR/dictionary-spaces/img/.
"""
import argparse
import base64
import html
import io
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_prose_review import CSS, JS  # noqa: E402

SRC = ROOT / "data/reviews/dictionary-200-lines"
OUT = ROOT / "data/ocr/dict-spacing"
AR = r"[؀-ۿݐ-ݿ]"

SITE_SLUG = "dictionary-spaces"
SITE_KEY = "dict_spacing_v1"
SITE_TITLE = "Word spaces in dictionary lines"
SITE_TITLE_UR = "لغت کی سطروں میں لفظوں کے بیچ فاصلہ"
BOOK_PDF = "anjumshanasi/Gojri-English-Dictionary.pdf"
EXAMPLE_PDF = "anjumshanasi/Kahawat-Kosh.pdf"
EXAMPLE_ID = 3
MARK_VALUES = ("ok", "wrong", "unsure")
TYPE_VALUES = ("spaces", "letters", "marks")


def n_arabic_words(t):
    runs = re.findall(AR + r"[؀-ۿݐ-ݿ\s،۔]*", t)
    return sum(len(re.findall(AR + "+", x)) for x in runs)


def _sample_crop_png(e: dict, doc=None) -> bytes:
    import fitz
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    import ocrlib as O

    dpi = 200
    if doc is None:
        doc = fitz.open(ROOT / "pdfs/anjumshanasi/Kahawat-Kosh.pdf")
    pix = doc[e["page"] - 1].get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
    full = Image.fromarray(np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width))
    spans = e["yr"]
    top, bot = min(a for a, _ in spans) - 18, max(b for _, b in spans) + 7
    piece = full.crop((max(0, e["xb"] - 4), max(0, top), int(0.80 * full.width), min(full.height, bot)))
    own_top = min(a for a, _ in spans) - max(0, top)
    row_h = float(np.median([b - a for a, b in spans]))
    if own_top > 2:
        a = np.asarray(piece).copy()
        lab, n = ndimage.label(a < O.otsu(a), structure=np.ones((3, 3)))
        for k, sl in enumerate(ndimage.find_objects(lab), 1):
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            if sl[0].start > 0 and h <= 0.45 * row_h and w <= 0.45 * row_h:
                continue
            zone = lab[sl[0].start:min(sl[0].stop, own_top), sl[1]] == k
            if zone.any():
                a[sl[0].start:min(sl[0].stop, own_top), sl[1]][zone] = 205
        piece.paste(Image.fromarray(a))
    buf = io.BytesIO()
    piece.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _example_crop_png() -> bytes:
    sample = {e["id"]: e for e in json.loads((ROOT / "data/reviews/kahawat-spacing/sample.json").read_text(encoding="utf-8"))}
    return _sample_crop_png(sample[EXAMPLE_ID])


def write_site(site_dir: Path, rows: list[dict]) -> Path:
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
        raw = (SRC / r["image"]).read_bytes()
        name, w, h = write_picture(raw, img_dir, f"{i:03d}_{r['page_line'].replace(':', '_')}")
        nw = n_arabic_words(r["text_fix"])
        meta = (
            f"Concise Gojri-English Dictionary &middot; {html.escape(r['page_line'])} &middot; "
            f"{nw} Arabic word{'s' if nw != 1 else ''}"
        )
        cards.append(
            f'<section class="card" data-id="{html.escape(r["page_line"], quote=True)}">'
            + shell.card_top(i + 1, len(rows), meta)
            + shell.picture(f"img/{name}", w, h, f"Printed line {r['page_line']}")
            + shell.keys_row()
            + f'<textarea rows="2" spellcheck="false" dir="rtl" lang="ur" aria-label="Text for {html.escape(r["page_line"], quote=True)}">'
            f'{html.escape(r["text_fix"])}</textarea>'
            '<div class="card-actions">'
            '<button type="button" class="btn" data-m="ok">Correct as shown</button>'
            '<button type="button" class="btn" data-m="wrong">I fixed it</button>'
            '<button type="button" class="btn" data-m="unsure">Not sure</button>'
            '<button type="button" class="link-btn" data-reset>Reset text</button>'
            "</div>"
            '<div class="checks">'
            '<label><input type="checkbox" value="spaces"> Spaces wrong</label>'
            '<label><input type="checkbox" value="letters"> Letters wrong</label>'
            '<label><input type="checkbox" value="marks"> Marks wrong</label>'
            "</div></section>"
        )

    check_records = check_cards.load_check_cards()["tasks"]["dictionary-spaces"]
    sample = {str(e["id"]): e for e in json.loads((ROOT / "data/reviews/kahawat-spacing/sample.json").read_text(encoding="utf-8"))}
    import fitz
    kdoc = fitz.open(ROOT / "pdfs/anjumshanasi/Kahawat-Kosh.pdf")
    check_html = []
    for j, rec in enumerate(check_records):
        e = sample[rec["id"]]
        png = _sample_crop_png(e, kdoc)
        name, w, h = write_picture(png, img_dir, f"{len(rows) + j:03d}_kahawat_{rec['id']}")
        nw = n_arabic_words(rec["shown"])
        meta = (
            f"Kahawat-Kosh &middot; page {e['page']}, entry {e['k']} &middot; "
            f"{nw} Arabic word{'s' if nw != 1 else ''}"
        )
        check_html.append(
            f'<section class="card" data-id="{html.escape(rec["id"], quote=True)}">'
            + shell.card_top(0, 0, meta)
            + shell.picture(f"img/{name}", w, h, f"Printed line {rec['id']}")
            + shell.keys_row()
            + f'<textarea rows="2" spellcheck="false" dir="rtl" lang="ur" aria-label="Text for {rec["id"]}">'
            f'{html.escape(rec["shown"])}</textarea>'
            '<div class="card-actions">'
            '<button type="button" class="btn" data-m="ok">Correct as shown</button>'
            '<button type="button" class="btn" data-m="wrong">I fixed it</button>'
            '<button type="button" class="btn" data-m="unsure">Not sure</button>'
            '<button type="button" class="link-btn" data-reset>Reset text</button>'
            "</div>"
            '<div class="checks">'
            '<label><input type="checkbox" value="spaces"> Spaces wrong</label>'
            '<label><input type="checkbox" value="letters"> Letters wrong</label>'
            '<label><input type="checkbox" value="marks"> Marks wrong</label>'
            "</div></section>"
        )
    kdoc.close()
    all_cards = check_cards.merge_cards(cards, check_html)
    total = len(all_cards)

    sample = {e["id"]: e for e in json.loads((ROOT / "data/reviews/kahawat-spacing/sample.json").read_text(encoding="utf-8"))}
    marks = json.loads((ROOT / "data/reviews/kahawat-spacing/spacing_marks_20261121.json").read_text(encoding="utf-8"))
    ex_marks = marks[str(EXAMPLE_ID)]
    if ex_marks.get("m") != "fixed":
        raise ValueError("spacing example is not a reviewed correction")
    ex = sample[EXAMPLE_ID]
    ex_name, ex_w, ex_h = write_picture(_example_crop_png(), img_dir, "example_kahawat_spacing_p011_e13")
    example = (
        '<div class="example">'
        + shell.picture(f"img/{ex_name}", ex_w, ex_h, "Example idiom from Kahawat-Kosh, page 11, entry 13")
        + "<div>"
        f'<p class="meta">Example from Kahawat-Kosh, page {ex["page"]}, entry {ex["k"]}. Reviewed spacing card.</p>'
        "<p>The reviewer added the missing spaces in the right answer.</p>"
        '<div class="answer"><b>Right answer</b>'
        f'<p class="ur" dir="rtl" lang="ur">{html.escape(ex_marks["text"])}</p></div>'
        "</div></div>"
    )

    credits_section = (
        '<h2 id="credits">Credits</h2><ul>'
        f"<li>Source book: {credits.credit_html(BOOK_PDF)}</li>"
        f"<li>Example: Kahawat-Kosh, page {ex['page']}, entry {ex['k']}. {credits.credit_html(EXAMPLE_PDF)}.</li>"
        "</ul>" + credits.note_html()
    )
    lead = (
        "Compare the picture with the box. Fix the word spaces of the Arabic-script parts. Spaces follow meaning. "
        "Put a space after the comma and after the end sign. You may fix letters too. The English part needs no check. "
        "Your work saves in this browser by itself."
    )
    howto = (
        "<p>Start with one card. Compare the printed line with the text box. The first cards hold two or more Arabic words. "
        "If the spaces are right, choose <b>Correct as shown</b>. If you change the text, <b>I fixed it</b> is chosen for you. "
        "Keep the letters as the print shows them, but you may fix a wrong letter.</p>" + example
    )
    task_js = shell.ok_wrong_js(SITE_KEY, SITE_SLUG)
    page_html = shell.task_page(
        SITE_TITLE,
        SITE_SLUG,
        SITE_TITLE_UR,
        credits.source_titles([BOOK_PDF, EXAMPLE_PDF]) + ", " + credits.source_link(),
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


def load_rows() -> list[dict]:
    rows = [json.loads(l) for l in (SRC / "labels_review_test.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if n_arabic_words(r["text_fix"]) > 0]
    rows.sort(key=lambda r: (n_arabic_words(r["text_fix"]) < 2, r["page_line"]))
    return rows


def card_ids() -> list[str]:
    """Card ids from the builder's own dictionary review source."""
    return [r["page_line"] for r in load_rows()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", help="write the review site page to this folder")
    a = ap.parse_args()
    rows = load_rows()
    cards = []
    for r in rows:
        img = base64.b64encode((SRC / r["image"]).read_bytes()).decode()
        nw = n_arabic_words(r["text_fix"])
        cards.append(
            f'<section class="card" data-id="{html.escape(r["page_line"], quote=True)}">'
            f'<div class="meta">{html.escape(r["page_line"])} &middot; {nw} Arabic word{"s" if nw != 1 else ""}</div>'
            f'<img src="data:image/png;base64,{img}" alt="printed line">'
            f'<textarea rows="2" spellcheck="false">{html.escape(r["text_fix"])}</textarea>'
            '<div><button data-m="ok">OK</button><button data-m="wrong">Wrong (I fixed the text)</button>'
            '<button data-m="unsure">Unsure</button> <span class="state"></span></div>'
            '<div><label class="t"><input type="checkbox" value="spaces"> spaces wrong</label>'
            '<label class="t"><input type="checkbox" value="letters"> letters wrong</label>'
            '<label class="t"><input type="checkbox" value="marks"> marks wrong</label></div></section>')
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Dictionary spacing check</title><style>{CSS}</style></head><body>'
            '<header><b>Dictionary lines: word spaces</b> &middot; <span id="count"></span> '
            '<button id="dl">Download review_marks.json</button></header><main>'
            f'<p>{len(cards)} lines with Arabic-script text. The first {sum(n_arabic_words(r["text_fix"]) > 1 for r in rows)} hold two or more Arabic words. '
            'Compare the picture with the box. Fix the <b>word spaces</b> of the Arabic-script parts (spaces follow meaning; a space after the comma and after the end sign). '
            'You may fix letters too. The English part needs no check. Click <b>OK</b> if all is right, or fix the text and click <b>Wrong</b>. '
            'Your work is saved in this browser; use Download when you stop.</p>'
            + "\n".join(cards) + '</main><script>const KEY="dict_spacing_v1";' + JS + '</script></body></html>')
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "spacing_review.html").write_text(page, encoding="utf-8")
    print(len(cards), "cards ->", OUT / "spacing_review.html")
    if a.site:
        site_out = write_site(Path(a.site), rows)
        print(len(cards), "cards ->", site_out)


if __name__ == "__main__":
    main()
