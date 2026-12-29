"""Shared parts of the Gojri AI review site pages.

CSS, header, help and rule boxes, helper name box, toolbar controls, bottom bar,
credits and takedown footer, picture zoom, and the common page JavaScript.
A page loads the font from ``fonts/`` of the site root. All URLs are relative.
"""
from __future__ import annotations

import html
import re

PREFIX = "gojri_review:"
BRAND = "Gojri AI"
REPO_URL = "https://github.com/jaslam94/gojri-ai"
CREDITS_URL = REPO_URL + "/blob/main/data/pdf-corpus/CREDITS.tsv"

ARABIC = "\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF"
AR_RE = re.compile("[" + ARABIC + "]+(?:[ \u00A0\u060C\u061B\u061F\u06D4]+[" + ARABIC + "]+)*")


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def ar(text: object) -> str:
    """An Arabic-script letter, word or mark inside English text."""
    return f'<bdi dir="rtl" lang="ur">{html.escape(str(text))}</bdi>'


def ar_naskh(text: object) -> str:
    """An Arabic-form letter in a Naskh face inside English text."""
    return f'<bdi class="naskh" dir="rtl" lang="ar">{html.escape(str(text))}</bdi>'


def bidi(text: object) -> str:
    """Escape text and put each Arabic-script run in a bdi element."""
    out = html.escape(str(text))
    return AR_RE.sub(lambda m: f'<bdi dir="rtl" lang="ur">{m.group(0)}</bdi>', out)


def font_face(prefix: str = "") -> str:
    return (
        '@font-face{font-family:"Noto Nastaliq Urdu";'
        f'src:url("{prefix}fonts/NotoNastaliqUrdu.ttf") format("truetype");'
        "font-weight:400 700;font-style:normal;font-display:swap}"
    )


