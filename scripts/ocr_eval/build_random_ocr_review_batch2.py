"""Build a local page where the speaker checks 120 random GOJRI rows of books the pipeline never saw (run prose-batch2, 2026-12-21).

The run holds four books, but only part of it is Gojri (read by page, 2026-12-21): Aks-e-Jamal and Khawab-Jazeerey are Urdu;
Zanbeel is Urdu to page 88, Punjabi on 89 to 115, Gojri on 116 to 168, then Urdu. GOJRI below lists the pages that are used.
Same row rule as the first random check (build_lang_tag_review.py: 20 or more Arabic letters, no Latin, no header), so the
error rates compare with data/reviews/random-ocr-rows/. One simple random draw over all pages, not a fixed number per book.
The text is the raw run: no gaf fix (pdf_marks/gaf_fix.py), no space model.

Run: py -3 -X utf8 scripts/ocr_eval/build_random_ocr_review_batch2.py [--n 120] [--seed 20261221] [--site DIR]
Output: data/ocr/prose-batch2/random_ocr_review.html and random_ocr_sample.json (book crops: keep them local).
With --site DIR: writes DIR/ocr-rows/index.html and DIR/ocr-rows/img/ for the review site shell. No local page is written.
"""
import argparse
import base64
import html
import io
import json
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_lang_tag_review import ok  # noqa: E402
from build_prose_review import CSS, JS  # noqa: E402

RUN = ROOT / "data/ocr/prose-batch2"
GOJRI = {"Gojri-Afsana": (9, 221), "Zanbeel": (116, 168)}

SITE_SLUG = "ocr-rows"
SITE_TITLE = "Check machine-read rows of two new books"
SITE_TITLE_UR = "نئی کتابوں کی سطریں چیک کریں"
SITE_BOOKS = ("anjumshanasi/Gojri-Afsana.pdf", "anjumshanasi/Zanbeel.pdf")
MARK_VALUES = ("ok", "wrong", "unsure")
TYPE_VALUES = ("crop", "notgojri")
EXAMPLE_KEY = "Banjara|78|15"
EXAMPLE_BOOK = "Banjara"
EXAMPLE_PAGE = 78
EXAMPLE_ROW = 15
EXAMPLE_NOTE = (
    "The reviewer saw that two words were joined, added a space and chose I fixed it."
)
KEY_CHARS = ("ݩ", "ڵ", "ھ", "۔", "،")

