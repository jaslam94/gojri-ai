"""Clip review page for the 1,229 new Common Voice 28.0 Gujari clips (one speaker, not reviewed by Common Voice).

Question: does the Common Voice sentence match what the speaker said? If it does not, the 28 to 31% word error of the
zero-shot Omnilingual models (job gojri-asr-voice-2026-12-20-09-57-12-492) is partly label noise, not model error.

The page hides all model output (no bias). It shows the audio and the Common Voice text. The listener tags each clip:
  1 Text matches   2 Speaker read it differently (type what was said in the edit line)   3 Audio unusable   4 Unsure
The sample is 50 clips drawn at random (fixed seed) from all 1,229, so the label error rate is an unbiased estimate.

Build: py -3 -X utf8 scripts/asr/perf_check/build_clip_review.py build
Score: py -3 -X utf8 scripts/asr/perf_check/build_clip_review.py score --marks <downloaded asr_clip_tags.json>
Everything is local under local/voice-test-cv28/ (gitignored). Do not commit it.
"""
import argparse
import csv
import hashlib
import html
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from asrlib import norm, read_tsv, scores  # noqa: E402

ROOT = HERE.parents[2]
D = ROOT / "local/voice-test-cv28"
MODELS = ["base7b", "base3b", "base1b"]
NAMES = {"match": "Text matches", "differs": "Read differently", "bad": "Audio unusable", "unsure": "Unsure"}


def job():
    return (D / "pred/latest.txt").read_text(encoding="utf-8").strip()