BASE_CSS = r"""
*{box-sizing:border-box}
html{scroll-behavior:smooth}
:root{
  color-scheme:light;
  --page:#eef2f0;--paper:#ffffff;--ink:#16201c;--muted:#56635d;--rule:#d5ddd9;--rule-strong:#b9c5bf;
  --accent:#0e5a43;--accent-strong:#0a4635;--accent-soft:#e3f1ea;--on-accent:#ffffff;
  --hi:#fff1c7;--hi-line:#d99a00;--band:#0e4a39;--on-band:#ffffff;--on-band-muted:#bfe0d2;
  --bar:#ffffff;--focus:#d99a00;--on-ink:#ffffff;
  --sans:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
  --serif:var(--sans);
  --radius:10px;
  --nastaliq:"Noto Nastaliq Urdu", serif;
}
@media (prefers-color-scheme:dark){:root{
  color-scheme:dark;
  --page:#0d1311;--paper:#151d1a;--ink:#e6ece9;--muted:#a3b2ab;--rule:#28342f;--rule-strong:#3a4a43;
  --accent:#5cc79f;--accent-strong:#7ad6b2;--accent-soft:#16302a;--on-accent:#06140f;
  --hi:#3a3010;--hi-line:#e5b53a;--band:#0b2a21;--on-band:#ffffff;--on-band-muted:#a9cfc0;
  --bar:#151d1a;--focus:#e5b53a;--on-ink:#06140f;
}}
body{margin:0;background:var(--page);color:var(--ink);font:16.5px/1.55 var(--sans);-webkit-text-size-adjust:100%}
body.zoom-open{overflow:hidden}
a{color:var(--accent);text-underline-offset:2px}
a:hover{text-decoration-thickness:2px}
button,input,textarea{font:inherit;color:inherit}
button{cursor:pointer}
button,a,input,textarea,summary{-webkit-tap-highlight-color:transparent}
button:focus-visible,a:focus-visible,input:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.wrap{max-width:1040px;margin:0 auto;padding-left:20px;padding-right:20px}
.site-top{position:sticky;top:0;z-index:20;background:var(--band);border-bottom:0}
.site-top-in{display:flex;align-items:center;gap:12px;min-height:56px;flex-wrap:wrap}
.brand{display:inline-flex;align-items:center;min-height:44px;color:var(--on-band);font-weight:700;text-decoration:none;font-size:1.05rem;letter-spacing:.01em}
.brand-sub{color:var(--on-band-muted);font-size:.86rem}
.back{display:inline-flex;align-items:center;min-height:44px;margin-left:auto;color:var(--on-band);text-decoration:none;font-weight:600}
.site-top .back:hover{text-decoration:underline}
.site-main{padding-top:26px;padding-bottom:56px}
.task-page .site-main{padding-bottom:170px}
.task-page .site-footer{padding-bottom:130px}
h1,h2,h3{line-height:1.18;letter-spacing:-.01em;font-weight:700}
p{margin:8px 0}
.ur{font-family:var(--nastaliq);direction:rtl;unicode-bidi:plaintext;line-height:2.05;font-size:1.18em}
bdi[dir="rtl"]{font-size:1.1em}
bdi[dir="rtl"]:not(.naskh){font-family:var(--nastaliq)}
bdi[dir="ltr"]{font-family:var(--sans);unicode-bidi:isolate}
.hero{background:var(--band);color:var(--on-band);margin:-26px 0 0;padding:28px 0 34px;box-shadow:0 0 0 100vmax var(--band);clip-path:inset(0 -100vmax);text-align:left}
.hero h1{margin:0 0 .15em;color:var(--on-band);font-weight:750;font-size:clamp(1.9rem,4.4vw,3rem);text-align:left}
.hero .ur-main{display:block;text-align:right;font-size:clamp(1.35rem,2.8vw,1.9rem);margin:.05em 0 .55em;color:var(--on-band);font-weight:400;line-height:2}
.lead{font-size:1.05rem;color:var(--muted);max-width:70ch;margin:10px 0 0}
.hero .lead{color:var(--on-band-muted);font-size:1.05rem}
.steps{list-style:none;padding:0;margin:24px 0 0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;max-width:none}
.step{display:block;border:0;background:rgba(255,255,255,.08);border-radius:var(--radius);padding:14px 16px}
.step:last-child{border-bottom:0}
.step .num{display:block;font-variant-numeric:tabular-nums;color:#ffd77a;font-weight:800;font-size:1.6rem;line-height:1;margin-bottom:6px}
.step .num::after{content:""}
.step b{display:block;color:var(--on-band);font-size:1.03rem;line-height:1.4;font-weight:650}
.step .ur{display:block;font-size:1.12em;color:var(--on-band-muted);margin-top:1px;line-height:2}
.box{background:var(--paper);border:1px solid var(--rule);border-radius:var(--radius);padding:14px 18px;margin:20px 0}
details.box>summary{cursor:pointer;font-weight:700;font-size:1.1rem;min-height:44px;padding:4px 0}
details.box>summary .ur{display:block;font-weight:400;font-size:1.05em;color:var(--muted);line-height:1.95;margin-top:2px}
details.box[open]>summary{margin-bottom:10px}
.rules-list{list-style:none;padding:0;margin:8px 0 0;border-top:1px solid var(--rule)}
.rule-row{display:grid;grid-template-columns:1.6rem minmax(0,1fr) minmax(0,1fr);column-gap:16px;align-items:baseline;padding:10px 0;border-bottom:1px solid var(--rule)}
.rule-row:last-child{border-bottom:0}
.rule-num{font-variant-numeric:tabular-nums;color:var(--accent);font-weight:700;font-size:.9rem}
.rule-en{font-size:.98rem;line-height:1.5}
.rule-ur{font-family:var(--nastaliq);direction:rtl;unicode-bidi:plaintext;text-align:right;font-size:1.12em;line-height:2.05}
.rule-en bdi{font-size:1.25em;font-weight:600;line-height:1.6;padding:0 2px}
.naskh{font-family:"Noto Naskh Arabic", "Segoe UI", Tahoma, Arial, sans-serif;font-style:normal}
.rules p.note{font-size:.92rem;color:var(--muted);margin-top:12px}
.rules p.note bdi{font-size:1.2em;font-weight:600}
.rules code,.howto code{font-family:monospace;font-size:.9em}
.task-section{margin-top:30px}
.task-section h2{margin:0 0 8px;font-size:1.35rem;font-weight:700;color:var(--ink)}
.task-list{border-top:0;display:grid;gap:10px}
.task-card{display:block;border:1px solid var(--rule);border-radius:var(--radius);background:var(--paper);padding:0}
.task-card:hover{border-color:var(--accent)}
.task-row-link{display:block;padding:14px 18px;position:relative;color:var(--ink);text-decoration:none}
.task-row-head{display:flex;align-items:baseline;gap:10px;justify-content:space-between}
.task-row-title{margin:0;font-size:1.15rem;font-weight:700;line-height:1.4;color:var(--ink)}
.task-row-leader{display:none}
.task-row-ur{font-family:var(--nastaliq);direction:rtl;text-align:right;font-size:1.35em;line-height:1.95;color:var(--accent);max-width:48%;flex:0 1 auto}
.task-row-sub{display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:4px 16px;font-size:.88rem;color:var(--muted);margin-top:4px}
.task-row-link .progress-text{font-size:inherit;color:var(--muted);white-space:normal}
.task-row-link:hover .task-row-title,.task-row-link:focus-visible .task-row-title{text-decoration:none;color:var(--accent)}
.task-head h1{margin:0 0 2px;font-size:clamp(1.8rem,4.4vw,2.8rem);font-weight:750}
.task-head .ur-title{margin:0 0 8px;font-size:clamp(1.25rem,2.8vw,1.65rem);text-align:right;color:var(--accent);line-height:2}
.source{margin:8px 0 0;font-size:.86rem;color:var(--muted);max-width:110ch}
.source-title{color:var(--ink)}
.credit-field b{font-weight:600}
.howto h2{margin:0 0 2px;font-size:1.16rem}
.howto p{margin:4px 0}
.example{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(0,.92fr);gap:18px;align-items:start;margin-top:12px;padding-top:12px;border-top:1px solid var(--rule)}
.example > *{min-width:0}
.example .meta{font-size:.8rem;color:var(--muted);margin:0 0 4px}
.example .answer{margin:10px 0 0;padding:8px 0 0;border:0;border-top:1px solid var(--rule);border-radius:0;background:transparent}
.example .answer b{display:block;font-size:.82rem;color:var(--muted);font-weight:600}
.example .answer .ur{font-size:1.2em;margin:2px 0 0}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:44px;padding:8px 14px;border:1px solid var(--rule-strong);border-radius:8px;background:var(--paper);color:var(--ink);font-weight:600;text-decoration:none;line-height:1.2;text-align:center}
.btn:hover{border-color:var(--accent);color:var(--accent)}
.btn.primary{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}
.btn.primary:hover{background:var(--accent-strong);color:var(--on-accent);text-decoration:none}
.name-box{display:flex;flex-direction:column;gap:5px;background:var(--paper);border:1px solid var(--rule);border-radius:var(--radius);padding:14px 18px;margin:20px 0}
.name-box h2{margin:0;font-size:1.16rem;font-weight:700}
.name-box[hidden],.name-shown[hidden]{display:none}
.name-box label{font-size:.92rem;font-weight:400}
.name-box input{min-height:44px;max-width:380px;width:100%;padding:8px 10px;border:1px solid var(--rule-strong);border-radius:8px;background:var(--paper);font-size:1rem}
.name-box input::placeholder{color:var(--muted);opacity:1}
.hint{font-size:.86rem;color:var(--muted);margin:0}
.name-shown{display:flex;gap:10px;align-items:center;flex-wrap:wrap;font-size:.88rem;color:var(--muted);margin:14px 0;border-top:0;padding-top:0}
.link-btn{background:none;border:0;padding:8px 4px;min-height:44px;color:var(--accent);text-decoration:underline;font-weight:400}
.toolbar{display:flex;align-items:center;justify-content:space-between;gap:8px 16px;flex-wrap:wrap;margin:20px 0 0;background:var(--paper);border:1px solid var(--rule);border-radius:var(--radius);padding:8px 14px}
.toolbar label{display:inline-flex;align-items:center;gap:8px;min-height:44px;font-size:.95rem;cursor:pointer;color:var(--ink)}
.toolbar input[type=checkbox]{width:20px;height:20px;accent-color:var(--accent)}
.toolbar .toolbar-right{display:flex;align-items:center;gap:8px 12px;flex-wrap:wrap}
.toolbar .count{font-size:.88rem;color:var(--muted)}
.toolbar .load-wrap{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.load-msg{font-size:.82rem;color:var(--muted)}
.type-help{font-size:.86rem;color:var(--muted);margin:12px 0 0}
.type-help bdi{font-size:1.18em;font-weight:600}
.cards.hide-done .card.done{display:none}
.card{display:block;background:var(--paper);border:1px solid var(--rule);border-radius:var(--radius);padding:16px 18px 18px;margin:14px 0}
.card > .card-top{display:flex;align-items:center;gap:12px;margin-bottom:4px}
.card-margin{display:flex;flex-direction:row;align-items:center;gap:10px;min-width:0}
.card-count{font-variant-numeric:tabular-nums;font-size:.8rem;font-weight:700;color:var(--muted);background:var(--page);border-radius:6px;padding:2px 8px;white-space:nowrap;letter-spacing:.01em}
.state{font-size:.8rem;font-weight:600;text-align:left;min-height:1.1em;color:var(--muted);letter-spacing:.01em}
.card .state{font-size:.8rem}
.card.done{border-color:var(--accent);box-shadow:inset 4px 0 0 var(--accent)}
.card.done .state{color:var(--accent)}
.meta{font-size:.82rem;color:var(--muted)}
.card .meta{font-size:.84rem}
.card-top .meta{font-size:.88rem;color:var(--muted)}
.card img{display:block;width:100%;height:auto;max-width:100%;margin:0;background:#fff;border:0;border-radius:0}
.pic-scroll{margin:12px 0 0;background:#fff;border:1px solid var(--rule);border-radius:8px;overflow-x:auto;overflow-y:hidden}
.pic-scroll.pic-fit{overflow-x:hidden}
.pic-scroll+.pic-scroll{margin-top:8px}
.pic-scroll img{display:block;width:100%;max-width:100%;height:auto;margin:0;border:0;border-radius:0}
.pic-scroll.pic-fit img{width:100%;max-width:100%;min-height:0;height:auto}
.zoomable{cursor:zoom-in}
.keys{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:12px 0 0;font-size:.8rem;color:var(--muted)}
.key{min-width:44px;min-height:44px;padding:0 9px;border:1px solid var(--rule);border-radius:8px;background:var(--page);color:var(--ink);font-family:var(--nastaliq);font-size:1.3rem;line-height:1.5}
.key:hover{border-color:var(--accent);color:var(--accent)}
.key-gap{font-family:var(--sans);font-size:.82rem;font-weight:600;padding:0 12px;min-width:56px}
textarea{display:block;width:100%;min-height:118px;margin:10px 0 0;padding:10px 12px;border:1px solid var(--rule-strong);border-radius:8px;background:var(--paper);font-family:var(--nastaliq);font-size:1.5em;line-height:2;direction:rtl;text-align:right;white-space:pre-wrap;resize:vertical;tab-size:4;-moz-tab-size:4}
textarea:focus{outline:0;border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
.card-actions{display:flex;align-items:stretch;gap:0;flex-wrap:wrap;margin-top:12px}
.card-actions .btn{padding:8px 13px;border-radius:0;margin-left:-1px}
.card-actions .btn:first-child{border-radius:8px 0 0 8px;margin-left:0}
.card-actions .btn:nth-last-child(1 of .btn){border-radius:0 8px 8px 0}
.card-actions .btn[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:var(--on-accent);position:relative;z-index:1}
.card-actions .link-btn{margin-left:12px}
.sv-question{margin:12px 0 0;font-weight:600;line-height:1.4}
.sv-question .ur{display:block;font-weight:400;color:var(--muted);margin-top:2px;line-height:2;text-align:right}
.lead .sv-lead-ur{display:block;font-size:1.05rem;line-height:2;text-align:right;margin-top:4px}
.sv-choice{display:inline-flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;min-height:44px;padding:8px 14px;text-align:center;line-height:1.2}
.card-actions.sv-choices .sv-choice{min-width:140px;gap:4px;padding:10px 16px;line-height:1.25}
.card-actions.sv-choices .sv-choice .sv-word{display:block;font-size:34px;line-height:1.55}
.card-actions.sv-choices .sv-choice .sv-label{display:block;font-size:15px;font-weight:600;line-height:1.25;color:inherit}
.card-actions.sv-choices .sv-choice .sv-label-ur{display:block;font-size:15px;font-weight:400;line-height:1.85;color:inherit}
.sv-edit-toggle{display:inline-flex;align-items:center;justify-content:flex-start;gap:6px;min-height:44px;width:auto;max-width:100%;margin-top:8px;padding:10px 0;background:none;border:0;color:var(--muted);font:inherit;font-size:.82rem;line-height:1.5;flex-wrap:wrap;row-gap:0;white-space:normal;text-align:left;cursor:pointer}
.sv-edit-toggle span{text-decoration:underline;text-underline-offset:2px;white-space:nowrap}
.sv-edit-toggle .ur{display:inline;font-size:15px;line-height:1.7;color:inherit;text-decoration:underline;text-underline-offset:2px}
.sv-edit{margin-top:10px}
.sv-edit[hidden]{display:none}
.checks{display:flex;flex-wrap:wrap;gap:2px 18px;margin-top:10px}
.checks label{display:inline-flex;align-items:center;gap:7px;min-height:44px;font-size:.92rem;color:var(--muted)}
.checks input{width:20px;height:20px;accent-color:var(--accent)}
.ctx{direction:rtl;text-align:right;font-family:var(--nastaliq);font-size:1.35em;line-height:2.05;margin:14px 0 4px}
.ctx mark,mark{background:var(--hi);text-decoration:none;box-shadow:inset 0 -2px 0 var(--hi-line);border-radius:3px;padding:0 3px}
.txt{direction:rtl;text-align:right;font-family:var(--nastaliq);font-size:1.42em;line-height:2.05;margin:10px 0 0}
.card .txt .l{display:block}
.btns{display:flex;flex-wrap:wrap;gap:0;align-items:stretch;margin-top:14px}
.btns .btn{margin-left:-1px}
.btns .btn:first-child{border-radius:8px 0 0 8px;margin-left:0}
.btns .btn:last-child{border-radius:0 8px 8px 0}
.btns .btn[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:var(--on-accent);position:relative;z-index:1}
.index-link{display:inline-block;margin-top:8px;font-size:.86rem;color:var(--accent)}
.bottom-bar{position:fixed;left:0;right:0;bottom:0;z-index:50;background:var(--bar);border-top:1px solid var(--rule);padding:9px 0 calc(9px + env(safe-area-inset-bottom))}
.bottom-in{display:flex;align-items:center;gap:8px 10px;flex-wrap:wrap}
.progress-text{font-size:.9rem;color:var(--muted);white-space:nowrap}
.save-state{font-size:.78rem;color:var(--accent);white-space:nowrap}
.bottom-in .spacer{flex:1 1 auto}
.bottom-in .btn{padding:8px 14px;white-space:nowrap}
.send-overlay{position:fixed;inset:0;z-index:90;background:rgba(12,10,6,.62);display:grid;place-items:end center;padding:16px}
.send-overlay[hidden]{display:none}
.send-panel{width:100%;max-width:680px;max-height:86vh;overflow:auto;background:var(--paper);color:var(--ink);border:0;border-radius:14px 14px 0 0;padding:18px 20px}
.send-panel h2{margin:0 0 6px;font-size:1.25rem}
.send-panel ol{padding-left:1.3em;display:grid;gap:9px;margin:8px 0 0}
.send-panel ul{padding-left:1.2em;display:grid;gap:5px;margin:6px 0 0}
.send-panel .close-row{display:flex;justify-content:flex-end;margin-bottom:2px}
.zoom-box{position:fixed;inset:0;z-index:120;background:rgba(8,6,3,.96);display:flex;flex-direction:column}
.zoom-box[hidden]{display:none}
.zoom-bar{flex:0 0 auto;display:flex;justify-content:flex-end;padding:8px 10px}
.zoom-close{min-height:48px;min-width:48px;padding:8px 16px;border:0;border-radius:2px;background:#fff;color:#111;font:600 1rem var(--sans);cursor:pointer}
.zoom-scroll{flex:1 1 auto;overflow:auto;-webkit-overflow-scrolling:touch;padding:0 8px 18px;touch-action:pan-x pan-y pinch-zoom;text-align:center}
.zoom-scroll img{display:block;width:auto;max-width:none;height:auto;margin:0 auto;background:#fff;border-radius:0}
.site-footer{margin-top:40px;padding:22px 0 34px;background:transparent;border-top:1px solid var(--rule);color:var(--muted)}
.site-footer h2{margin:0 0 4px;font-size:1.05rem;color:var(--ink)}
.site-footer p{margin:6px 0;font-size:.86rem;line-height:1.55}
.site-footer .takedown{font-weight:600;color:var(--ink)}
.site-footer a{color:var(--accent)}
.card[hidden]{display:none}
@media (max-width:899px){
  .rule-row{grid-template-columns:1.6rem minmax(0,1fr);row-gap:2px}
  .rule-ur{grid-column:2;text-align:right}
}
@media (max-width:760px){
  .wrap{padding-left:14px;padding-right:14px}
  .steps{grid-template-columns:minmax(0,1fr);gap:8px}
  .hero{padding-top:20px;padding-bottom:24px}
  .example{grid-template-columns:minmax(0,1fr)}
  textarea{font-size:1.45em}
  .hero .ur-main{font-size:clamp(1.2rem,5.4vw,1.5rem)}
  .task-row-ur{max-width:52%}
  .task-head .ur-title{font-size:clamp(1.15rem,5.2vw,1.5rem)}
  .task-row-link{padding:12px 14px}
  .card{padding:14px 14px 16px}
}
@media (max-width:599px){
  .pic-scroll img{width:auto;max-width:none;min-height:56px;height:auto}
  .task-row-head{display:block}
  .task-row-ur{display:block;max-width:100%;text-align:right;margin-top:2px}
  .task-row-sub{display:block}
  .task-row-meta,.task-row-link .progress-text{display:block}
  .task-row-link .progress-text{margin-top:2px}
  .card-actions.sv-choices{flex-direction:column;align-items:stretch}
  .card-actions.sv-choices .sv-choice{width:100%;margin-left:0;margin-top:-1px;border-radius:8px;white-space:normal}
  .card-actions.sv-choices .sv-choice:first-child{margin-top:0;border-radius:8px}
  .card-actions.sv-choices .sv-choice:nth-last-child(1 of .btn){border-radius:8px}
}
@media (max-width:560px){
  .bottom-in{gap:6px 8px}
  .progress-text{font-size:.82rem}
  .save-state{order:10;flex:1 1 100%}
  .bottom-in .spacer{display:none}
  .bottom-in .btn{padding:8px 11px;min-height:44px;font-size:.92rem}
  .card-actions .btn{padding:8px 9px;font-size:.86rem;white-space:nowrap}
  .btns .btn{padding:8px 4px;font-size:.86rem;white-space:nowrap;min-width:44px}
}
"""