TASK_JS = r"""
(function () {
  "use strict";
  var STORE_KEY = "__STORE_KEY__";
  var SLUG = "__SLUG__";
  var marks = GR.getJSON(STORE_KEY, {});
  if (!marks || typeof marks !== "object" || Array.isArray(marks)) marks = {};
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var dirty = false;

  function typesOf(c) {
    return Array.prototype.slice.call(c.querySelectorAll("input[type=checkbox]:checked")).map(function (x) { return x.value; });
  }
  function stateLabel(m) {
    if (m === "ok") return "Correct as shown";
    if (m === "wrong") return "I fixed it";
    if (m === "unsure") return "Not sure";
    return m || "";
  }
  function setDirty(v) {
    dirty = !!v;
    GR.setUnsaved(dirty);
  }
  function saveMarks() {
    GR.setJSON(STORE_KEY, marks);
  }
  function doneCount() {
    return cards.filter(function (c) { return !!marks[c.dataset.id]; }).length;
  }
  function updateCount() {
    GR.setProgress(doneCount(), cards.length);
  }
  function autoGrow(c) {
    var ta = c.querySelector("textarea");
    if (!ta) return;
    ta.style.height = "auto";
    var h = Math.max(118, ta.scrollHeight + 2);
    ta.style.height = h + "px";
  }
  function paintStatus(c) {
    var m = marks[c.dataset.id];
    c.classList.toggle("done", !!m);
    c.classList.remove("ok", "wrong", "unsure");
    if (m && (m.m === "ok" || m.m === "wrong" || m.m === "unsure")) c.classList.add(m.m);
    var st = c.querySelector(".state");
    if (st) st.textContent = m ? "done" : "";
    c.querySelectorAll("button[data-m]").forEach(function (b) {
      b.setAttribute("aria-pressed", m && b.dataset.m === m.m ? "true" : "false");
    });
    updateCount();
  }
  function paint(c) {
    var m = marks[c.dataset.id];
    var ta = c.querySelector("textarea");
    var original = ta.defaultValue;
    ta.value = m ? m.text : original;
    var types = m && Array.isArray(m.types) ? m.types : [];
    c.querySelectorAll("input[type=checkbox]").forEach(function (x) {
      x.checked = types.indexOf(x.value) >= 0;
    });
    paintStatus(c);
    autoGrow(c);
  }
  function setMark(c, m) {
    var ta = c.querySelector("textarea");
    marks[c.dataset.id] = { m: m, ocr: ta.defaultValue, text: ta.value, types: typesOf(c) };
    saveMarks();
    setDirty(true);
    paint(c);
  }
  function resetCard(c) {
    var ta = c.querySelector("textarea");
    ta.value = ta.defaultValue;
    var cur = marks[c.dataset.id];
    if (cur && cur.m === "wrong") {
      delete marks[c.dataset.id];
      saveMarks();
      setDirty(true);
    }
    paint(c);
    ta.focus();
  }

  cards.forEach(function (c) {
    var id = c.dataset.id;
    var ta = c.querySelector("textarea");
    var original = ta.defaultValue;
    c.querySelectorAll("button[data-m]").forEach(function (b) {
      b.addEventListener("click", function () { setMark(c, b.dataset.m); });
    });
    var reset = c.querySelector("[data-reset]");
    if (reset) reset.addEventListener("click", function () { resetCard(c); });
    GR.bindInsert(c, ta);
    c.querySelectorAll("input[type=checkbox]").forEach(function (cb) {
      cb.addEventListener("change", function () {
        var cur = marks[id];
        if (cur) {
          cur.types = typesOf(c);
          saveMarks();
          setDirty(true);
          paintStatus(c);
        }
      });
    });
    ta.addEventListener("input", function () {
      autoGrow(c);
      var v = ta.value;
      var cur = marks[id];
      var types = typesOf(c);
      if (v !== original) {
        if (!cur || cur.m !== "wrong" || cur.text !== v || JSON.stringify(cur.types || []) !== JSON.stringify(types)) {
          marks[id] = { m: "wrong", ocr: original, text: v, types: types };
          saveMarks();
          setDirty(true);
          paintStatus(c);
        }
      }
    });
    paint(c);
  });
  updateCount();
  GR.initLoad(function (obj) {
    var err = GR.validateLoad(obj, cards, function (v) {
      return !!v && typeof v === "object" && !Array.isArray(v) &&
        (v.m === "ok" || v.m === "wrong" || v.m === "unsure") &&
        typeof v.text === "string" && Array.isArray(v.types || []);
    });
    if (err) return err;
    marks = obj;
    GR.setJSON(STORE_KEY, marks);
    setDirty(false);
    cards.forEach(paint);
    updateCount();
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


def _image_for_site(src: Path, out_dir: Path, base: str) -> tuple[str, int, int]:
    """Write one picture (WebP when it is at least 30% smaller and pixel-equal, else PNG)."""
    from PIL import Image

    im = Image.open(src)
    w, h = im.size
    png_bytes = src.read_bytes()
    webp_bytes = None
    buf = io.BytesIO()
    im.save(buf, "WEBP", lossless=True, method=6)
    candidate = buf.getvalue()
    if len(candidate) <= int(len(png_bytes) * 0.70):
        rgba = im.convert("RGBA")
        with Image.open(io.BytesIO(candidate)) as check:
            if check.size == (w, h) and check.convert("RGBA").tobytes() == rgba.tobytes():
                webp_bytes = candidate
    if webp_bytes is not None:
        dest = out_dir / (base + ".webp")
        dest.write_bytes(webp_bytes)
    else:
        dest = out_dir / (base + ".png")
        dest.write_bytes(png_bytes)
    return dest.name, w, h


def _card_html(index: int, total: int, key: str, meta: str, img_name: str, w: int, h: int, text: str, shell, show_gap: bool) -> str:
    return (
        f'<section class="card" data-id="{html.escape(key, quote=True)}">'
        + shell.card_top(index, total, html.escape(meta))
        + shell.picture(f"img/{img_name}", w, h, f"Row crop: {meta}")
        + shell.keys_row(show_gap=show_gap)
        + f'<textarea rows="2" spellcheck="false" dir="rtl" lang="ur" aria-label="Text for {html.escape(meta, quote=True)}">'
        f"{html.escape(text)}</textarea>"
        '<div class="card-actions">'
        '<button type="button" class="btn" data-m="ok">Correct as shown</button>'
        '<button type="button" class="btn" data-m="wrong">I fixed it</button>'
        '<button type="button" class="btn" data-m="unsure">Not sure</button>'
        '<button type="button" class="link-btn" data-reset>Reset text</button>'
        "</div>"
        '<div class="checks">'
        '<label><input type="checkbox" value="crop"> Picture is cut or shows another line</label>'
        '<label><input type="checkbox" value="notgojri"> This is not Gojri</label>'
        "</div>"
        "</section>"
    )


def _example_html(img_name: str, w: int, h: int, truth: str, shell) -> str:
    return (
        '<div class="example">'
        + shell.picture(f"img/{img_name}", w, h, f"Example row crop from Banjara page {EXAMPLE_PAGE} row {EXAMPLE_ROW}")
        + "<div>"
        f'<p class="meta">Example from {EXAMPLE_BOOK}, page {EXAMPLE_PAGE}, row {EXAMPLE_ROW}</p>'
        f"<p>{html.escape(EXAMPLE_NOTE)}</p>"
        '<div class="answer"><b>Right answer</b>'
        f'<p class="ur" dir="rtl" lang="ur">{html.escape(truth)}</p></div>'
        "</div>"
        "</div>"
    )


def write_site(site_dir: Path, sample: list[dict], seed: int, n: int) -> Path:
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    from review_site import check_cards, credits, shell

    task_dir = site_dir / SITE_SLUG
    if task_dir.exists():
        shutil.rmtree(task_dir)
    img_dir = task_dir / "img"
    img_dir.mkdir(parents=True, exist_ok=True)

    cards = []
    show_gap = any("\t" in r["text"] for r in sample)
    for i, r in enumerate(sample):
        src = RUN / r["book"] / "crops" / f"p{r['page']:03d}" / f"L{r['row']:02d}.png"
        if not src.exists():
            raise FileNotFoundError(src)
        base = f"{i:03d}_{r['book']}_p{r['page']:03d}_L{r['row']:02d}"
        img_name, w, h = _image_for_site(src, img_dir, base)
        meta = f"{r['book']} page {r['page']} row {r['row']}"
        cards.append(_card_html(i + 1, len(sample), r["key"], meta, img_name, w, h, r["text"], shell, show_gap))

    check_records = check_cards.load_check_cards()["tasks"]["ocr-rows"]
    check_cards_html = []
    for j, rec in enumerate(check_records):
        book, page_s, row_s = rec["id"].split("|")
        page, row = int(page_s), int(row_s)
        src = ROOT / "data/ocr/prose-aws-full2" / book / "crops" / f"p{page:03d}" / f"L{row:02d}.png"
        if not src.exists():
            raise FileNotFoundError(src)
        base = f"{len(sample) + j:03d}_{book}_p{page:03d}_L{row:02d}"
        img_name, w, h = _image_for_site(src, img_dir, base)
        meta = f"{book} page {page} row {row}"
        check_cards_html.append(_card_html(0, 0, rec["id"], meta, img_name, w, h, rec["shown"], shell, show_gap))
    all_cards = check_cards.merge_cards(cards, check_cards_html)
    total = len(all_cards)

    review_path = ROOT / "data/reviews/random-ocr-rows/review_marks_20261126.json"
    review = json.loads(review_path.read_text(encoding="utf-8"))
    ex = review[EXAMPLE_KEY]
    if ex.get("m") != "wrong" or not ex.get("text"):
        raise ValueError("example row is not a reviewed correction: " + EXAMPLE_KEY)
    truth = ex["text"]
    candidates = [
        ROOT / "data/ocr/prose-aws-full2" / EXAMPLE_BOOK / "crops" / f"p{EXAMPLE_PAGE:03d}" / f"L{EXAMPLE_ROW:02d}.png",
        ROOT / "data/ocr/prose-words" / EXAMPLE_BOOK / "crops" / f"p{EXAMPLE_PAGE:03d}" / f"L{EXAMPLE_ROW:02d}.png",
    ]
    candidates += list((ROOT / "data/ocr").glob(f"*/{EXAMPLE_BOOK}/crops/p{EXAMPLE_PAGE:03d}/L{EXAMPLE_ROW:02d}.png"))
    ex_src = next((p for p in candidates if p.exists()), None)
    if ex_src is None:
        raise FileNotFoundError("example crop is not in data/ocr: " + EXAMPLE_KEY)
    ex_base = f"example_{EXAMPLE_BOOK}_p{EXAMPLE_PAGE:03d}_L{EXAMPLE_ROW:02d}"
    ex_img, ex_w, ex_h = _image_for_site(ex_src, img_dir, ex_base)

    store_key = f"random_ocr_batch2_{seed}_{n}"
    task_js = TASK_JS.replace("__STORE_KEY__", store_key).replace("__SLUG__", SITE_SLUG)

    check_books = sorted({rec["id"].split("|")[0] for rec in check_records})
    book_pdf = {"Banjara": "anjumshanasi/Banjara.pdf", "Dil-Darya": "anjumshanasi/Dil-Darya.pdf"}
    check_pdfs = [book_pdf[b] for b in check_books if b in book_pdf]
    credit_items = "".join(f"<li>{credits.credit_html(k)}</li>" for k in SITE_BOOKS)
    credit_items += (
        f"<li>Example row: {EXAMPLE_BOOK}, page {EXAMPLE_PAGE}, row {EXAMPLE_ROW}. "
        + credits.credit_html("anjumshanasi/Banjara.pdf")
        + ".</li>"
    )
    for pdf in check_pdfs:
        ch = credits.credit_html(pdf)
        if ch not in credit_items:
            credit_items += f"<li>{ch}</li>"
    credits_section = '<h2 id="credits">Credits</h2><ul>' + credit_items + "</ul>" + credits.note_html()
    source_html = (
        credits.source_titles(list(SITE_BOOKS) + ["anjumshanasi/Banjara.pdf"] + check_pdfs)
        + ", " + credits.source_link()
    )

    lead = (
        "Compare each picture with the text box. Fix letters, marks and spaces in the box. "
        "Your work saves in this browser by itself."
    )
    verse_gap = (
        " A verse has two halves. The text box shows a wide gap between them. Do not delete the gap."
        if show_gap else ""
    )
    howto = (
        "<p>Start with one card. Look at the picture and read the text box. Fix the letters, marks and spaces in the box."
        + verse_gap + " Then choose the button that matches your work.</p>"
        + _example_html(ex_img, ex_w, ex_h, truth, shell)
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
    )
    out = task_dir / "index.html"
    out.write_text(page_html, encoding="utf-8")
    return out


def sample_rows(seed: int = 20261221, n: int = 120) -> tuple[list[dict], int]:
    pool = []
    for book, (first, last) in GOJRI.items():
        for p in range(first, last + 1):
            d = json.loads((RUN / book / "dpi300" / f"page_{p:03d}.json").read_text(encoding="utf-8"))
            pool += [{"key": f"{book}|{p}|{r['row']}", "book": book, "page": p, "row": r["row"], "text": r["text"]}
                     for r in d["rows"] if "header" not in r["flags"] and ok(r["text"])]
    return sorted(random.Random(seed).sample(pool, n), key=lambda r: (r["book"], r["page"], r["row"])), len(pool)


def card_ids() -> list[str]:
    """Card ids from the builder's own sample draw."""
    return [r["key"] for r in sample_rows()[0]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--seed", type=int, default=20261221)
    ap.add_argument("--site", help="write the review site page to this folder instead of the local page")
    a = ap.parse_args()
    sample, pool_n = sample_rows(a.seed, a.n)
    if a.site:
        out = write_site(Path(a.site), sample, a.seed, a.n)
        print(pool_n, "rows in the pool;", {b: sum(r["book"] == b for r in sample) for b in GOJRI}, "->", out)
        return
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
    print(pool_n, "rows in the pool;", {b: sum(r["book"] == b for r in sample) for b in GOJRI}, "->", out)


if __name__ == "__main__":
    main()
