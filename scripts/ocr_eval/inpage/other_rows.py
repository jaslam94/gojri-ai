"""Training rows from other books for the ڵ and ݩ output rows (second Bmin try, 2026-12-26).

Bmin trained on Para 3 only, and the new rows fired on other print with no small v (local/inpage-test/README.md). These
rows give the layer other print, mostly without a v (negatives), some with one (Gojri-Afsana, from the PDF marks).
Labels:
  - the speaker's text of the first prose review (data/reviews/prose-banjara-dildarya/review_marks.json, not "unsure");
  - else the text of the book run (OCR with the PDF marks, so the v is where the PDF draws its glyph). Not checked by a
    person; only the two new rows learn (Bmin), so the other letters of the label matter little.
Never used (test sets, and sets that wait for the speaker): pages of the 120 random rows (random-ocr-rows), pages of the
batch2 random sample (data/ocr/prose-batch2/random_ocr_sample.json), the gold pages (Kahawat-Kosh p50 and others),
Kahawat rows that touch one of the 200 spacing cards, the whole Gojri-Ghazal book (keeps its gold page a fair test).
Split by page: val = page number % 7 == 0, rest train. Kahawat rows are cut at 200 DPI from the column line + 2 px to
80% of the page width, as check_other_books.py cuts the cards; the crop is saved as PNG.
Gojri-Afsana turned out unusable as a label source: the PDF marks miss many v glyphs of that book (the print shows
`دیکھݩ`, `دیݩ`, `جھوڵی` where the run text has ن and ل), so its rows teach the layer to suppress real v letters. The
BminN layer was trained on the file without it: grep -v '"book": "Gojri-Afsana"' -> labels_other_noafsana.jsonl.
Output: <out>/labels_other.jsonl (id, book, page, split, crop, label, src), the same fields as build_labels.py writes.
Run: py -3 -X utf8 scripts/ocr_eval/inpage/other_rows.py --glyphs local/ocr-tools/utrnet/UrduGlyphs.txt --out local/inpage-test/ft/other
"""
import argparse
import json
import random
import re
from pathlib import Path

import fitz
import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
PROSE = {"Banjara": ("prose-aws-full2", 250), "Dil-Darya": ("prose-aws-full2", 150),
         "Gojri-Afsana": ("prose-batch2", 600), "Zanbeel": ("prose-batch2", 100),
         "Aks-e-Jamal": ("prose-batch2", 80), "Khawab-Jazeerey": ("prose-batch2", 80)}
N_KAHAWAT = 300
GOLD_KAHAWAT_PAGE = 50
LATIN = re.compile(r"[A-Za-z0-9\t]")
BAD_V = re.compile(r"(^|[ لن])[ڵݩ]")   # the run put the v as an extra letter (نالڵ) or alone: label not safe
KAHAWAT_FIRST_BODY_PAGE = 10           # pages before it are title and front matter