COMMON_JS = r"""
(function () {
  "use strict";
  var PREFIX = "gojri_review:";
  var GR = window.GR = {};
  GR.PREFIX = PREFIX;
  GR.key = function (k) { return PREFIX + k; };
  GR.getJSON = function (k, fallback) {
    try {
      var s = localStorage.getItem(PREFIX + k);
      return s === null ? fallback : JSON.parse(s);
    } catch (e) { return fallback; }
  };
  GR.setJSON = function (k, v) {
    try { localStorage.setItem(PREFIX + k, JSON.stringify(v)); } catch (e) {}
  };
  GR.getString = function (k) {
    try { return localStorage.getItem(PREFIX + k); } catch (e) { return null; }
  };
  GR.setString = function (k, v) {
    try { localStorage.setItem(PREFIX + k, v); } catch (e) {}
  };
  GR.remove = function (k) {
    try { localStorage.removeItem(PREFIX + k); } catch (e) {}
  };
  GR.getName = function () { return (GR.getString("name") || "").trim(); };
  GR.safeName = function (name) {
    var s = String(name || "").trim().replace(/[^A-Za-z0-9-]/g, "-").slice(0, 30);
    return s || "helper";
  };
  GR.today = function () {
    var d = new Date();
    function p(n) { return String(n).padStart(2, "0"); }
    return "" + d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate());
  };
  GR.fileName = function (slug) {
    return slug + "_" + GR.safeName(GR.getName()) + "_" + GR.today() + ".json";
  };
  GR.download = function (filename, obj) {
    var blob = new Blob([JSON.stringify(obj, null, 1)], { type: "application/json" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  };
  GR.setProgress = function (done, total) {
    var p = document.getElementById("progress");
    if (p) p.textContent = done + " of " + total + " done";
    var t = document.getElementById("topCount");
    if (t) t.textContent = done + " of " + total + " done";
  };
  GR.setUnsaved = function (on) {
    var u = document.getElementById("unsaved");
    if (u) u.hidden = !on;
  };
  GR.warnOnLeave = function (isDirty) {
    window.addEventListener("beforeunload", function (e) {
      if (isDirty && isDirty()) {
        e.preventDefault();
        e.returnValue = "You have work that is not saved to a file";
        return e.returnValue;
      }
    });
  };
  GR.stateLabel = function (m) {
    if (m === "ok") return "Correct as shown";
    if (m === "wrong") return "I fixed it";
    if (m === "unsure") return "Not sure";
    if (m === "yes") return "With v";
    if (m === "no") return "No v";
    if (m === "fixed") return "I fixed it";
    if (m === "gju") return "Gojri";
    if (m === "urd") return "Urdu";
    if (m === "same") return "Same in both";
    if (m === "mixed") return "Mixed";
    return m || "";
  };
  GR.insertText = function (ta, text) {
    ta.focus();
    var start = ta.selectionStart;
    var end = ta.selectionEnd;
    if (typeof ta.setRangeText === "function" && start !== null && end !== null) {
      ta.setRangeText(text, start, end, "end");
    } else {
      ta.value += text;
    }
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  };
  GR.bindInsert = function (root, ta) {
    root.querySelectorAll("button[data-insert-code],button[data-insert],button[data-insert-tab]").forEach(function (b) {
      b.addEventListener("click", function () {
        var text = b.hasAttribute("data-insert-tab") ? "\t" :
          (b.hasAttribute("data-insert-code") ? String.fromCharCode(parseInt(b.getAttribute("data-insert-code"), 10)) : b.getAttribute("data-insert"));
        GR.insertText(ta, text);
      });
    });
  };
  GR.initSendBox = function () {
    var open = document.getElementById("howBtn");
    var box = document.getElementById("howBox");
    var close = document.getElementById("closeHow");
    if (!open || !box) return;
    function show() {
      box.hidden = false;
      open.setAttribute("aria-expanded", "true");
      if (close) close.focus();
    }
    function hide() {
      box.hidden = true;
      open.setAttribute("aria-expanded", "false");
      open.focus();
    }
    open.addEventListener("click", show);
    if (close) close.addEventListener("click", hide);
    box.addEventListener("click", function (e) { if (e.target === box) hide(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !box.hidden) hide();
    });
  };
  GR.initName = function () {
    var box = document.getElementById("nameBox");
    if (!box) return;
    var inp = document.getElementById("helperName");
    var shown = document.getElementById("nameShown");
    var valueEl = document.getElementById("nameValue");
    var change = document.getElementById("changeName");
    function render() {
      var n = GR.getName();
      if (n) {
        box.hidden = true;
        if (shown) shown.hidden = false;
        if (valueEl) valueEl.textContent = n;
      } else {
        box.hidden = false;
        if (shown) shown.hidden = true;
      }
    }
    if (inp) {
      inp.value = GR.getName();
      inp.addEventListener("input", function () {
        if (inp.value.trim()) GR.setString("name", inp.value);
        else GR.remove("name");
      });
      inp.addEventListener("blur", function () {
        if (inp.value.trim()) render();
      });
    }
    if (change) {
      change.addEventListener("click", function () {
        if (shown) shown.hidden = true;
        box.hidden = false;
        if (inp) { inp.focus(); inp.select(); }
      });
    }
    render();
  };
  GR.initHowto = function () {
    document.querySelectorAll("details[data-seen-key]").forEach(function (d) {
      var key = d.getAttribute("data-seen-key");
      if (GR.getString(key)) {
        d.open = false;
      } else {
        d.open = true;
        GR.setString(key, "1");
      }
    });
  };
  GR.validateLoad = function (obj, cards, checkValue) {
    var known = {};
    cards.forEach(function (c) { known[c.dataset.id] = true; });
    var keys = Object.keys(obj);
    for (var i = 0; i < keys.length; i++) {
      if (!known[keys[i]]) return "This file holds a card that is not on this page.";
      if (!checkValue(obj[keys[i]])) return "This file does not match this task.";
    }
    return "";
  };
  GR.initZoom = function () {
    var box = document.getElementById("zoomBox");
    var scroll = box ? box.querySelector(".zoom-scroll") : null;
    var close = document.getElementById("zoomClose");
    if (!box || !scroll) return;
    var last = null;
    function show(src, alt) {
      last = document.activeElement;
      scroll.innerHTML = "";
      var img = document.createElement("img");
      img.src = src;
      img.alt = alt || "";
      scroll.appendChild(img);
      function placeImage() { GR.focusPicture(scroll, img); }
      if (img.complete && img.naturalWidth > 0) placeImage();
      else img.addEventListener("load", placeImage, { once: true });
      box.hidden = false;
      document.body.classList.add("zoom-open");
      if (close) close.focus();
    }
    function hide() {
      box.hidden = true;
      scroll.innerHTML = "";
      document.body.classList.remove("zoom-open");
      if (last && last.focus) last.focus();
    }
    document.querySelectorAll("img.zoomable").forEach(function (im) {
      im.setAttribute("tabindex", "0");
      im.setAttribute("role", "button");
      im.setAttribute("aria-label", (im.getAttribute("alt") || "Picture") + ". Open full screen.");
      im.addEventListener("click", function () { show(im.currentSrc || im.src, im.alt); });
      im.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); show(im.currentSrc || im.src, im.alt); }
      });
    });
    if (close) close.addEventListener("click", hide);
    box.addEventListener("click", function (e) { if (e.target === box) hide(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !box.hidden) hide();
    });
  };
  GR.focusPicture = function (wrap, img) {
    if (!img.naturalWidth || wrap.scrollWidth <= wrap.clientWidth + 1) return;
    if (wrap.hasAttribute("data-focus")) {
      var frac = parseFloat(wrap.getAttribute("data-focus"));
      if (isFinite(frac)) {
        var maxScroll = wrap.scrollWidth - wrap.clientWidth;
        var target = frac * img.getBoundingClientRect().width;
        wrap.scrollLeft = Math.max(0, Math.min(maxScroll, target - wrap.clientWidth / 2));
        return;
      }
    }
    var maxW = 400;
    var scale = Math.min(1, maxW / img.naturalWidth);
    var cw = Math.max(1, Math.round(img.naturalWidth * scale));
    var ch = Math.max(1, Math.round(img.naturalHeight * scale));
    var right = cw;
    try {
      var c = document.createElement("canvas");
      c.width = cw;
      c.height = ch;
      var ctx = c.getContext("2d");
      ctx.drawImage(img, 0, 0, cw, ch);
      var data = ctx.getImageData(0, 0, cw, ch).data;
      right = 0;
      for (var x = cw - 1; x >= 0; x--) {
        var dark = false;
        for (var y = 0; y < ch; y++) {
          var i = (y * cw + x) * 4;
          if (data[i + 3] > 32 && (data[i] < 190 || data[i + 1] < 190 || data[i + 2] < 190)) { dark = true; break; }
        }
        if (dark) { right = x + 1; break; }
      }
    } catch (e) {}
    if (!right) right = cw;
    var px = right / scale;
    var maxScroll = wrap.scrollWidth - wrap.clientWidth;
    wrap.scrollLeft = Math.max(0, Math.min(maxScroll, px - wrap.clientWidth));
  };
  document.querySelectorAll(".pic-scroll").forEach(function (wrap) {
    var img = wrap.querySelector("img");
    if (!img) return;
    function apply() { GR.focusPicture(wrap, img); }
    if (img.complete && img.naturalWidth > 0) apply();
    else img.addEventListener("load", apply, { once: true });
  });
  GR.initLoad = function (onLoad) {
    var btn = document.getElementById("loadBtn");
    var input = document.getElementById("loadFile");
    var msg = document.getElementById("loadMsg");
    if (!btn || !input) return;
    function say(text) {
      if (msg) { msg.textContent = text; msg.hidden = false; }
    }
    btn.addEventListener("click", function () { input.click(); });
    input.addEventListener("change", function () {
      var f = input.files && input.files[0];
      if (!f) return;
      if (f.size > 2 * 1024 * 1024) {
        say("This file is larger than 2 MB.");
        input.value = "";
        return;
      }
      var r = new FileReader();
      r.onload = function () {
        try {
          var obj = JSON.parse(String(r.result));
          if (!obj || typeof obj !== "object" || Array.isArray(obj)) throw new Error("not an object");
          var err = onLoad(obj);
          if (err) say(err);
          else say("File loaded. Check the cards.");
        } catch (e) {
          say("This file is not a saved review file.");
        }
        input.value = "";
      };
      r.readAsText(f);
    });
  };
  var onlyTodo = document.getElementById("onlyTodo");
  var cardsEl = document.getElementById("cards");
  if (onlyTodo && cardsEl) {
    onlyTodo.addEventListener("change", function () {
      cardsEl.classList.toggle("hide-done", onlyTodo.checked);
    });
  }
  GR.initSendBox();
  GR.initName();
  GR.initHowto();
  GR.initZoom();
})();
"""


