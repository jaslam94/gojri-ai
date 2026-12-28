"""Build a local page where the speaker checks the small v (ڵ, ݩ) on the 12 OCR gold pages.

Why: the gold texts were written before the ڵ/ݩ rule (only Gojri-Ghazal was corrected later). The UTRNet output layer
trained on the Para 3 InPage pairs (local weights large_gojri_BminN.pth) reads ڵ and ݩ, and on two pages the print shows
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
import io
import json
import math
import re
import shutil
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

BOOK_TITLE = {
    "Gojri-English-Dictionary.pdf": "Concise Gojri-English Dictionary",
    "Kahawat-Kosh.pdf": "Kahawat-Kosh",
    "Gojri-Adbiyaat.pdf": "Gojri Adbiyaat",
    "Gojri-Ghazal.pdf": "Gojri Ghazal",
    "MAHATMA_GANDHI_Tasweeran_Sangh_Kahani_by.pdf": "Mahatma Gandhi: Tasweeran Sangh Kahani",
    "kulyate_rana_fazal_hussan_ed-dr-javaid-rah.pdf": "Kulyat-e-Rana Fazal Hussain",
    "gojri-kalam-e-nazir-ahmad-nazir-nazir-ed-by-dr-javaid-rahi.pdf": "Kalam-e-Nazir Ahmad Nazir",
    "Gujjar_Qabila_Ki_Louk_Warsti_Dictionary_Vol2.pdf": "Gujjar Qabila Ki Louk Warsti Dictionary, Vol 2",
    "GOJRI_TEXT_BOOK_Series_SHINGAR_for_class.pdf": "Gojri Text Book Series Shingar for class",
    "GUJJARS_GOJRI_KI_PEHLI_KITAB_Gojri_Prime.pdf": "Gujjars Gojri Ki Pehli Kitab",
}

SITE_SLUG = "small-v"
SITE_KEY = "gold_v_review_20261226"
SITE_TITLE = "Small v on two letters"
SITE_TITLE_HTML = 'Small v on <bdi dir="rtl" lang="ur">ن</bdi> and <bdi dir="rtl" lang="ur">ل</bdi>'
SITE_TITLE_UR = "ن اور ل پر چھوٹا وی"
MARK_VALUES = ("yes", "no", "unsure")
SITE_MODEL_DIR = ROOT / "local/inpage-test/ft/check_BminN/gold"
SITE_TAG = "pipe_ftBminN"
EXAMPLE_KEY = "Banjara|60|2"
EXAMPLE_BOOK = "Banjara"
EXAMPLE_PAGE = 60
EXAMPLE_ROW = 2
EXAMPLE_NOTE = "The reviewer kept the small v in the right answer."
SITE_JS = r"""
(function () {
  "use strict";
  var STORE_KEY = "__STORE_KEY__";
  var SLUG = "__SLUG__";
  var marks = GR.getJSON(STORE_KEY, {});
  if (!marks || typeof marks !== "object" || Array.isArray(marks)) marks = {};
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var dirty = false;
  function setDirty(v) { dirty = !!v; GR.setUnsaved(dirty); }
  function save() { GR.setJSON(STORE_KEY, marks); }
  function count() {
    var n = cards.filter(function (c) { return !!marks[c.dataset.id]; }).length;
    GR.setProgress(n, cards.length);
  }
  function setEdit(c, open) {
    var edit = c.querySelector(".sv-edit");
    var toggle = c.querySelector(".sv-edit-toggle");
    if (!edit) return;
    edit.hidden = !open;
    if (toggle) toggle.setAttribute("aria-expanded", open ? "true" : "false");
  }
  function paint(c) {
    var id = c.dataset.id;
    var ta = c.querySelector("textarea");
    var m = marks[id];
    c.classList.toggle("done", !!m);
    c.classList.remove("yes", "no", "unsure");
    if (m && (m.m === "yes" || m.m === "no" || m.m === "unsure")) c.classList.add(m.m);
    var st = c.querySelector(".state");
    if (st) st.textContent = m ? "done" : "";
    c.querySelectorAll("button[data-m]").forEach(function (b) {
      b.setAttribute("aria-pressed", m && b.dataset.m === m.m ? "true" : "false");
    });
    var proposed = ta.defaultValue;
    var text = m ? m.text : proposed;
    ta.value = text;
    if (m && text !== proposed) setEdit(c, true);
    count();
  }
  cards.forEach(function (c) {
    var id = c.dataset.id;
    var ta = c.querySelector("textarea");
    var proposed = ta.defaultValue;
    var toggle = c.querySelector(".sv-edit-toggle");
    if (toggle) {
      toggle.addEventListener("click", function () {
        var edit = c.querySelector(".sv-edit");
        var opening = edit ? edit.hidden : false;
        setEdit(c, opening);
        if (opening) ta.focus();
      });
    }
    c.querySelectorAll("button[data-m]").forEach(function (b) {
      b.addEventListener("click", function () {
        marks[id] = { m: b.dataset.m, proposed: proposed, text: ta.value };
        save();
        setDirty(true);
        paint(c);
      });
    });
    GR.bindInsert(c, ta);
    ta.addEventListener("input", function () { setDirty(true); });
    paint(c);
  });
  count();
  GR.initLoad(function (obj) {
    var err = GR.validateLoad(obj, cards, function (v) {
      return !!v && typeof v === "object" && !Array.isArray(v) &&
        (v.m === "yes" || v.m === "no" || v.m === "unsure") &&
        typeof v.text === "string";
    });
    if (err) return err;
    marks = obj;
    save();
    setDirty(false);
    cards.forEach(paint);
    count();
    return "";
  });
  var saveBtn = document.getElementById("saveBtn");
  if (saveBtn) {
    saveBtn.addEventListener("click", function () {
      GR.download(GR.fileName(SLUG), marks);
      setDirty(false);
    });
  }
  GR.warnOnLeave(function () { return dirty; });
})();
"""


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
    nfc = nfc.replace("لڵ", "ڵ").replace("نݨ", "ݩ").replace("نݩ", "ݩ")  # the model sometimes doubles the letter (نالڵ)
    f, idx = letters(nfc)
    return [(p, "ݩ" if nfc[k] in "ݨݩ" else "ڵ", f) for p, k in enumerate(idx) if nfc[k] in V]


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


def find_page_cards(pid: str, gold_text: str, model_text: str) -> dict:
    """Card records for one page, in the same order as the page's model words."""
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
    return page_cards


