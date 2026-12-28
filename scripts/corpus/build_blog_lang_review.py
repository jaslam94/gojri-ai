"""Review page for the Gojri-only filter of the blog text (filter_gojri_blog.py).

The speaker tags a random sample of chunks: Gojri, Urdu, Same in both, Mixed, Unsure. The tagger's draft tag is hidden on the page
(no bias) and kept in the sample file. After the speaker downloads the marks, score_blog_lang_review.py gives precision and recall of
the filter.

Sample: SEED fixed. 50 chunks tagged gju, 35 urd, 35 unsure (A01), plus 5 chunks of each class from A04 when it has them.
Chunks under 30 letters are left out.

Run: py -3 -X utf8 scripts/corpus/build_blog_lang_review.py
Output (local, gitignored: the page holds third-party text): datasets/gojri-blogs/review/review.html and sample.json
"""
import argparse
import hashlib
import html
import json
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BLOGS = ROOT / "datasets/gojri-blogs"
OUT = BLOGS / "review"
SEED = 20261124
N = {"gojrizubanoadab": {"gju": 50, "urd": 35, "unsure": 35}, "rungewatan-hasan": {"gju": 5, "urd": 3, "unsure": 3}}

SITE_SLUG = "blog-language"
SITE_KEY = "blog_lang_25751dbe"
SITE_TITLE = "Gojri or Urdu? (blog text)"
SITE_TITLE_UR = "گوجری یا اردو؟ بلاگ کا متن"
SITE_SOURCE = (
    "Gojri Zuban o Adab (gojrizubanoadab.blogspot.com, Abrar Hussain Gujjar) and "
    "Rang-e-Watan (rungewatan.blogspot.com, poet Chaudhry Hasan-ud-Din)."
)
BLOG_NAMES = {"gojrizubanoadab": "Gojri Zuban o Adab", "rungewatan-hasan": "Rang-e-Watan"}
EXAMPLE_KEY = "Banjara|60|4"
EXAMPLE_BOOK = "Banjara"
EXAMPLE_PAGE = 60
EXAMPLE_ROW = 4
EXAMPLE_CHOICE = "Gojri"
MARK_VALUES = ("gju", "urd", "same", "mixed", "unsure")