def page(title: str, prefix: str, body_class: str, body: str, scripts: tuple[str, ...] = (), extra_css: str = "") -> str:
    """Return a complete HTML page with the shared font and CSS."""
    tags = "\n".join("<script>" + s + "</script>" for s in scripts)
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"<title>{esc(title)}</title>\n"
        '<link rel="icon" href="data:,">\n'
        f"<style>{font_face(prefix)}{BASE_CSS}{extra_css}</style>\n"
        "</head>\n"
        f'<body class="{esc(body_class)}">\n'
        f"{body}\n"
        f"{tags}\n"
        "</body>\n"
        "</html>\n"
    )


def site_header(home: str, back: bool = False) -> str:
    back_link = f'<a class="back" href="{esc(home)}">&larr; All tasks</a>' if back else ""
    return (
        '<header class="site-top"><div class="wrap site-top-in">'
        f'<a class="brand" href="{esc(home)}">{esc(BRAND)}</a>'
        '<span class="brand-sub">Review site</span>'
        f"{back_link}"
        "</div></header>"
    )


def name_box() -> str:
    return (
        '<div id="nameBox" class="name-box">'
        "<h2>Your name</h2>"
        '<label for="helperName">Name or nickname <span class="hint">(shown with the work you send)</span></label>'
        '<input id="helperName" name="helperName" type="text" maxlength="40" autocomplete="nickname" placeholder="For example: Aslam, or Gujjar reader">'
        '<p class="hint">Not required. If this is empty, the file name uses helper.</p>'
        "</div>"
        '<p id="nameShown" class="name-shown" hidden>Name for this file: '
        '<b id="nameValue"></b> <button type="button" id="changeName" class="link-btn">Change name</button></p>'
    )


