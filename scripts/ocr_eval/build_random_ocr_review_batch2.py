"""Build a local page where the speaker checks 120 random GOJRI rows of books the pipeline never saw (run prose-batch2, 2026-12-21).

The run holds four books, but only part of it is Gojri (read by page, 2026-12-21): Aks-e-Jamal and Khawab-Jazeerey are Urdu;
Zanbeel is Urdu to page 88, Punjabi on 89 to 115, Gojri on 116 to 168, then Urdu. GOJRI below lists the pages that are used.
Same row rule as the first random check (build_lang_tag_review.py: 20 or more Arabic letters, no Latin, no header), so the
error rates compare with data/reviews/random-ocr-rows/. One simple random draw over all pages, not a fixed number per book.
The text is the raw run: no gaf fix (pdf_marks/gaf_fix.py), no space model.

Run: py -3 -X utf8 scripts/ocr_eval/build_random_ocr_review_batch2.py [--n 120] [--seed 20261221]
Output: data/ocr/prose-batch2/random_ocr_review.html and random_ocr_sample.json (book crops: keep them local).
"""
import argparse
import base64
import html
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_lang_tag_review import ok  # noqa: E402
from build_prose_review import CSS, JS  # noqa: E402

RUN = ROOT / "data/ocr/prose-batch2"
GOJRI = {"Gojri-Afsana": (9, 221), "Zanbeel": (116, 168)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--seed", type=int, default=20261221)
    a = ap.parse_args()
    pool = []
    for book, (first, last) in GOJRI.items():
        for p in range(first, last + 1):
            d = json.loads((RUN / book / "dpi300" / f"page_{p:03d}.json").read_text(encoding="utf-8"))
            pool += [{"key": f"{book}|{p}|{r['row']}", "book": book, "page": p, "row": r["row"], "text": r["text"]}
                     for r in d["rows"] if "header" not in r["flags"] and ok(r["text"])]
    sample = sorted(random.Random(a.seed).sample(pool, a.n), key=lambda r: (r["book"], r["page"], r["row"]))
    (RUN / "random_ocr_sample.json").write_text(json.dumps(sample, ensure_ascii=False, indent=1), encoding="utf-8")
    cards = []
    for r in sample:
        crop = RUN / r["book"] / "crops" / f"p{r['page']:03d}" / f"L{r['row']:02d}.png"
        img = base64.b64encode(crop.read_bytes()).decode()
        cards.append(
            f'<section class="card" data-id="{html.escape(r["key"], quote=True)}">'
            f'<div class="meta">{html.escape(r["book"])} page {r["page"]} row {r["row"]}</div>'
            f'<img src="data:image/png;base64,{img}" alt="row crop">'
            f'<textarea rows="2" spellcheck="false">{html.escape(r["text"])}</textarea>'
            '<div><button data-m="ok">OK</button><button data-m="wrong">Wrong (I fixed the text)</button>'
            '<button data-m="unsure">Unsure</button> <span class="state"></span></div>'
            '<div><label class="t"><input type="checkbox" value="crop"> picture is cut or shows another line</label>'
            '<label class="t"><input type="checkbox" value="notgojri"> not Gojri</label></div></section>')
    js = JS.replace("review_marks.json", "review_marks_batch2.json")
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Random OCR rows, new books</title><style>{CSS}</style></head><body>'
            '<header><b>Random OCR rows, new books</b> &middot; <span id="count"></span> '
            '<button id="dl">Download review_marks_batch2.json</button></header><main>'
            f'<p>{len(cards)} random rows from two books: {", ".join(GOJRI)}. Compare the picture with the text box. If the text is right, click <b>OK</b>. '
            'If not, correct letters, marks and spaces in the box (keep the TAB between verse halves), then click <b>Wrong</b>. '
            'Spaces follow meaning. Set a tick <b>before</b> you click the button. Your work is saved in this browser; use Download when you stop.</p>'
            + "\n".join(cards) + f'</main><script>const KEY="random_ocr_batch2_{a.seed}_{a.n}";' + js + '</script></body></html>')
    out = RUN / "random_ocr_review.html"
    out.write_text(page, encoding="utf-8")
    print(len(pool), "rows in the pool;", {b: sum(r["book"] == b for r in sample) for b in GOJRI}, "->", out)


if __name__ == "__main__":
    main()