def card_ids(model_dir: Path | str = SITE_MODEL_DIR, tag: str = SITE_TAG) -> list[str]:
    """Card ids from the same data and matching as the builder."""
    rows = list(csv.DictReader(open(GOLD / "candidates.csv", encoding="utf-8")))
    out = []
    for info in rows:
        pid = info["id"]
        mpath = Path(model_dir) / f"{pid}_{tag}_original.txt"
        if not mpath.exists():
            continue
        gold_text = (GOLD / "transcriptions" / pid / f"{pid}_gold.txt").read_text(encoding="utf-8")
        out.extend(find_page_cards(pid, gold_text, mpath.read_text(encoding="utf-8")).keys())
    return out


def _align_model():
    weights = ROOT / "local/ocr-tools/weights/large_gojri_BminN.pth"
    repo = ROOT / "local/ocr-tools/utrnet"
    if not weights.exists() or not repo.exists():
        return None
    try:
        return O.UTRNet(str(repo), str(weights))
    except Exception as exc:  # noqa: BLE001
        print("word box aligner unavailable:", type(exc).__name__, exc)
        return None


def _frame_chars(utr, img):
    probs = utr.probs(img)
    idx = probs.argmax(1).tolist()
    total = len(idx)
    out = []
    prev, start = 0, None
    for t, k in enumerate(idx):
        if k != prev:
            if prev != 0 and start is not None:
                out.append((utr.chars[prev], start, t))
            start = t if k != 0 else None
            prev = k
    if prev != 0 and start is not None:
        out.append((utr.chars[prev], start, total))
    return out, total