SITE_JS = r"""
(function () {
  "use strict";
  var STORE_KEY = "__STORE_KEY__";
  var SLUG = "__SLUG__";
  var ALLOWED = { gju: true, urd: true, same: true, mixed: true, unsure: true };
  var marks = GR.getJSON(STORE_KEY, {});
  if (!marks || typeof marks !== "object" || Array.isArray(marks)) marks = {};
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var dirty = false;
  function setDirty(v) { dirty = !!v; GR.setUnsaved(dirty); }
  function save() { GR.setJSON(STORE_KEY, marks); }
  function count() {
    var n = cards.filter(function (c) { return typeof marks[c.dataset.id] === "string"; }).length;
    GR.setProgress(n, cards.length);
  }
  function paint(c) {
    var m = marks[c.dataset.id];
    var ok = typeof m === "string" && ALLOWED[m];
    c.classList.toggle("done", ok);
    var st = c.querySelector(".state");
    if (st) st.textContent = ok ? "done" : "";
    c.querySelectorAll("button[data-m]").forEach(function (b) {
      b.setAttribute("aria-pressed", ok && b.dataset.m === m ? "true" : "false");
    });
    count();
  }
  cards.forEach(function (c) {
    c.querySelectorAll("button[data-m]").forEach(function (b) {
      b.addEventListener("click", function () {
        marks[c.dataset.id] = b.dataset.m;
        save();
        setDirty(true);
        paint(c);
      });
    });
    paint(c);
  });
  count();
  GR.initLoad(function (obj) {
    var err = GR.validateLoad(obj, cards, function (v) { return typeof v === "string" && ALLOWED[v]; });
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


def write_site(site_dir: Path, items: list[dict], key: str) -> Path:
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    from review_site import check_cards, credits, shell

    if key != SITE_KEY:
        raise ValueError("unexpected site storage key: " + key)
    task_dir = site_dir / SITE_SLUG
    if task_dir.exists():
        shutil.rmtree(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)

    cards = []
    for i, it in enumerate(items, 1):
        n = it["id"]
        blog_name = BLOG_NAMES.get(it["blog"], it["blog"])
        body = "".join(f'<div class="l">{html.escape(t)}</div>' for t in it["text"].split("\n"))
        url = html.escape(it["url"], quote=True)
        meta = f"#{n + 1} &middot; {html.escape(blog_name)}"
        cards.append(
            f'<section class="card" data-id="{n}">'
            + shell.card_top(i, len(items), meta)
            + f'<p class="post-title ur" lang="ur" dir="rtl">'
            f'<a href="{url}" target="_blank" rel="noopener">{html.escape(it["title"])}</a></p>'
            f'<p class="post-link"><a href="{url}" target="_blank" rel="noopener">Open the blog post</a></p>'
            f'<div class="txt" dir="rtl" lang="ur">{body}</div>'
            '<div class="btns">'
            '<button type="button" class="btn" data-m="gju">Gojri</button>'
            '<button type="button" class="btn" data-m="urd">Urdu</button>'
            '<button type="button" class="btn" data-m="same">Same in both</button>'
            '<button type="button" class="btn" data-m="mixed">Mixed</button>'
            '<button type="button" class="btn" data-m="unsure">Not sure</button>'
            "</div></section>"
        )

    check_records = check_cards.load_check_cards()["tasks"]["blog-language"]
    book_pdf = {"Banjara": "anjumshanasi/Banjara.pdf", "Dil-Darya": "anjumshanasi/Dil-Darya.pdf"}
    check_html = []
    for idx, rec in enumerate(check_records, 1):
        parts = rec["id"].split("|")
        book = parts[0]
        book_title = credits.get_book(book_pdf[book]).get("title_urdu") or book
        meta = f"#{idx} &middot; {html.escape(book)}"
        body = "".join(f'<div class="l">{html.escape(t)}</div>' for t in rec["shown"].split("\n"))
        check_html.append(
            f'<section class="card" data-id="{html.escape(rec["id"], quote=True)}">'
            + shell.card_top(0, 0, meta)
            + f'<p class="post-title ur" lang="ur" dir="rtl">'
            f'<a href="#credits" target="_blank" rel="noopener">{html.escape(book_title)}</a></p>'
            f'<p class="post-link"><a href="#credits" target="_blank" rel="noopener">Open the source credits</a></p>'
            + f'<div class="txt" dir="rtl" lang="ur">{body}</div>'
            '<div class="btns">'
            '<button type="button" class="btn" data-m="gju">Gojri</button>'
            '<button type="button" class="btn" data-m="urd">Urdu</button>'
            '<button type="button" class="btn" data-m="same">Same in both</button>'
            '<button type="button" class="btn" data-m="mixed">Mixed</button>'
            '<button type="button" class="btn" data-m="unsure">Not sure</button>'
            "</div></section>"
        )
    all_cards = check_cards.merge_cards(cards, check_html)
    total = len(all_cards)

    review = json.loads(
        (ROOT / "data/reviews/prose-language/lang_tags_final_20261124.json").read_text(encoding="utf-8")
    )
    ex = review[EXAMPLE_KEY]
    if ex.get("tag") != "gju" or not ex.get("text"):
        raise ValueError("example row is not a reviewed Gojri row: " + EXAMPLE_KEY)
    ex_lines = "".join(f'<div class="l">{html.escape(t)}</div>' for t in ex["text"].split("\n"))
    example = (
        '<div class="example">'
        "<div>"
        f'<p class="meta">Example from {EXAMPLE_BOOK}, page {EXAMPLE_PAGE}, row {EXAMPLE_ROW}. '
        "Reviewed prose language tags.</p>"
        f'<div class="txt" dir="rtl" lang="ur">{ex_lines}</div>'
        f"<p>The reviewer read this row and chose {EXAMPLE_CHOICE}.</p>"
        f'<div class="answer"><b>Right answer</b><p>{EXAMPLE_CHOICE}</p></div>'
        "</div></div>"
    )

    check_books = sorted({rec["id"].split("|")[0] for rec in check_records})
    check_pdfs = [book_pdf[b] for b in check_books if b in book_pdf]
    credit_items = (
        f"<li><b>Source blogs:</b> {html.escape(SITE_SOURCE)} Each card links to its blog post.</li>"
        f"<li>Example row: {EXAMPLE_BOOK}, page {EXAMPLE_PAGE}, row {EXAMPLE_ROW}. "
        f"{credits.credit_html('anjumshanasi/Banjara.pdf')}. "
        "The example is a reviewed prose row, not one of the task cards.</li>"
    )
    for pdf in check_pdfs:
        ch = credits.credit_html(pdf)
        if ch not in credit_items:
            credit_items += f"<li>{ch}</li>"
    credits_section = '<h2 id="credits">Credits</h2><ul>' + credit_items + "</ul>" + credits.note_html()
    lead = "Read each block of text and choose the tag that matches it. Your work saves in this browser by itself."
    howto = (
        "<p>Read each block of text. Choose <b>Gojri</b> when the text is Gojri, <b>Urdu</b> when it is Urdu, "
        "<b>Same in both</b> for names, places or references that Gojri and Urdu write the same way, "
        "<b>Mixed</b> when it is part Gojri and part Urdu, and <b>Not sure</b> when you cannot tell. "
        "The link above each block opens its blog post if you want to read more.</p>" + example
    )
    extra_css = (
        ".post-title{font-size:1.3rem;line-height:2;margin:6px 0 0}"
        ".post-title a{color:var(--ink);text-decoration:none}"
        ".post-title a:hover{text-decoration:underline}"
        ".post-link{font-size:.84rem;color:var(--muted);margin:4px 0 0}"
    )
    task_js = SITE_JS.replace("__STORE_KEY__", SITE_KEY).replace("__SLUG__", SITE_SLUG)
    source_html = (
        "Gojri Zuban o Adab, Rang-e-Watan, "
        + credits.source_titles(["anjumshanasi/Banjara.pdf"] + check_pdfs)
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
        extra_css=extra_css,
    )
    out = task_dir / "index.html"
    out.write_text(page_html, encoding="utf-8")
    return out


def select_items() -> list[dict]:
    rows = [json.loads(l) for l in open(BLOGS / "chunks.jsonl", encoding="utf-8")]
    rng = random.Random(SEED)
    pick = []
    for blog, want in N.items():
        for tag, n in want.items():
            pool = [r for r in rows if r["blog"] == blog and r["tag"] == tag and r["letters"] >= 30]
            pick += rng.sample(pool, min(n, len(pool)))
    rng.shuffle(pick)
    return pick


def card_ids() -> list[str]:
    """Card ids from the builder's own blog sample draw."""
    return [str(i) for i in range(len(select_items()))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", help="write the review site page to this folder instead of the local page")
    a = ap.parse_args()
    pick = select_items()
    OUT.mkdir(parents=True, exist_ok=True)
    items = []
    cards = []
    for n, r in enumerate(pick):
        items.append({"id": n, "blog": r["blog"], "post": r["post"], "chunk": r["chunk"], "url": r["url"], "title": r["title"],
                      "draft": r["tag"], "score": r["score"], "text": r["text"]})
        body = "".join(f'<div class="l">{html.escape(t)}</div>' for t in r["text"].split("\n"))
        cards.append(f'<section class="card" data-id="{n}"><div class="meta">#{n + 1} &middot; {html.escape(r["blog"])} &middot; {html.escape(r["title"][:70])}</div>'
                     f'<div class="txt" dir="rtl">{body}</div>'
                     '<div class="btns"><button data-m="gju">1 Gojri</button><button data-m="urd">2 Urdu</button><button data-m="same">3 Same in both</button>'
                     '<button data-m="mixed">4 Mixed</button><button data-m="unsure">5 Unsure</button><span class="state"></span></div></section>')
    key = "blog_lang_" + hashlib.md5(json.dumps([[i["post"], i["chunk"]] for i in items]).encode()).hexdigest()[:8]
    if a.site:
        out = write_site(Path(a.site), items, key)
        print(len(items), "cards ->", out)
        return
    page = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Blog text: Gojri or Urdu</title><style>
:root{--bg:#fafafa;--fg:#1a1a1a;--card:#fff;--line:#d8d8d8}
@media (prefers-color-scheme:dark){:root{--bg:#161616;--fg:#eee;--card:#222;--line:#444}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.4 system-ui,sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;z-index:5}
main{max-width:900px;margin:0 auto;padding:12px 16px 80px}
.card{background:var(--card);border:2px solid var(--line);border-radius:8px;padding:10px 12px;margin:14px 0}
.meta{font-size:13px;opacity:.7}
.txt{font-size:24px;line-height:1.9;margin:4px 0}
button{font:inherit;padding:6px 12px;margin:6px 6px 0 0;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg);cursor:pointer}
.card.done{border-color:#1b7f3b}.state{font-size:13px;margin-left:6px}
</style></head><body><header><b>Is this text Gojri or Urdu?</b> &middot; <span id="count"></span> <button id="dl">Download blog_lang_tags.json</button></header><main>
<p>Tag each block of text. <b>Gojri</b>: the text is Gojri. <b>Urdu</b>: the text is Urdu. <b>Same in both</b>: names, places or references that Gojri and Urdu write the same way.
<b>Mixed</b>: part Gojri, part Urdu. Keys <b>1 to 5</b> tag the blue-marked card and move on. Your marks stay in this browser; download them at the end.</p>
""" + "\n".join(cards) + """
</main><script>
const KEY=\"""" + key + """\";let marks={};try{marks=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
const cards=[...document.querySelectorAll(".card")];let cur=0;
const NAMES={gju:"Gojri",urd:"Urdu",same:"Same in both",mixed:"Mixed",unsure:"Unsure"},KEYS={"1":"gju","2":"urd","3":"same","4":"mixed","5":"unsure"};
function save(){try{localStorage.setItem(KEY,JSON.stringify(marks))}catch(e){}count()}
function count(){document.getElementById("count").textContent=Object.keys(marks).length+" of "+cards.length+" tagged"}
function paint(c){const m=marks[c.dataset.id];c.classList.toggle("done",!!m);c.querySelector(".state").textContent=m?NAMES[m]:""}
function show(i){cur=Math.max(0,Math.min(cards.length-1,i));cards.forEach((c,k)=>c.style.outline=k==cur?"3px solid #1a5fb4":"none");cards[cur].scrollIntoView({block:"center"})}
function mark(c,m){marks[c.dataset.id]=m;save();paint(c)}
cards.forEach((c,i)=>{paint(c);c.querySelectorAll("button").forEach(b=>b.onclick=()=>{mark(c,b.dataset.m);show(i+1)})});
document.addEventListener("keydown",e=>{if(KEYS[e.key]){mark(cards[cur],KEYS[e.key]);show(cur+1);e.preventDefault()}else if(e.key=="ArrowDown"){show(cur+1);e.preventDefault()}else if(e.key=="ArrowUp"){show(cur-1);e.preventDefault()}});
document.getElementById("dl").onclick=()=>{const blob=new Blob([JSON.stringify(marks,null,1)],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="blog_lang_tags.json";a.click()};
count();show(0);
</script></body></html>"""
    (OUT / "review.html").write_text(page, encoding="utf-8")
    (OUT / "sample.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print(len(items), "cards;", dict(Counter(i["draft"] for i in items)), "->", OUT / "review.html")


if __name__ == "__main__":
    main()
