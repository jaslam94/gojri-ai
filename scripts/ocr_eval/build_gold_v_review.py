"""Build a local page where the speaker checks the small v (ڵ, ݨ) on the 12 OCR gold pages.

Why: the gold texts were written before the ڵ/ݨ rule (only Gojri-Ghazal was corrected later). The UTRNet output layer
trained on the Para 3 InPage pairs (local weights large_gojri_BminN.pth) reads ڵ and ݨ, and on two pages the print shows
the v where the gold text has plain ل or ن (local/inpage-test/README.md, 2026-12-26). The gold text is the speaker's, so
only the speaker adds the v.
Cards: every gold word that the model reads with a v the gold word lacks. Word match: difflib over the page word lists
with the v, short vowels and ک/ك, ہ/ه folded; a model word with no match (glued words) is found by the letters around
its v in the nearby gold words. The text box holds the gold word with the v put in where the model put it; the speaker
corrects it if needed. The picture is the printed row, rendered from the PDF at --dpi (rows: ocrlib.split_rows on the
cropped gold image, as ocr_page.py; the cropped image is found inside data/gold/images, which is a render of the PDF page,
or of one half of a two-page spread for the *_a_right / *_b_left pages).
Output (keep local, it holds book images): <out>/gold_v_review.html, <out>/candidates.json. The page exports
gold_v_marks.json: {card id: {m: yes|no|unsure, text}}.
Run: py -3 -X utf8 scripts/ocr_eval/build_gold_v_review.py --model-dir local/inpage-test/ft/check_BminN/gold
     --tag pipe_ftBminN --out local/gold-v-review
"""
import argparse
import base64
import csv
import difflib
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

import fitz
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ocrlib as O  # noqa: E402
from build_prose_review import CSS  # noqa: E402

GOLD = ROOT / "data/gold"
MARKS = re.compile(r"[ً-ٰٟۖ-ۭؐ-ؚ]")
FOLD = str.maketrans({"ڵ": "ل", "ݨ": "ن", "ݩ": "ن", "ك": "ک", "ه": "ہ"})
V = {"ڵ": "ل", "ݨ": "ن", "ݩ": "ن"}
ARAB = re.compile(r"[؀-ۿݐ-ݿ]")


def letters(w):
    """(folded letters, index of each letter in w): marks and non-Arabic characters left out."""
    out, idx = [], []
    for k, ch in enumerate(unicodedata.normalize("NFC", w)):
        if ARAB.match(ch) and not MARKS.match(ch) and ch not in "،۔؛؟":
            out.append(ch.translate(FOLD))
            idx.append(k)
    return "".join(out), idx


def words(text):
    res = []
    for li, line in enumerate(text.splitlines()):
        for wi, w in enumerate(line.split()):
            f, _ = letters(w)
            if f:
                res.append({"line": li, "wi": wi, "w": w, "f": f})
    return res


def v_spots(w):
    """[(letter index in the folded word, v char, folded letters of the word)]."""
    nfc = unicodedata.normalize("NFC", w)
    nfc = nfc.replace("لڵ", "ڵ").replace("نݨ", "ݨ").replace("نݩ", "ݩ")  # the model sometimes doubles the letter (نالڵ)
    f, idx = letters(nfc)
    return [(p, "ݨ" if nfc[k] in "ݨݩ" else "ڵ", f) for p, k in enumerate(idx) if nfc[k] in V]


def put_v(gold_word, model_word):
    """Gold word with the v letters of the model word put on the matching ل / ن, found by the letters around each v
    (widest window first: 2 letters before and 1 after, then narrower). Returns (word, number of v put in)."""
    g = unicodedata.normalize("NFC", gold_word)
    gf, gidx = letters(g)
    chars = list(g)
    done = 0
    for p, v, mf in v_spots(model_word):
        base = V[v]
        k = -1
        for before, after in ((2, 1), (1, 1), (2, 0), (1, 0), (0, 1)):
            lo = max(0, p - before)
            win = mf[lo:p + 1 + after]
            pos = gf.find(win)
            if pos >= 0 and len(win) >= 2:
                k = pos + (p - lo)
                if gf[k] == base:
                    break
            k = -1
        if k < 0 and p < len(gf) and gf[p] == base:  # last resort: the same letter position
            k = p
        if k >= 0 and chars[gidx[k]] == base:
            chars[gidx[k]] = v
            done += 1
    return "".join(chars), done