def load_control() -> str:
    return (
        '<span class="load-wrap">'
        '<button type="button" id="loadBtn" class="btn">Load my saved file</button>'
        '<input type="file" id="loadFile" accept="application/json,.json" hidden>'
        '<span id="loadMsg" class="load-msg" role="status" hidden></span>'
        "</span>"
    )


def toolbar(total: int) -> str:
    return (
        '<label><input type="checkbox" id="onlyTodo"> Show only cards not done</label>'
        '<span class="toolbar-right">'
        f'<span id="topCount" class="count">0 of {total} done</span>'
        f"{load_control()}"
        "</span>"
    )


RULES = (
    ("Write the letters as the picture shows them.", "تصویر میں حروف جیسے لکھے ہیں، ویسے ہی لکھیں۔"),
    (
        "Spaces follow meaning. Put a space between two words even when the print joins them.",
        "لفظوں کے بیچ فاصلہ معنی کے مطابق رکھیں۔ اگر چھپائی میں دو لفظ جڑے ہوں، تب بھی ان کے بیچ فاصلہ دیں۔",
    ),
    (f"Put a space after {ar('۔')} and after {ar('،')}.", "۔ اور ، کے بعد ایک فاصلہ دیں۔"),
    (f"{ar('ن')} with a small v on top is written {ar('ݩ')}.", "جس ن کے اوپر چھوٹا وی ہو، اسے ݩ لکھیں۔"),
    (f"{ar('ل')} with a small v on top is written {ar('ڵ')}.", "جس ل کے اوپر چھوٹا وی ہو، اسے ڵ لکھیں۔"),
    (
        f"{ar('ھ')} (do-chashmi he) is a different letter from {ar('ہ')}. Keep the one the print shows.",
        "ھ (دو چشمی ہ) اور ہ الگ الگ حروف ہیں۔ جو چھپائی میں ہو، وہی رکھیں۔",
    ),
    (
        f"{ar('ک')} and {ar_naskh('ك')} (Arabic form) are the same letter. Either is fine. "
        f"Write {ar('ہ')} or {ar('ھ')} as the print shows. Do not use {ar_naskh('ه')} (Arabic form). "
        f"Inside a word it looks like {ar('ھ')}, so we cannot tell which one you mean.",
        'ک اور <span class="naskh" lang="ar" dir="rtl">ك</span> (عربی شکل) ایک ہی حرف ہیں۔ کوئی بھی لکھ سکتے ہیں۔ '
        'ہ یا ھ ویسے ہی لکھیں جیسے چھپائی میں ہے۔ عربی شکل والا <span class="naskh" lang="ar" dir="rtl">ه</span> استعمال نہ کریں۔ '
        'لفظ کے بیچ میں یہ ھ جیسا لگتا ہے، اس لیے پتہ نہیں چلتا کہ آپ کون سا حرف لکھنا چاہتے ہیں۔',
    ),
    ("Keep zer, zabar and pesh where the print shows them.", "زیر، زبر اور پیش وہیں رکھیں جہاں چھپائی میں ہوں۔"),
    (
        "If you cannot read a word, choose <b>Not sure</b>, or in task 5 write <code>[[...]]</code> around it.",
        'اگر کوئی لفظ نہ پڑھ سکیں تو <bdi dir="ltr">Not sure</bdi> چنیں، یا کام 5 میں اس لفظ کے گرد <bdi dir="ltr">[[...]]</bdi> لکھیں۔',
    ),
    (
        "Task 5 also: <code>[...]</code> for a picture or ornament. Page numbers and headers as printed.",
        'کام 5 میں یہ بھی: تصویر یا نقش و نگار کے لیے <bdi dir="ltr">[...]</bdi> لکھیں۔ صفحہ نمبر اور سرخیاں ویسے ہی لکھیں جیسے چھپی ہوں۔',
    ),
)