def ok_text(t, charset):
    t = " ".join(t.split()).replace("\u0768", "\u0769")
    if LATIN.search(t) or sum(ch.isalpha() for ch in t) < 10 or BAD_V.search(t):
        return None
    return t if all(ch in charset for ch in t) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glyphs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261226)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    charset = set("".join(s.strip("\n") for s in open(a.glyphs, encoding="utf-8")) + " ") | {"ڵ", "ݩ"}
    out = Path(a.out).resolve()
    (out / "crops").mkdir(parents=True, exist_ok=True)

    banned = set()   # (book, page)
    for k in json.loads((REPO / "data/reviews/random-ocr-rows/review_marks_20261126.json").read_text(encoding="utf-8")):
        b, p, _ = k.split("|")
        banned.add((b, int(p)))
    for e in json.loads((REPO / "data/ocr/prose-batch2/random_ocr_sample.json").read_text(encoding="utf-8")):
        banned.add((e["book"], int(e["page"])))
    review = json.loads((REPO / "data/reviews/prose-banjara-dildarya/review_marks.json").read_text(encoding="utf-8"))
    review_pages = {(k.split("|")[0], int(k.split("|")[1])) for k in review}

    rows, stats = [], {}

    def add(book, page, row, crop, label, src):
        rows.append({"id": f"{book}|{page}|{row}", "book": book, "page": page,
                     "split": "val" if page % 7 == 0 else "train", "crop": str(crop), "label": label, "src": src})
        stats.setdefault(book, {"rows": 0, "ڵ": 0, "ݩ": 0})
        stats[book]["rows"] += 1
        stats[book]["ڵ"] += label.count("ڵ")
        stats[book]["ݩ"] += label.count("ݩ")

    # 1. speaker-checked review rows (their pages are not in the random-row set: checked below)
    for k, v in review.items():
        b, p, r = k.split("|")
        p, r = int(p), int(r)
        if v["m"] == "unsure" or (b, p) in banned:
            continue
        t = ok_text(v["text"], charset)
        crop = REPO / "data/ocr/prose-aws-full2" / b / "crops" / f"p{p:03d}" / f"L{r:02d}.png"
        if t and crop.exists():
            add(b, p, r, crop.relative_to(REPO).as_posix(), t, "speaker")

    # 2. book-run rows
    for book, (run, n) in PROSE.items():
        cand = []
        for f in sorted((REPO / "data/ocr" / run / book / "dpi300").glob("page_*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            p = d["page"]
            if (book, p) in banned or (book, p) in review_pages:
                continue
            for r in d["rows"]:
                t = ok_text(r.get("text", ""), charset)
                crop = REPO / "data/ocr" / run / book / "crops" / f"p{p:03d}" / f"L{r['row']:02d}.png"
                if t and crop.exists():
                    cand.append((p, r["row"], crop.relative_to(REPO).as_posix(), t))
        for p, r, crop, t in rnd.sample(cand, min(n, len(cand))):
            add(book, p, r, crop, t, "run")

    # 3. Kahawat-Kosh right-column rows, not touching a spacing card, not the gold page
    sample = json.loads((REPO / "data/reviews/kahawat-spacing/sample.json").read_text(encoding="utf-8"))
    card_rows = {}
    for e in sample:
        card_rows.setdefault(e["page"], []).extend(e["yr"])
    cand = []
    for f in sorted((REPO / "data/ocr/kahawat-final3").glob("page_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        p = d["page"]
        if p == GOLD_KAHAWAT_PAGE or p < KAHAWAT_FIRST_BODY_PAGE:
            continue
        for k, (y0, y1, txt, *_rest) in enumerate(d["rows_r"]):
            if any(min(y1, c1) > max(y0, c0) for c0, c1 in card_rows.get(p, [])):
                continue
            t = ok_text(txt, charset)
            if t:
                cand.append((p, k, y0, y1, d["line"][1], t))
    doc = fitz.open(REPO / "pdfs/anjumshanasi/Kahawat-Kosh.pdf")
    pages = {}
    for p, k, y0, y1, xb, t in sorted(rnd.sample(cand, min(N_KAHAWAT, len(cand)))):
        if p not in pages:
            pix = doc[p - 1].get_pixmap(dpi=200, colorspace=fitz.csGRAY)
            pages = {p: np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()}
        im = pages[p]
        crop = out / "crops" / f"kahawat_p{p:03d}_r{k:02d}.png"
        Image.fromarray(im[max(0, y0):y1, xb + 2:int(0.80 * im.shape[1])]).save(crop)
        add("Kahawat-Kosh", p, k, crop.relative_to(REPO).as_posix(), t, "run")

    with open(out / "labels_other.jsonl", "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    split = {s: sum(r["split"] == s for r in rows) for s in ("train", "val")}
    print(json.dumps({"rows": len(rows), "split": split, "by_book": stats}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