def find_offset(crop, full):
    """(x, y) of the cropped gold image inside the full render (same pixels, cut without scaling)."""
    c, f = np.asarray(crop.convert("L"), np.int16), np.asarray(full.convert("L"), np.int16)
    h, w = c.shape
    py = int(np.argmax(np.abs(np.diff(c, axis=1)).sum(axis=1)))  # the crop row with the most ink edges
    seg = c[py]
    win = np.lib.stride_tricks.sliding_window_view(f, w, axis=1)  # [rows, positions, w]
    for fy in range(f.shape[0]):
        hits = np.nonzero((np.abs(win[fy] - seg) <= 1).all(axis=1))[0]
        for ox in hits:
            oy = fy - py
            if 0 <= oy <= f.shape[0] - h and np.abs(f[oy:oy + h, ox:ox + w] - c).mean() < 1:
                return int(ox), int(oy)
    raise SystemExit("cropped gold image not found inside the full render")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True, help="folder with <page>_<tag>_original.txt of the model run")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dpi", type=int, default=400)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pages = {r["id"]: r for r in csv.DictReader(open(GOLD / "candidates.csv", encoding="utf-8"))}
    cards, cand = [], []
    for pid, info in pages.items():
        mpath = Path(a.model_dir) / f"{pid}_{a.tag}_original.txt"
        if not mpath.exists():
            continue
        gold_text = (GOLD / "transcriptions" / pid / f"{pid}_gold.txt").read_text(encoding="utf-8")
        model_text = mpath.read_text(encoding="utf-8")
        gw, mw = words(gold_text), words(model_text)
        sm = difflib.SequenceMatcher(None, [x["f"] for x in gw], [x["f"] for x in mw], autojunk=False)
        match = {}
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                match.update({j1 + k: i1 + k for k in range(j2 - j1)})
            elif op == "replace":
                for j in range(j1, j2):
                    r = [(difflib.SequenceMatcher(None, gw[i]["f"], mw[j]["f"]).ratio(), i) for i in range(i1, i2)]
                    if r and max(r)[0] >= 0.6:
                        match[j] = max(r)[1]
        model_lines = model_text.splitlines()
        page_cards = {}
        for j, m in enumerate(mw):
            spots = v_spots(m["w"])
            if not spots:
                continue
            i = match.get(j)
            if i is not None and re.search("[ڵݨݩ]", gw[i]["w"]):
                continue  # the gold word already has a v
            prop, n = put_v(gw[i]["w"], m["w"]) if i is not None else ("", 0)
            if n == 0:  # glued model word, or matched to a neighbour: look for the letters around the v nearby
                near = [x for jj, x in match.items() if abs(jj - j) <= 4]
                lo, hi = (min(near) - 3, max(near) + 4) if near else (0, len(gw))
                i = None
                for before, after in ((2, 1), (1, 1), (1, 0)):  # widest window of letters around the v first
                    for k in range(max(0, lo), min(len(gw), hi)):
                        if re.search("[ڵݨݩ]", gw[k]["w"]):
                            continue
                        if any(len(mf[max(0, p - before):p + 1 + after]) >= 2
                               and mf[max(0, p - before):p + 1 + after] in gw[k]["f"] for p, _v, mf in spots):
                            prop, n = put_v(gw[k]["w"], m["w"])
                            if n:
                                i = k
                                break
                    if i is not None:
                        break
            if i is None or n == 0:
                continue
            g = gw[i]
            key = f"{pid}|{g['line']}|{g['wi']}"
            if key in page_cards:
                continue
            page_cards[key] = {"id": key, "page": pid, "gold_line": g["line"], "gold_word": g["w"], "proposed": prop,
                               "model_word": m["w"], "model_line": m["line"],
                               "gold_line_text": gold_text.splitlines()[g["line"]]}
        if not page_cards:
            continue
        # printed rows: same split as ocr_page.py (arabic-mode pages; the model line index is the row index)
        crop = Image.open(GOLD / "images_cropped" / f"{pid}.png").convert("RGB")
        full = Image.open(GOLD / "images" / f"{pid}.png").convert("RGB")
        gray = np.asarray(crop.convert("L"))
        rows = O.split_rows(gray < O.otsu(gray))
        if len(rows) != len(model_lines):
            print(pid, "rows", len(rows), "model lines", len(model_lines), "-> no row pictures for this page")
            rows = None
        ox, oy = find_offset(crop, full)
        doc = fitz.open(ROOT / "pdfs" / info["source_pdf"])
        pg = doc[int(info["page_1idx"]) - 1]
        rect = pg.rect
        z = full.height / rect.height
        x_base = rect.x0 + (rect.width / 2 if pid.endswith("_right") else 0)
        for c in page_cards.values():
            img64 = ""
            if rows is not None:
                ra, rb = rows[c["model_line"]]
                y0, y1 = oy + ra - 8, oy + rb + 8
                clip = fitz.Rect(x_base + ox / z, rect.y0 + y0 / z, x_base + (ox + crop.width) / z, rect.y0 + y1 / z)
                pix = pg.get_pixmap(clip=clip, matrix=fitz.Matrix(a.dpi / 72, a.dpi / 72), colorspace=fitz.csGRAY)
                img64 = base64.b64encode(pix.tobytes("png")).decode()
            c["has_picture"] = bool(img64)
            cand.append(c)
            gl = html.escape(c["gold_line_text"]).replace(html.escape(c["gold_word"]), f'<mark>{html.escape(c["gold_word"])}</mark>', 1)
            cards.append(
                f'<section class="card" data-id="{html.escape(c["id"], quote=True)}">'
                f'<div class="meta">{html.escape(pid)} &middot; gold line {c["gold_line"] + 1} &middot; model reads '
                f'<span class="ur">{html.escape(c["model_word"])}</span></div>'
                + (f'<div class="pic"><img src="data:image/png;base64,{img64}" alt="printed row"></div>' if img64 else
                   '<div class="meta flag">No row picture for this page: look at the page image.</div>')
                + f'<div class="ctx ur">{gl}</div>'
                f'<div class="meta">Gold word now: <span class="ur">{html.escape(c["gold_word"])}</span> &middot; with the v (edit if needed):</div>'
                f'<textarea rows="1" spellcheck="false">{html.escape(c["proposed"])}</textarea>'
                '<div><button data-m="yes">Yes, the print shows the v</button><button data-m="no">No v in the print</button>'
                '<button data-m="unsure">Unsure</button> <span class="state"></span></div></section>')
        print(pid, len(page_cards), "cards")
    (out / "candidates.json").write_text(json.dumps(cand, ensure_ascii=False, indent=1), encoding="utf-8")
    css = CSS + (".pic{overflow-x:auto}.pic img{max-width:none;height:110px}.ur{font-family:'Noto Nastaliq Urdu',serif;font-size:20px}"
                 ".ctx{direction:rtl;text-align:right;font-size:22px;line-height:2;margin:6px 0}mark{background:#ffe08a;color:#000}"
                 ".card.yes{border-color:var(--ok)}.card.no{border-color:var(--bad)}")
    js = '''
let marks={};try{marks=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
function save(){try{localStorage.setItem(KEY,JSON.stringify(marks))}catch(e){}count()}
function count(){const v=Object.values(marks);document.getElementById("count").textContent=v.length+" of "+
 document.querySelectorAll(".card").length+" marked (yes "+v.filter(x=>x.m=="yes").length+", no "+v.filter(x=>x.m=="no").length+", unsure "+v.filter(x=>x.m=="unsure").length+")"}
document.querySelectorAll(".card").forEach(c=>{const id=c.dataset.id,ta=c.querySelector("textarea"),prop=ta.value;
 const paint=()=>{const m=marks[id];c.classList.remove("yes","no","unsure");if(m){c.classList.add(m.m);c.querySelector(".state").textContent=m.m;ta.value=m.text}};
 c.querySelectorAll("button").forEach(b=>b.onclick=()=>{marks[id]={m:b.dataset.m,proposed:prop,text:ta.value};save();paint()});paint()});
document.getElementById("dl").onclick=()=>{const blob=new Blob([JSON.stringify(marks,null,1)],{type:"application/json"});
 const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="gold_v_marks.json";a.click()};count();'''
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Small v on the gold pages</title><style>{css}</style></head><body>'
            '<header><b>Small v (ڵ, ݨ) on the gold pages</b> &middot; <span id="count"></span> '
            '<button id="dl">Download gold_v_marks.json</button></header><main>'
            f'<p>{len(cards)} words. The new OCR model reads a small v on these words; the gold text has none. Find the word in the '
            'printed row (the yellow word in the gold line under the picture; scroll the picture sideways if needed). '
            'If the print shows the small v, check the word in the box (fix it if the v is on the wrong letter), then click '
            '<b>Yes</b>. If the print has no v, click <b>No</b>. Your work is saved in this browser; use Download when you stop.</p>'
            + "\n".join(cards) + '</main><script>const KEY="gold_v_review_20261226";' + js + '</script></body></html>')
    (out / "gold_v_review.html").write_text(page, encoding="utf-8")
    print(len(cards), "cards ->", out / "gold_v_review.html")


if __name__ == "__main__":
    main()