def rules_box() -> str:
    rows = "".join(
        f'<li class="rule-row"><span class="rule-num">{i}.</span>'
        f'<div class="rule-en">{en}</div>'
        f'<div class="rule-ur ur" lang="ur" dir="rtl">{ur}</div></li>'
        for i, (en, ur) in enumerate(RULES, 1)
    )
    return (
        '<details id="rules" class="box rules">'
        '<summary>Spelling rules <span class="ur" lang="ur" dir="rtl">ہجے کے قواعد</span></summary>'
        f'<ol class="rules-list">{rows}</ol>'
        f'<p class="note">To type {ar("ݩ")} or {ar("ڵ")}, use the letter buttons above each text box. A tap puts the letter at the cursor.</p>'
        "</details>"
    )


def howto_box(slug: str, inner: str) -> str:
    return (
        f'<details class="box howto" id="howto" data-seen-key="howto_seen:{esc(slug)}">'
        '<summary>How to do this task <span class="ur" lang="ur" dir="rtl">یہ کام کیسے کریں</span></summary>'
        f"{inner}</details>"
    )


KEY_CHARS = (
    ("ݩ", "Insert noon with small v"),
    ("ڵ", "Insert lam with small v"),
    ("ھ", "Insert do-chashmi he"),
    ("۔", "Insert full stop"),
    ("،", "Insert comma"),
)