def build(a):
    ref = {r["file"]: " ".join(r["corrected_text"].split()) for r in read_tsv(D / "sheet.tsv")}
    preds = {k: {r["path"]: r["hypothesis"] for r in read_tsv(D / "pred" / job() / f"pred_{k}.tsv")} for k in MODELS}
    files = sorted(ref)
    assert len(files) == 1229, len(files)
    pick = random.Random(20261220).sample(files, 50)
    pick = sorted(pick)
    rows = [{"id": str(i + 1), "file": f, "label": ref[f], **{k: preds[k][f] for k in MODELS}} for i, f in enumerate(pick)]
    with open(D / "sample50.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["id", "file", "label"] + MODELS)
        for r in rows:
            w.writerow([r["id"], r["file"], r["label"]] + [r[k] for k in MODELS])
    out = D / "review"
    out.mkdir(exist_ok=True)
    cards = []
    for r in rows:
        assert (D / "audio" / r["file"]).exists(), r["file"]
        lab = html.escape(r["label"])
        cards.append(
            f'<section class="card" data-id="{r["id"]}"><div class="meta">#{r["id"]} of {len(rows)}</div>'
            f'<audio controls preload="none" src="../audio/{r["file"]}"></audio>'
            f'<div class="row"><span class="tag">Common Voice text<br><small>(you can edit)</small></span>'
            f'<span class="txt edit" dir="rtl" contenteditable="plaintext-only" spellcheck="false" data-orig="{lab}">{lab}</span>'
            '<button class="rs" title="Put the text back">Reset</button></div>'
            '<div class="btns"><button data-m="match">1 Text matches</button><button data-m="differs">2 Read differently</button>'
            '<button data-m="bad">3 Audio unusable</button><button data-m="unsure">4 Unsure</button><span class="state"></span></div></section>')
    key = "asr_clip_" + hashlib.md5(json.dumps([r["file"] for r in rows]).encode()).hexdigest()[:8]
    page = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Does the text match the audio?</title><style>
:root{--bg:#fafafa;--fg:#1a1a1a;--card:#fff;--line:#d8d8d8}
@media (prefers-color-scheme:dark){:root{--bg:#161616;--fg:#eee;--card:#222;--line:#444}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.4 system-ui,sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;z-index:5}
main{max-width:900px;margin:0 auto;padding:12px 16px 80px}
.card{background:var(--card);border:2px solid var(--line);border-radius:8px;padding:10px 12px;margin:14px 0}
.meta{font-size:13px;opacity:.7}
.row{display:flex;gap:12px;align-items:baseline;margin:4px 0}.tag{font-size:13px;opacity:.7;min-width:110px}
.txt{font-size:24px;line-height:1.9;flex:1}
audio{width:100%;margin:6px 0}
.edit{border:1px dashed var(--line);border-radius:6px;padding:0 8px}.edit:focus{outline:2px solid #1a5fb4}.edit.changed{border:2px solid #d98200}
.rs{margin:0;padding:2px 8px;font-size:13px}
button{font:inherit;padding:6px 12px;margin:6px 6px 0 0;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg);cursor:pointer}
.card.done{border-color:#1b7f3b}.state{font-size:13px;margin-left:6px}
</style></head><body><header><b>Does the text match what the speaker said?</b> &middot; <span id="count"></span> <button id="dl">Download asr_clip_tags.json</button></header><main>
<p>Listen to each clip, then read the Common Voice text. Keys <b>1 to 4</b> tag the blue-marked card and move on.
<b>1 Text matches</b>: the speaker read the text as written. Small spelling differences do not count.
<b>2 Read differently</b>: the speaker said other words, left words out or added words. Click the text and type what was said.
An edited text gets an orange border. <b>3 Audio unusable</b>: noise, silence, cut off, or you cannot hear the words. <b>4 Unsure</b>.
No model output is shown on this page. Your marks stay in this browser; download them at the end.</p>
""" + "\n".join(cards) + """
</main><script>
const KEY=\"""" + key + """\";let marks={};try{marks=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
const EKEY=KEY+"_edits";let edits={};try{edits=JSON.parse(localStorage.getItem(EKEY)||"{}")}catch(e){}
const cards=[...document.querySelectorAll(".card")];let cur=0;
const NAMES={match:"Text matches",differs:"Read differently",bad:"Audio unusable",unsure:"Unsure"},KEYS={"1":"match","2":"differs","3":"bad","4":"unsure"};
function save(){try{localStorage.setItem(KEY,JSON.stringify(marks))}catch(e){}count()}
function saveEdits(){try{localStorage.setItem(EKEY,JSON.stringify(edits))}catch(e){}count()}
function count(){document.getElementById("count").textContent=Object.keys(marks).length+" of "+cards.length+" tagged, "+Object.keys(edits).length+" edited"}
function paint(c){const m=marks[c.dataset.id];c.classList.toggle("done",!!m);c.querySelector(".state").textContent=m?NAMES[m]:""}
function show(i){cur=Math.max(0,Math.min(cards.length-1,i));cards.forEach((c,k)=>c.style.outline=k==cur?"3px solid #1a5fb4":"none");cards[cur].scrollIntoView({block:"center"})}
function mark(c,m){marks[c.dataset.id]=m;save();paint(c)}
cards.forEach((c,i)=>{paint(c);c.querySelectorAll("button[data-m]").forEach(b=>b.onclick=()=>{mark(c,b.dataset.m);show(i+1)});
const ed=c.querySelector(".edit"),id=c.dataset.id;
if(edits[id]!=null){ed.textContent=edits[id];ed.classList.add("changed")}
ed.addEventListener("input",()=>{const t=ed.innerText.replace(/\\s+/g," ").trim();if(t===ed.dataset.orig)delete edits[id];else edits[id]=t;ed.classList.toggle("changed",id in edits);saveEdits()});
ed.addEventListener("focus",()=>{cur=i;cards.forEach((x,k)=>x.style.outline=k==cur?"3px solid #1a5fb4":"none")});
c.querySelector(".rs").onclick=()=>{ed.textContent=ed.dataset.orig;delete edits[id];ed.classList.remove("changed");saveEdits()}});
document.addEventListener("keydown",e=>{if(e.target.isContentEditable){if(e.key=="Enter"||e.key=="Escape"){e.preventDefault();e.target.blur()}return}if(KEYS[e.key]){mark(cards[cur],KEYS[e.key]);show(cur+1);e.preventDefault()}else if(e.key=="ArrowDown"){show(cur+1);e.preventDefault()}else if(e.key=="ArrowUp"){show(cur-1);e.preventDefault()}});
document.getElementById("dl").onclick=()=>{const blob=new Blob([JSON.stringify({marks:marks,edits:edits},null,1)],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="asr_clip_tags.json";a.click()};
count();show(0);
</script></body></html>"""
    (out / "review.html").write_text(page, encoding="utf-8")
    print(len(rows), "cards ->", out / "review.html", "| sample + hidden model output ->", D / "sample50.tsv")


def score(a):
    rows = {r["id"]: r for r in read_tsv(D / "sample50.tsv")}
    data = json.load(open(a.marks, encoding="utf-8"))
    marks, edits = data["marks"], data.get("edits", {})
    tagged = {i: m for i, m in marks.items() if i in rows}
    c = Counter(tagged.values())
    print(f"{len(tagged)} of {len(rows)} clips tagged: " + ", ".join(f"{NAMES[k]} {c.get(k, 0)}" for k in NAMES))
    n = len(tagged)
    if n:
        bad = c.get("differs", 0) + c.get("bad", 0)
        print(f"Label wrong or audio unusable on {bad} of {n} ({100 * bad / n:.0f}%); 95% range for all 1,229 is about +/- {196 * (bad / n * (1 - bad / n) / n) ** 0.5:.0f} points.")
    usable = [i for i, m in tagged.items() if m in ("match", "differs")]
    truth = {i: edits.get(i, rows[i]["label"]) for i in usable}
    print(f"\nWord and character error on the {len(usable)} usable clips, truth = your text where you edited, else the Common Voice text:")
    for k in MODELS:
        s = scores([truth[i] for i in usable], [rows[i][k] for i in usable])
        print(f"  {k}: word {s['wer']:.1f}%  character {s['cer']:.1f}%  (n={s['n']})")
    print("Same clips, scored against the unedited Common Voice text:")
    for k in MODELS:
        s = scores([rows[i]["label"] for i in usable], [rows[i][k] for i in usable])
        print(f"  {k}: word {s['wer']:.1f}%  character {s['cer']:.1f}%")
    m1 = [i for i in usable if tagged[i] == "match"]
    print(f"Only clips tagged 'Text matches' ({len(m1)}):")
    for k in MODELS:
        s = scores([rows[i]["label"] for i in m1], [rows[i][k] for i in m1])
        print(f"  {k}: word {s['wer']:.1f}%  character {s['cer']:.1f}%")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    s = sub.add_parser("score")
    s.add_argument("--marks", required=True)
    a = ap.parse_args()
    build(a) if a.cmd == "build" else score(a)
