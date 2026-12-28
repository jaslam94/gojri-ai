"""Correction page for the locked test set: the speaker turns each draft into gold text.

  py -3 -X utf8 scripts/build_test_gold_page.py build [--site DIR]
      writes data/test-locked/review.html (local, gitignored). Open it in Chrome or Edge from that folder. Each card
      shows the page image and the draft in an edit box. Correct the text, click "Done", and download test_gold.json
      when you stop (work is also kept in the browser).
      With --site DIR: also writes DIR/test-pages/index.html and DIR/test-pages/img/.
  py -3 -X utf8 scripts/build_test_gold_page.py apply <test_gold.json>
      writes data/test-locked/gold/Txx_gold.txt for every page marked Done.

Gold rules (as for data/gold): letters as printed; word spaces by meaning; page numbers and headers as printed;
`[...]` for a picture or ornament; `[[...]]` only for a word that stays unreadable.
"""
import csv
import html
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "data" / "test-locked"

CSS = (":root{--bg:#fafafa;--fg:#1a1a1a;--card:#fff;--line:#ccc;--ok:#1b7f3b}"
       "@media(prefers-color-scheme:dark){:root{--bg:#161616;--fg:#eee;--card:#222;--line:#444;--ok:#5ad17b}}"
       "body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.4 system-ui,sans-serif}"
       "header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;z-index:2}"
       "main{max-width:1500px;margin:0 auto;padding:12px 16px}"
       ".card{display:grid;grid-template-columns:1fr 1fr;gap:12px;background:var(--card);border:1px solid var(--line);"
       "border-radius:8px;padding:10px;margin:12px 0}.card.done{border-color:var(--ok)}"
       "@media(max-width:900px){.card{grid-template-columns:1fr}}"
       ".card img{width:100%;height:auto;background:#fff;border:1px solid var(--line)}"
       "textarea{width:100%;box-sizing:border-box;min-height:600px;direction:rtl;text-align:right;"
       "font:24px/1.9 'Noto Nastaliq Urdu','Jameel Noori Nastaleeq',serif;background:var(--bg);color:var(--fg);"
       "border:1px solid var(--line);border-radius:4px;padding:8px}button{font:inherit;padding:5px 12px;margin:4px 8px 0 0}")
JS = ("let g={};try{g=JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){}"
      "function save(){try{localStorage.setItem(KEY,JSON.stringify(g))}catch(e){}"
      "document.getElementById('n').textContent=Object.values(g).filter(x=>x.done).length+' of '+document.querySelectorAll('.card').length+' done'}"
      "document.querySelectorAll('.card').forEach(c=>{const id=c.dataset.id,ta=c.querySelector('textarea');"
      "if(g[id]){ta.value=g[id].text;if(g[id].done)c.classList.add('done')}"
      "ta.oninput=()=>{g[id]={text:ta.value,done:false};c.classList.remove('done');save()};"
      "c.querySelector('button').onclick=()=>{g[id]={text:ta.value,done:true};c.classList.add('done');save()}});"
      "document.getElementById('dl').onclick=()=>{const a=document.createElement('a');"
      "a.href=URL.createObjectURL(new Blob([JSON.stringify(g,null,1)],{type:'application/json'}));a.download='test_gold.json';a.click()};save();")

SITE_SLUG = "test-pages"
SITE_KEY = "test_gold_v1"
SITE_TITLE = "Write the text of 20 test pages"
SITE_TITLE_UR = "بیس کتابی صفحات کا متن لکھیں"
EXAMPLE_KEY = "Dil-Darya|12|12"
EXAMPLE_BOOK = "Dil-Darya"
EXAMPLE_PAGE = 12
EXAMPLE_ROW = 12
EXAMPLE_NOTE = "The reviewer corrected the first reading and chose Done with this page."
DONE_VALUES = (True, False)
MARK_VALUES = DONE_VALUES