def keys_row(show_gap: bool = False) -> str:
    glyphs = "".join(
        f'<button type="button" class="key" data-insert-code="{ord(ch)}" aria-label="{esc(label)}">'
        f'<bdi dir="rtl" lang="ur">{esc(ch)}</bdi></button>'
        for ch, label in KEY_CHARS
    )
    gap = '<button type="button" class="key key-gap" data-insert-tab="1" aria-label="Insert a gap">gap</button>' if show_gap else ""
    return f'<div class="keys"><span>Insert:</span>{glyphs}{gap}</div>'


def picture(src: str, width: int, height: int, alt: str, fit: bool = False, focus: float | None = None) -> str:
    cls = "pic-scroll pic-fit" if fit else "pic-scroll"
    data = f' data-focus="{focus:.6f}"' if focus is not None and not fit else ""
    return (
        f'<div class="{cls}"{data}>'
        f'<img class="zoomable" src="{esc(src)}" width="{width}" height="{height}" loading="lazy" decoding="async" alt="{esc(alt)}">'
        "</div>"
    )


def card_top(index: int, total: int, meta_html: str) -> str:
    return (
        '<div class="card-top">'
        '<div class="card-margin">'
        f'<span class="card-count">{index} / {total}</span>'
        '<span class="state" aria-live="polite"></span>'
        "</div>"
        f'<div class="meta">{meta_html}</div>'
        "</div>"
    )


def bottom_bar(progress_text: str = "0 of 0 done") -> str:
    return (
        '<div class="bottom-bar" role="region" aria-label="Save and send">'
        '<div class="wrap bottom-in">'
        f'<span id="progress" class="progress-text">{esc(progress_text)}</span>'
        '<span id="unsaved" class="save-state" hidden>Not saved to a file</span>'
        '<span class="spacer"></span>'
        '<button type="button" id="saveBtn" class="btn primary">Save my work</button>'
        '<button type="button" id="howBtn" class="btn" aria-expanded="false" aria-controls="howBox">How to send</button>'
        "</div></div>"
    )