def _x_from_frame(t: float, total: int, width: int, rw_ratio: float) -> float:
    j = (t + 0.5) / total * O.IMG_W
    j = min(j, rw_ratio * O.IMG_W - 0.5)
    return width * (1.0 - j / (rw_ratio * O.IMG_W))


def _letters_positions(text: str):
    out = []
    for i, ch in enumerate(unicodedata.normalize("NFC", text)):
        if ARAB.match(ch) and not MARKS.match(ch) and ch not in "،۔؛؟":
            out.append((ch.translate(FOLD), i))
    return out


def find_word_box(utr, img_png: bytes, gold_line_text: str, word_index: int, cache: dict, cache_key):
    """Approximate (x0, x1) pixels of the gold word in a row image, or None."""
    if cache_key not in cache:
        img = Image.open(io.BytesIO(img_png)).convert("L")
        w, h = img.size
        rw = O.IMG_W if math.ceil(O.IMG_H * w / h) > O.IMG_W else math.ceil(O.IMG_H * w / h)
        chars, total = _frame_chars(utr, img)
        cache[cache_key] = (w, h, chars, total, rw / O.IMG_W)
    w, h, chars, total, rw_ratio = cache[cache_key]
    line = unicodedata.normalize("NFC", gold_line_text)
    tokens = line.split()
    if word_index < 0 or word_index >= len(tokens):
        return None
    offsets = []
    pos = 0
    for tok in tokens:
        j = line.find(tok, pos)
        if j < 0:
            return None
        offsets.append((j, j + len(tok)))
        pos = j + len(tok)
    lo_char, hi_char = offsets[word_index]
    gold_letters = _letters_positions(line)
    target_idx = [k for k, (_ch, off) in enumerate(gold_letters) if lo_char <= off < hi_char]
    if not target_idx:
        return None
    gf = "".join(ch for ch, _off in gold_letters)
    model_letters = []
    for raw, a, b in chars:
        for ch in raw:
            if ARAB.match(ch) and not MARKS.match(ch) and ch not in "،۔؛؟":
                model_letters.append((ch.translate(FOLD), a, b))
    mf = "".join(ch for ch, _a, _b in model_letters)
    sm = difflib.SequenceMatcher(None, gf, mf, autojunk=False)
    mapping = {}
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                mapping[i1 + k] = j1 + k
    matched = [mapping[k] for k in target_idx if k in mapping]
    if len(matched) < max(1, math.ceil(0.5 * len(target_idx))):
        return None
    js = sorted(matched)
    first, last = js[0], js[-1]

    def center(j):
        return (model_letters[j][1] + model_letters[j][2] - 1) / 2.0

    if first > 0:
        right_bound = (_x_from_frame(center(first - 1), total, w, rw_ratio)
                       + _x_from_frame(center(first), total, w, rw_ratio)) / 2.0
    else:
        right_bound = _x_from_frame(model_letters[first][1] - 0.25, total, w, rw_ratio)
    if last + 1 < len(model_letters):
        left_bound = (_x_from_frame(center(last + 1), total, w, rw_ratio)
                      + _x_from_frame(center(last), total, w, rw_ratio)) / 2.0
    else:
        left_bound = _x_from_frame(model_letters[last][2] - 0.75, total, w, rw_ratio)
    if right_bound <= left_bound:
        return None
    pad = max(6.0, 0.12 * (right_bound - left_bound))
    x0 = max(0.0, left_bound - pad)
    x1 = min(float(w), right_bound + pad)
    if x1 <= x0 or x1 - x0 > 0.6 * w:
        return None
    return x0, x1