BOOK_TITLE = {
    "gojri-dictionary-by-dr-javaid-rahi-3.pdf": "Gojri Dictionary by Dr. Javaid Rahi, volume 3",
    "gojri-dictionary-by-dr-javaid-rahi-part-05.pdf": "Gojri Dictionary by Dr. Javaid Rahi, part 5",
    "gojri-dictionary-by-dr-javaid-rahi-part-4.pdf": "Gojri Dictionary by Dr. Javaid Rahi, part 4",
    "G-Kashmiri-Dictionary.pdf": "G-Kashmiri Dictionary",
    "Kaash.pdf": "Kaash",
    "Anjum-Shanasi.pdf": "Anjum-Shanasi",
    "gojri-history.pdf": "Gojri History",
    "Chitti-Mitti.pdf": "Chitti-Mitti",
    "Qadim-Gojri.pdf": "Qadim Gojri",
    "gojri-_iban-e-khaldoon_gojri_tr-hassan-parwaz.pdf": "Ibn-e-Khaldoon, Gojri translation",
    "Gojri_Poet_Moulana_Ismail_Zabi_Gujjar_Ku.pdf": "Gojri Poet Moulana Ismail Zabi",
    "gojri-version-of-gandhi-auto-biography-main_azmaio_such_final.pdf": "Gandhi Auto-Biography, Gojri version",
    "gojri-translation-of-bostaan_e_sadi.pdf": "Bostan-e-Saadi, Gojri translation",
    "gojri-kalam-e-_shamas_din_mehjoor-ed-dr-javaid-rahi.pdf": "Kalam-e-Shamas Din Mehjoor",
    "kalam-khuda-baksh-zar-poonch-ed-by-dr-javaid-rahi.pdf": "Kalam Khuda Baksh Zar",
    "gojri-kalam-israel-asar_-ed-dr-javaid-rahi.pdf": "Kalam Israel Asar",
    "gojri-6th-book-shingar.pdf": "Gojri 6th Book, Shingar",
    "gojri-book-iiird.pdf": "Gojri Book, 3rd",
    "GOJRI_PRIMER_Vth_BOOK_Compiled_by_Dr_Jav.pdf": "Gojri Primer, 5th Book",
    "gojri-vth-book-ed-dr-javaid-rahi.pdf": "Gojri 5th Book",
}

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
  function doneCount() { return cards.filter(function (c) { var m = marks[c.dataset.id]; return !!(m && m.done); }).length; }
  function count() { GR.setProgress(doneCount(), cards.length); }
  function paint(c) {
    var id = c.dataset.id;
    var ta = c.querySelector("textarea");
    var m = marks[id];
    ta.value = m ? m.text : ta.defaultValue;
    var done = !!(m && m.done);
    c.classList.toggle("done", done);
    var st = c.querySelector(".state");
    if (st) st.textContent = done ? "done" : "";
    var b = c.querySelector("button[data-done]");
    if (b) b.setAttribute("aria-pressed", done ? "true" : "false");
    count();
  }
  cards.forEach(function (c) {
    var id = c.dataset.id;
    var ta = c.querySelector("textarea");
    GR.bindInsert(c, ta);
    ta.addEventListener("input", function () {
      marks[id] = { text: ta.value, done: false };
      save();
      setDirty(true);
      paint(c);
    });
    var b = c.querySelector("button[data-done]");
    if (b) b.addEventListener("click", function () {
      marks[id] = { text: ta.value, done: true };
      save();
      setDirty(true);
      paint(c);
    });
    paint(c);
  });
  count();
  GR.initLoad(function (obj) {
    var err = GR.validateLoad(obj, cards, function (v) {
      return !!v && typeof v === "object" && !Array.isArray(v) &&
        typeof v.text === "string" && typeof v.done === "boolean";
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
  if (saveBtn) saveBtn.addEventListener("click", function () {
    GR.download(GR.fileName(SLUG), marks);
    setDirty(false);
  });
  GR.warnOnLeave(function () { return dirty; });
})();
"""


def build(site=None):
    cards = []
    for d in sorted((T / "drafts").glob("T*_draft.txt")):
        tid = d.name.split("_")[0]
        text = d.read_text(encoding="utf-8")
        cards.append(f'<section class="card" data-id="{tid}"><div><b>{tid}</b><br><img src="images/{tid}.png" alt="page {tid}"></div>'
                     f'<div><textarea spellcheck="false">{html.escape(text)}</textarea><button>Done</button></div></section>')
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Test gold check</title><style>{CSS}</style></head><body><header><b>Locked test set: gold text</b> &middot; '
            '<span id="n"></span> <button id="dl">Download test_gold.json</button></header><main>'
            '<p>Correct each draft against the page image: letters as printed, word spaces by meaning, [...] for pictures, '
            '[[...]] only for a word you cannot read. Click Done for each page. Download the file when you stop.</p>'
            + "".join(cards) + f'</main><script>const KEY="test_gold_v1";{JS}</script></body></html>')
    (T / "review.html").write_text(page, encoding="utf-8")
    print("wrote", T / "review.html", len(cards), "pages")
    if site is not None:
        out = write_site(Path(site))
        print("wrote", out, len(cards), "pages")


def _page_info() -> list[dict]:
    rows = list(csv.DictReader(open(T / "pages.tsv", encoding="utf-8", newline=""), delimiter="\t"))
    for r in rows:
        name = Path(r["pdf"]).name
        r["title"] = BOOK_TITLE.get(name, name)
        r["page_label"] = r["page"] + ("" if r["half"] == "full" else " " + r["half"] + " half")
    return rows


def card_ids() -> list[str]:
    """Card ids from the builder's pages table."""
    return [r["id"] for r in _page_info()]


def write_site(site_dir: Path) -> Path:
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    from PIL import Image
    from review_site import credits, shell
    from review_site.assets import write_picture

    task_dir = site_dir / SITE_SLUG
    if task_dir.exists():
        shutil.rmtree(task_dir)
    img_dir = task_dir / "img"
    img_dir.mkdir(parents=True, exist_ok=True)

    pages = _page_info()
    by_id = {r["id"]: r for r in pages}
    cards = []
    for i, r in enumerate(pages, 1):
        tid = r["id"]
        src = T / "images" / f"{tid}.png"
        if not src.exists():
            raise FileNotFoundError(src)
        shutil.copy2(src, img_dir / f"{tid}.png")
        w, h = Image.open(src).size
        first_reading = (T / "drafts" / f"{tid}_draft.txt").read_text(encoding="utf-8")
        meta = f"{tid} &middot; {html.escape(r['title'])} &middot; page {html.escape(r['page_label'])}"
        cards.append(
            f'<section class="card page-card" data-id="{html.escape(tid, quote=True)}">'
            + shell.card_top(i, len(pages), meta)
            + '<div class="page-cols">'
            '<div class="page-pic">'
            + shell.picture(f"img/{tid}.png", w, h, f"Book page {tid}, {r['title']}, page {r['page_label']}")
            + "</div>"
            '<div class="page-edit">'
            + shell.keys_row()
            + f'<textarea rows="12" spellcheck="false" dir="rtl" lang="ur" aria-label="Text for page {tid}">'
            f"{html.escape(first_reading)}</textarea>"
            '<div class="card-actions"><button type="button" class="btn" data-done>Done with this page</button></div>'
            "</div></div></section>"
        )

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
        + shell.picture(f"img/{ex_name}", ex_w, ex_h, f"Example row from {EXAMPLE_BOOK}, page {EXAMPLE_PAGE}, row {EXAMPLE_ROW}")
        + "<div>"
        f'<p class="meta">Example from {EXAMPLE_BOOK}, page {EXAMPLE_PAGE}, row {EXAMPLE_ROW}. Reviewed prose row.</p>'
        f"<p>{html.escape(EXAMPLE_NOTE)}</p>"
        '<div class="answer"><b>Right answer</b>'
        f'<p class="ur" dir="rtl" lang="ur">{html.escape(ex_truth)}</p></div>'
        "</div></div>"
    )

    credit_items = []
    for r in pages:
        credit_items.append(
            f"<li>{html.escape(r['id'])}: {html.escape(r['title'])}, page {html.escape(r['page_label'])}. "
            f"{credits.credit_html(r['pdf'])}</li>"
        )
    credit_items.append(
        "<li>Example row: Dil-Darya, page 12, row 12. "
        + credits.credit_html("anjumshanasi/Dil-Darya.pdf") + ".</li>"
    )
    credits_section = (
        '<h2 id="credits">Credits</h2><ul>' + "".join(credit_items) + "</ul>" + credits.note_html()
    )
    lead = (
        "Write the full text of each page from its picture. The box holds a first reading for you to correct. "
        "Check the letters, the word spaces, the page numbers and the headers. Your work saves in this browser by itself."
    )
    howto = (
        "<p>Start with one page. Look at the page image and read the first reading in the tall text box. Correct it: "
        "letters as printed, word spaces by meaning, page numbers and headers as printed. Write <code>[...]</code> for a "
        "picture or ornament, and <code>[[...]]</code> only for a word you cannot read. When the page is finished, choose "
        "<b>Done with this page</b>.</p>" + example
    )
    task_js = SITE_JS.replace("__STORE_KEY__", SITE_KEY).replace("__SLUG__", SITE_SLUG)
    extra_css = (
        ".page-card textarea{min-height:600px}"
        "@media(max-width:760px){.page-card textarea{min-height:420px}}"
        "@media(min-width:900px){"
        ".page-card .page-cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;align-items:stretch}"
        ".page-card .page-pic{height:calc(100vh - 57px - 66px);overflow:auto;background:transparent;"
        "border:0;border-radius:0;padding:0}"
        ".page-card .page-pic .pic-scroll{margin:0;border:1px solid var(--rule);border-radius:0;overflow:visible}"
        ".page-card .page-pic .pic-scroll img{width:100%;max-width:100%;height:auto;min-height:0}"
        ".page-card .page-edit{display:flex;flex-direction:column;gap:8px}"
        ".page-card .page-edit .keys{margin:0;flex:0 0 auto}"
        ".page-card .page-edit textarea{height:calc(100vh - 57px - 66px);min-height:0;margin:0;overflow:auto;resize:none;flex:0 0 auto}"
        ".page-card .page-edit .card-actions{margin-top:0;flex:0 0 auto}"
        "}"
    )
    page_html = shell.task_page(
        SITE_TITLE,
        SITE_SLUG,
        SITE_TITLE_UR,
        credits.source_titles([r["pdf"] for r in pages] + ["anjumshanasi/Dil-Darya.pdf"])
        + ", " + credits.source_link(),
        lead,
        howto,
        len(cards),
        "\n".join(cards),
        credits_section,
        task_js,
        extra_css=extra_css,
    )
    out = task_dir / "index.html"
    out.write_text(page_html, encoding="utf-8")
    return out


def apply(path):
    g = json.load(open(path, encoding="utf-8"))
    (T / "gold").mkdir(exist_ok=True)
    n = 0
    for tid, x in sorted(g.items()):
        if x.get("done"):
            (T / "gold" / f"{tid}_gold.txt").write_text(x["text"].rstrip() + "\n", encoding="utf-8")
            n += 1
    print("wrote", n, "gold files")


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        site_arg = None
        if "--site" in sys.argv[2:]:
            site_arg = sys.argv[sys.argv.index("--site") + 1]
        build(site_arg)
    else:
        apply(sys.argv[2])