def how_to_send(slug: str) -> str:
    form_url = f"{REPO_URL}/issues/new?template=review-submission.yml&task={slug}"
    return (
        '<section id="howBox" class="send-overlay" hidden role="dialog" aria-modal="true" aria-labelledby="howSendTitle">'
        '<div class="send-panel">'
        '<div class="close-row"><button type="button" id="closeHow" class="btn">Close</button></div>'
        '<h2 id="howSendTitle">How to send your work</h2>'
        "<ol>"
        "<li>Press <b>Save my work</b>. The file goes to your Downloads folder (on a phone: Files app, Downloads).</li>"
        "<li>Send it in one of two ways:<ul>"
        f'<li><a href="{esc(form_url)}" target="_blank" rel="noopener">Open the send form</a> and attach the file (needs a free GitHub account), or</li>'
        "<li>send the file to the person who gave you this link (WhatsApp or email).</li>"
        "</ul></li>"
        "<li>You can come back later and go on. Your work stays in this browser on this device. Do not clear the browser data before you send the file.</li>"
        "</ol>"
        "</div></section>"
    )


def zoom_box() -> str:
    return (
        '<section id="zoomBox" class="zoom-box" hidden role="dialog" aria-modal="true" aria-label="Picture, full screen">'
        '<div class="zoom-bar"><button type="button" id="zoomClose" class="zoom-close">Close</button></div>'
        '<div class="zoom-scroll"></div>'
        "</section>"
    )


def footer(credits_html: str = "") -> str:
    return (
        '<footer class="site-footer"><div class="wrap">'
        f"{credits_html}"
        '<p><a href="' + REPO_URL + '">Gojri AI project</a> &middot; '
        f'<a href="{esc(CREDITS_URL)}">All book credits</a></p>'
        '<p><b>About this project:</b> <a href="' + REPO_URL + '#about-this-project">read the project notes in the README</a>.</p>'
        "<p>Copyright of each book stays with its authors and publishers. These excerpts are shown only so that volunteers "
        "can check the text.</p>"
        '<p class="takedown">This page comes off the site when the review is done. To ask for removal, open an issue at '
        f'<a href="{esc(REPO_URL)}">github.com/jaslam94/gojri-ai</a>.</p>'
        "</div></footer>"
    )


OK_WRONG_JS = r"""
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
  function setDirty(v) { dirty = !!v; GR.setUnsaved(dirty); }
  function saveMarks() { GR.setJSON(STORE_KEY, marks); }
  function count() {
    GR.setProgress(cards.filter(function (c) { return !!marks[c.dataset.id]; }).length, cards.length);
  }
  function autoGrow(c) {
    var ta = c.querySelector("textarea");
    if (!ta) return;
    var h = Math.max(118, ta.scrollHeight + 2);
    ta.style.height = "auto";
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
    count();
  }
  function paint(c) {
    var m = marks[c.dataset.id];
    var ta = c.querySelector("textarea");
    ta.value = m ? m.text : ta.defaultValue;
    var types = m && Array.isArray(m.types) ? m.types : [];
    c.querySelectorAll("input[type=checkbox]").forEach(function (x) {
      x.checked = types.indexOf(x.value) >= 0;
    });
    paintStatus(c);
    autoGrow(c);
  }
  cards.forEach(function (c) {
    var id = c.dataset.id;
    var ta = c.querySelector("textarea");
    var original = ta.defaultValue;
    c.querySelectorAll("button[data-m]").forEach(function (b) {
      b.addEventListener("click", function () {
        marks[id] = { m: b.dataset.m, ocr: original, text: ta.value, types: typesOf(c) };
        saveMarks();
        setDirty(true);
        paint(c);
      });
    });
    var reset = c.querySelector("[data-reset]");
    if (reset) {
      reset.addEventListener("click", function () {
        ta.value = original;
        var cur = marks[id];
        if (cur && cur.m === "wrong") {
          delete marks[id];
          saveMarks();
          setDirty(true);
        }
        paint(c);
        ta.focus();
      });
    }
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
  count();
  GR.initLoad(function (obj) {
    var err = GR.validateLoad(obj, cards, function (v) {
      return !!v && typeof v === "object" && !Array.isArray(v) &&
        (v.m === "ok" || v.m === "wrong" || v.m === "unsure") &&
        typeof v.text === "string" && Array.isArray(v.types || []);
    });
    if (err) return err;
    marks = obj;
    saveMarks();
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


def ok_wrong_js(store_key: str, slug: str) -> str:
    return OK_WRONG_JS.replace("__STORE_KEY__", store_key).replace("__SLUG__", slug)


def task_page(
    title: str,
    slug: str,
    title_ur: str,
    source_html: str,
    lead_html: str,
    howto_html: str,
    total: int,
    cards_html: str,
    credits_html: str,
    task_js: str,
    extra_css: str = "",
    show_type_help: bool = True,
    title_html: str | None = None,
) -> str:
    type_help = (
        f'<p class="type-help">To type {ar("ݩ")} or {ar("ڵ")}, use the letter buttons above each text box. A tap puts the letter at the cursor.</p>'
        if show_type_help else ""
    )
    body = (
        site_header("../index.html", back=True)
        + '<main class="wrap site-main">'
        + '<div class="task-head">'
        + f"<h1>{title_html if title_html is not None else esc(title)}</h1>"
        + f'<p class="ur ur-title" lang="ur" dir="rtl">{esc(title_ur)}</p>'
        + f'<p class="source"><b>Source:</b> {source_html}</p>'
        + f'<p class="lead">{lead_html}</p>'
        + "</div>"
        + name_box()
        + howto_box(slug, howto_html)
        + f'<div class="toolbar">{toolbar(total)}</div>'
        + type_help
        + f'<div id="cards" class="cards">{cards_html}</div>'
        + "</main>"
        + footer(credits_html)
        + bottom_bar(f"0 of {total} done")
        + how_to_send(slug)
        + zoom_box()
    )
    return page(title, "../", "task-page", body, (COMMON_JS, task_js), extra_css=extra_css)
