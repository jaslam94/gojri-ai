"""Test CTC beam search with a character language model against greedy UTRNet reading, on rows that the speaker checked.

Sets (disjoint; tune on dev, score the locked test set once per frozen setting):
  dev   data/reviews/prose-banjara-dildarya/review_marks.json   (178 rows on 10 pages)
  test  data/reviews/random-ocr-rows/review_marks_20261126.json (120 random rows on 108 pages; locked, see below)
Truth of a row is the speaker's `text` field (the OCR text on an OK row). Rows marked unsure are skipped.
The run reads the pages again with ocr_prose_pages.ocr_page (same layout, word mode "auto", 300 DPI), without PDF marks:
the score counts letters and spaces only, as score_prose_review.py does, so marks do not matter.

Metrics (same as score_prose_review.py): letter edits (marks, spaces, punctuation removed; ك=ک ه=ہ ݨ=ݩ), space edits
(edits beyond the letter edits), and, on rows whose letters equal the truth, the missing and extra spaces.
The network output of every chunk is cached (local/beam/cache_<set>.pkl), so a decoder setting costs no CNN time.

Run: py -3 -X utf8 scripts/ocr_eval/beam_experiment.py --set dev --grid small
     py -3 -X utf8 scripts/ocr_eval/beam_experiment.py --set test --config 0.5,0.5,0,16      (alpha, beta, space_bonus, beam)
UTRNet code and weights are third party (non-commercial; see ocr_prose_pages.py).
"""
import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import beam_ctc as B  # noqa: E402
import ocr_prose_pages as P  # noqa: E402
import score_prose_review as SR  # noqa: E402
import score_prose_spacing as PS  # noqa: E402
import score_spacing as SS  # noqa: E402
import ocrlib as O  # noqa: E402

SETS = {"dev": ROOT / "data/reviews/prose-banjara-dildarya/review_marks.json",
        "test": ROOT / "data/reviews/random-ocr-rows/review_marks_20261126.json"}
PDFS = {"Banjara": ROOT / "pdfs/anjumshanasi/Banjara.pdf", "Dil-Darya": ROOT / "pdfs/anjumshanasi/Dil-Darya.pdf"}
WORK = ROOT / "local/beam"


def load_truth(name):
    m = json.loads(SETS[name].read_text(encoding="utf-8"))
    return {k: (v["text"] if v["text"].strip() else v["ocr"]) for k, v in m.items() if v["m"] != "unsure"}


def read_pages(utr, docs, pages, truth):
    """{key: row text} for the rows of the pages that have a truth (the other rows are not read)."""
    out = {}
    for book, n in pages:
        only = {int(k.split("|")[2]) for k in truth if k.startswith(f"{book}|{n}|")}
        res = P.ocr_page(utr, docs[book], n, 300, None, "auto", False, only=only)
        for r in res["rows"]:
            if r["row"] in only:
                out[f"{book}|{n}|{r['row']}"] = r["text"]
    return out


def score(rows, truth):
    c = {"rows": 0, "let_err": 0, "let_n": 0, "sp_err": 0, "sp_n": 0, "eq_rows": 0, "sp_truth": 0, "sp_missing": 0, "sp_extra": 0, "exact_rows": 0}
    for k, t in truth.items():
        if k not in rows:
            continue
        tn, on = SR.norm(SR.punct_rule(t)), SR.norm(SR.punct_rule(rows[k]))
        lt, _, nt = SR.split(tn)
        lo, _, no = SR.split(on)
        el = O.ed(lo, lt)
        es = max(0, O.ed(no, nt) - el)
        c["rows"] += 1
        c["let_err"] += el
        c["let_n"] += len(lt)
        c["sp_err"] += es
        c["sp_n"] += nt.count(" ")
        c["exact_rows"] += (el == 0 and es == 0)
        tl, _, ts = SS.parse(PS.punct(t))
        ol, _, os_ = SS.parse(PS.punct(rows[k]))
        if tl == ol:
            c["eq_rows"] += 1
            c["sp_truth"] += len(ts)
            c["sp_missing"] += len(ts - os_)
            c["sp_extra"] += len(os_ - ts)
    return c


def line(name, c):
    return (f"{name:34s} rows {c['rows']:3d} | letters {c['let_err']:4d} edits {100 * c['let_err'] / max(c['let_n'], 1):5.2f}% | "
            f"space edits {c['sp_err']:4d} of {c['sp_n']} | equal-letter rows {c['eq_rows']}: missing {c['sp_missing']}, extra {c['sp_extra']} "
            f"of {c['sp_truth']} | exact rows {c['exact_rows']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=["dev", "test"], required=True)
    ap.add_argument("--repo", default=str(ROOT / "local/ocr-tools/utrnet"))
    ap.add_argument("--weights", default=str(ROOT / "local/ocr-tools/weights/large.pth"))
    ap.add_argument("--grid", choices=["none", "small", "wide"], default="none")
    ap.add_argument("--config", action="append", default=[], help="alpha,beta,space_bonus,beam (repeatable)")
    ap.add_argument("--order", type=int, default=0, help="LM order (0: the order of spacing_lm's chosen config)")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    truth = load_truth(a.set)
    pages = sorted({(k.split("|")[0], int(k.split("|")[1])) for k in truth})
    docs = {b: fitz.open(PDFS[b]) for b in {p[0] for p in pages}}
    utr = B.ModeUTRNet(a.repo, a.weights, cache=WORK / f"cache_{a.set}.pkl")
    t0 = time.time()
    results = []
    utr.mode = "greedy"
    base = read_pages(utr, docs, pages, truth)
    utr.save_cache()
    print(f"greedy pass over {len(pages)} pages: {time.time() - t0:.0f}s, network runs {utr.misses}, cache hits {utr.hits}", flush=True)
    print(line("greedy (this run)", score(base, truth)), flush=True)
    results.append({"name": "greedy", **score(base, truth)})
    lms, ws = PS.build_model()
    if a.order:
        import spacing_experiment as E
        import spacing_lm as L
        lm_f, lm_c = L.CharLM(a.order), L.CharLM(a.order)
        lm_f.add(E.fli_lines())
        lm_c.add([L.words_line(c["truth"]) for c in SS.load()], weight=PS.CFG["wcards"])
        lms = [lm_f, lm_c]
    print("LM orders", [lm.order for lm in lms], "weights", ws, flush=True)
    cfgs = [tuple(float(x) for x in s.split(",")) for s in a.config]
    if a.grid == "small":
        cfgs += list(itertools.product([0.3, 0.6, 1.0], [0.0, 0.5, 1.0], [0.0, 1.0], [16]))
    elif a.grid == "wide":
        cfgs += list(itertools.product([0.2, 0.4, 0.6, 0.8, 1.0, 1.5], [0.0, 0.3, 0.6, 1.0, 1.5], [-1.0, 0.0, 1.0, 2.0], [16]))
    for al, be, sb, bw in cfgs:
        t1 = time.time()
        utr.mode = "beam"
        utr.decoder = B.BeamDecoder(lms, ws, alpha=al, beta=be, space_bonus=sb, beam=int(bw))
        rows = read_pages(utr, docs, pages, truth)
        c = score(rows, truth)
        name = f"beam a={al} b={be} sp={sb} w={int(bw)}"
        print(line(name, c) + f" | {time.time() - t1:.0f}s", flush=True)
        results.append({"name": name, "alpha": al, "beta": be, "space_bonus": sb, "beam": bw, **c})
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