def draw_word_box(img_png: bytes, x0: float, x1: float) -> bytes:
    from PIL import ImageDraw

    im = Image.open(io.BytesIO(img_png)).convert("RGB")
    draw = ImageDraw.Draw(im)
    w, h = im.size
    width = max(3, h // 35)
    draw.rectangle([max(0, round(x0)), 1, min(w - 1, round(x1)), h - 2],
                   outline=(255, 221, 89), width=width)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def _book_parts(pid: str, info: dict) -> tuple[str, str]:
    pdf_name = Path(info["source_pdf"]).name
    title = BOOK_TITLE.get(pdf_name, pdf_name)
    page = str(info["page_1idx"])
    if pid.endswith("_right"):
        page += " right half"
    elif pid.endswith("_left"):
        page += " left half"
    return title, page


def _gold_line_html(c: dict) -> str:
    return html.escape(c["gold_line_text"]).replace(
        html.escape(c["gold_word"]), f'<mark>{html.escape(c["gold_word"])}</mark>', 1
    )


def write_site(site_dir: Path, site_rows: list[dict], pages: dict, align_utr=None, align_cache: dict | None = None) -> Path:
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    from review_site import check_cards, credits, shell
    from review_site.assets import write_picture

    task_dir = site_dir / SITE_SLUG
    if task_dir.exists():
        shutil.rmtree(task_dir)
    img_dir = task_dir / "img"
    img_dir.mkdir(parents=True, exist_ok=True)

    def render_card(c, picture):
        meta = (
            f'{html.escape(c["book_title"])} &middot; page {html.escape(c["page_label"])} '
            f'&middot; printed line {c["gold_line"] + 1}'
        )
        with_v = c["proposed"]
        without_v = with_v.replace("\u0768", "ن").replace("\u0769", "ن").replace("ڵ", "ل")
        edit_id = "sv-edit-" + c["id"].replace("|", "_")
        return (
            f'<section class="card" data-id="{html.escape(c["id"], quote=True)}">'
            + shell.card_top(0, 0, meta)
            + picture
            + f'<div class="ctx" dir="rtl" lang="ur">{_gold_line_html(c)}</div>'
            + '<p class="sv-question"><span class="sv-q-en">Does the word in the yellow box have a small v?</span>'
            + '<span class="ur" lang="ur" dir="rtl">کیا پیلے خانے والے لفظ پر چھوٹا وی ہے؟</span></p>'
            + '<div class="card-actions sv-choices">'
            + '<button type="button" class="btn sv-choice" data-m="yes">'
            + f'<span class="sv-word ur" lang="ur" dir="rtl">{html.escape(with_v)}</span>'
            + '<span class="sv-label">With v</span>'
            + '<span class="sv-label-ur ur" lang="ur" dir="rtl">وی کے ساتھ</span></button>'
            + '<button type="button" class="btn sv-choice" data-m="no">'
            + f'<span class="sv-word ur" lang="ur" dir="rtl">{html.escape(without_v)}</span>'
            + '<span class="sv-label">No v</span>'
            + '<span class="sv-label-ur ur" lang="ur" dir="rtl">وی کے بغیر</span></button>'
            + '<button type="button" class="btn sv-choice sv-choice-unsure" data-m="unsure">'
            + '<span class="sv-label">Not sure</span>'
            + '<span class="sv-label-ur ur" lang="ur" dir="rtl">پتہ نہیں</span></button>'
            + "</div>"
            + f'<button type="button" class="sv-edit-toggle" aria-expanded="false" aria-controls="{edit_id}">'
            + '<span class="sv-toggle-en">The word is different? Type it</span>'
            + '<span class="ur" lang="ur" dir="rtl">لفظ مختلف ہے؟ لکھیں</span></button>'
            + f'<div class="sv-edit" id="{edit_id}" hidden>'
            + shell.keys_row()
            + f'<textarea rows="1" spellcheck="false" dir="rtl" lang="ur" aria-label="Word with the small v">'
            + f'{html.escape(with_v)}</textarea>'
            + "</div></section>"
        )

    cards = []
    for i, c in enumerate(site_rows):
        picture = ""
        if c["img_png"]:
            base = f"{i:03d}_{c['id'].replace('|', '_')}"
            name, w, h = write_picture(c["img_png"], img_dir, base)
            picture = shell.picture(
                f"img/{name}", w, h, f"Printed row from {c['book_title']}, page {c['page_label']}",
                fit=bool(c.get("fit")), focus=c.get("focus"),
            )
        else:
            picture = '<p class="meta">No row picture for this page: look at the page image.</p>'
        cards.append(render_card(c, picture))

    check_records = check_cards.load_check_cards()["tasks"]["small-v"]
    check_html = []
    if check_records:
        gold_lines = (GOLD / "transcriptions/gojri_ghazal/gojri_ghazal_gold.txt").read_text(encoding="utf-8").splitlines()
        gz_info = pages["gojri_ghazal"]
        gz_title, gz_page_label = _book_parts("gojri_ghazal", gz_info)
        crop = Image.open(GOLD / "images_cropped" / "gojri_ghazal.png").convert("RGB")
        full = Image.open(GOLD / "images" / "gojri_ghazal.png").convert("RGB")
        gray = np.asarray(crop.convert("L"))
        rows_g = O.split_rows(gray < O.otsu(gray))
        ox, oy = find_offset(crop, full)
        gdoc = fitz.open(ROOT / "pdfs" / gz_info["source_pdf"])
        pg = gdoc[int(gz_info["page_1idx"]) - 1]
        rect = pg.rect
        z = full.height / rect.height
        x_base = rect.x0
        row_line_map = {line_no: idx for idx, line_no in enumerate([2] + list(range(4, 23)))}
        if align_cache is None:
            align_cache = {}
        for j, rec in enumerate(check_records):
            cid = rec["id"]
            pid, line_s, wi_s = cid.split("|")
            line_no, wi = int(line_s), int(wi_s)
            line_text = gold_lines[line_no]
            tokens = line_text.split()
            shown_word = rec["shown"]
            display_word = shown_word.replace("\u0768", "ن").replace("\u0769", "ن").replace("ڵ", "ل")
            shown_tokens = list(tokens)
            shown_tokens[wi] = display_word
            ridx = row_line_map[line_no]
            ra, rb = rows_g[ridx]
            y0, y1 = oy + ra - 8, oy + rb + 8
            clip = fitz.Rect(x_base + ox / z, rect.y0 + y0 / z, x_base + (ox + crop.width) / z, rect.y0 + y1 / z)
            pix = pg.get_pixmap(clip=clip, matrix=fitz.Matrix(400 / 72, 400 / 72), colorspace=fitz.csGRAY)
            img_png = pix.tobytes("png")
            box = None
            if align_utr is not None:
                box = find_word_box(align_utr, img_png, line_text, wi, align_cache, (pid, ridx))
            if box is not None:
                img_png = draw_word_box(img_png, box[0], box[1])
                wpx = Image.open(io.BytesIO(img_png)).size[0]
                focus = ((box[0] + box[1]) / 2.0) / wpx
                fit = False
            else:
                focus, fit = None, True
            name, w, h = write_picture(img_png, img_dir, f"{len(site_rows) + j:03d}_{cid.replace('|', '_')}")
            picture = shell.picture(
                f"img/{name}", w, h, f"Printed row from {gz_title}, page {gz_page_label}",
                fit=fit, focus=focus,
            )
            check_row = {
                "id": cid,
                "book_title": gz_title,
                "page_label": gz_page_label,
                "gold_line": line_no,
                "gold_word": display_word,
                "gold_line_text": " ".join(shown_tokens),
                "proposed": shown_word,
            }
            check_html.append(render_card(check_row, picture))
        gdoc.close()
    all_cards = check_cards.merge_cards(cards, check_html)
    total = len(all_cards)

    review = json.loads((ROOT / "data/reviews/prose-banjara-dildarya/review_marks.json").read_text(encoding="utf-8"))
    ex = review[EXAMPLE_KEY]
    if ex.get("m") != "wrong" or not ex.get("text"):
        raise ValueError("example row is not a reviewed correction: " + EXAMPLE_KEY)
    ex_truth = ex["text"]
    ex_candidates = [
        ROOT / "data/ocr/prose-aws-full2" / EXAMPLE_BOOK / "crops" / f"p{EXAMPLE_PAGE:03d}" / f"L{EXAMPLE_ROW:02d}.png",
        ROOT / "data/ocr/prose-words" / EXAMPLE_BOOK / "crops" / f"p{EXAMPLE_PAGE:03d}" / f"L{EXAMPLE_ROW:02d}.png",
    ]
    ex_candidates += list((ROOT / "data/ocr").glob(f"*/{EXAMPLE_BOOK}/crops/p{EXAMPLE_PAGE:03d}/L{EXAMPLE_ROW:02d}.png"))
    ex_src = next((p for p in ex_candidates if p.exists()), None)
    if ex_src is None:
        raise FileNotFoundError("example crop is not in data/ocr: " + EXAMPLE_KEY)
    ex_name, ex_w, ex_h = write_picture(ex_src, img_dir, f"example_{EXAMPLE_BOOK}_p{EXAMPLE_PAGE:03d}_L{EXAMPLE_ROW:02d}")
    example = (
        '<div class="example">'
        + shell.picture(f"img/{ex_name}", ex_w, ex_h, f"Example row crop from {EXAMPLE_BOOK}, page {EXAMPLE_PAGE}, row {EXAMPLE_ROW}")
        + "<div>"
        f'<p class="meta">Example from {EXAMPLE_BOOK}, page {EXAMPLE_PAGE}, row {EXAMPLE_ROW}. Reviewed prose rows.</p>'
        f"<p>{html.escape(EXAMPLE_NOTE)}</p>"
        '<div class="answer"><b>Right answer</b>'
        f'<p class="ur" dir="rtl" lang="ur">{html.escape(ex_truth)}</p></div>'
        "</div></div>"
    )

    card_pages = {r["page"] for r in site_rows} | {rec["id"].split("|")[0] for rec in check_records}
    card_pdfs = [info["source_pdf"] for pid, info in pages.items() if pid in card_pages]
    credit_items = []
    for pid, info in pages.items():
        if pid not in card_pages:
            continue
        title, page = _book_parts(pid, info)
        credit_items.append(
            f"<li>{html.escape(title)}, page {html.escape(page)}. {credits.credit_html(info['source_pdf'])}</li>"
        )
    credit_items.append(
        "<li>Example row: Banjara, page 60, row 2. "
        + credits.credit_html("anjumshanasi/Banjara.pdf") + ".</li>"
    )
    credits_section = '<h2 id="credits">Credits</h2><ul>' + "".join(credit_items) + "</ul>" + credits.note_html()

    lead = (
        "Tap the word as the picture shows it. To type a different word, tap 'The word is different?'"
        ' <span class="ur sv-lead-ur" lang="ur" dir="rtl">لفظ کو تصویر کے مطابق دبائیں۔ مختلف لفظ لکھنے کے لیے ”لفظ مختلف ہے؟“ دبائیں۔</span>'
    )
    howto = (
        "<p>Start with one card. The yellow box in the printed row marks the word to check. If the print shows a "
        "small v on the word, choose <b>With v</b>. If the print has no small v, choose <b>No v</b>. If the word is "
        "different, choose <b>The word is different? Type it</b> and type the word. If you cannot tell, choose "
        "<b>Not sure</b>.</p>" + example
    )
    task_js = SITE_JS.replace("__STORE_KEY__", SITE_KEY).replace("__SLUG__", SITE_SLUG)
    source_html = (
        credits.source_titles(card_pdfs + ["anjumshanasi/Banjara.pdf"])
        + ", " + credits.source_link()
    )
    page_html = shell.task_page(
        SITE_TITLE,
        SITE_SLUG,
        SITE_TITLE_UR,
        source_html,
        lead,
        howto,
        total,
        "\n".join(all_cards),
        credits_section,
        task_js,
        title_html=SITE_TITLE_HTML,
        show_type_help=False,
    )
    out = task_dir / "index.html"
    out.write_text(page_html, encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True, help="folder with <page>_<tag>_original.txt of the model run")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dpi", type=int, default=400)
    ap.add_argument("--site", help="write the review site page to this folder")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pages = {r["id"]: r for r in csv.DictReader(open(GOLD / "candidates.csv", encoding="utf-8"))}
    cards, cand, site_rows = [], [], []
    align_utr = _align_model() if a.site else None
    align_cache = {}
    box_n = 0
    for pid, info in pages.items():
        mpath = Path(a.model_dir) / f"{pid}_{a.tag}_original.txt"
        if not mpath.exists():
            continue
        gold_text = (GOLD / "transcriptions" / pid / f"{pid}_gold.txt").read_text(encoding="utf-8")
        model_text = mpath.read_text(encoding="utf-8")
        model_lines = model_text.splitlines()
        page_cards = find_page_cards(pid, gold_text, model_text)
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
            img_png = b""
            if rows is not None:
                ra, rb = rows[c["model_line"]]
                y0, y1 = oy + ra - 8, oy + rb + 8
                clip = fitz.Rect(x_base + ox / z, rect.y0 + y0 / z, x_base + (ox + crop.width) / z, rect.y0 + y1 / z)
                pix = pg.get_pixmap(clip=clip, matrix=fitz.Matrix(a.dpi / 72, a.dpi / 72), colorspace=fitz.csGRAY)
                img_png = pix.tobytes("png")
                img64 = base64.b64encode(img_png).decode()
            c["has_picture"] = bool(img64)
            cand.append(c)
            if a.site:
                title, page_label = _book_parts(pid, info)
                row = {k: c[k] for k in ("id", "page", "gold_line", "gold_word", "proposed", "model_word", "model_line",
                                         "gold_line_text", "has_picture")}
                box = None
                if img_png and align_utr is not None:
                    wi = int(c["id"].split("|")[2])
                    box = find_word_box(align_utr, img_png, c["gold_line_text"], wi, align_cache, (pid, c["model_line"]))
                if box is not None and img_png:
                    img_png = draw_word_box(img_png, box[0], box[1])
                    wpx = Image.open(io.BytesIO(img_png)).size[0]
                    focus = ((box[0] + box[1]) / 2.0) / wpx
                    fit, has_box = False, True
                    box_n += 1
                else:
                    focus, fit, has_box = None, True, False
                row.update({"img_png": img_png, "book_title": title, "page_label": page_label,
                            "focus": focus, "fit": fit, "has_box": has_box})
                site_rows.append(row)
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
            '<header><b>Small v (ڵ, ݩ) on the gold pages</b> &middot; <span id="count"></span> '
            '<button id="dl">Download gold_v_marks.json</button></header><main>'
            f'<p>{len(cards)} words. The new OCR model reads a small v on these words; the gold text has none. Find the word in the '
            'printed row (the yellow word in the gold line under the picture; scroll the picture sideways if needed). '
            'If the print shows the small v, check the word in the box (fix it if the v is on the wrong letter), then click '
            '<b>Yes</b>. If the print has no v, click <b>No</b>. Your work is saved in this browser; use Download when you stop.</p>'
            + "\n".join(cards) + '</main><script>const KEY="gold_v_review_20261226";' + js + '</script></body></html>')
    (out / "gold_v_review.html").write_text(page, encoding="utf-8")
    print(len(cards), "cards ->", out / "gold_v_review.html")
    if a.site:
        site_out = write_site(Path(a.site), site_rows, pages, align_utr, align_cache)
        print(box_n, "of", len(site_rows), "cards got a word box ->", site_out)


if __name__ == "__main__":
    main()
