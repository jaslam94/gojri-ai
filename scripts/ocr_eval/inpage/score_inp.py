"""Align UTRNet rows of Para3.pdf to the InPage text (para3_inp.txt) and score letters.
Truth fixes (InPage export, see the test notes): ػ after ن is ݩ (U+0769), after ل is ڵ, other ػ dropped; digit runs reversed;
ے before a letter in the same word is ی (InPage keeps medial yeh as ے); word-final ئ after ا is ء. Legacy U+0768 is folded to U+0769.
Letters: same rule as score_prose_review.split (marks, spaces, punctuation and controls removed), same-letter map SAME.
Alignment: 5-gram votes find the place, then a semi-global edit distance (free ends in the truth) gives the edits.
A row counts as matched when edits / OCR letters <= --max-rate (default 0.35); unmatched rows are verse pictures,
headers or text that is not in the InPage file. The result is also given for other thresholds.
Usage: py -3 -X utf8 scripts/ocr_eval/inpage/score_inp.py <para3_inp.txt> <ocr dpi dir> [--max-rate 0.35] [--out rows.jsonl]"""
import argparse, collections, json, re, sys, unicodedata
from pathlib import Path

SAME = str.maketrans({"ك": "ک", "ه": "ہ", "ݨ": "ݩ", "٠": "۰", "١": "۱", "٢": "۲", "٣": "۳", "٤": "۴", "٥": "۵",
                      "٦": "۶", "٧": "۷", "٨": "۸", "٩": "۹"})
LETTER = re.compile(r"[\u0621-\u063A\u0641-\u064A\u0671-\u06D3\u0750-\u077F]")


def fix_truth(t, same=True):
    """InPage export fixes. same=False keeps the letter forms (ݩ, Arabic-Indic digits) for training labels."""
    t = t.replace("\u0768", "\u0769")
    t = t.replace("\x00", " ")
    t = t.replace("\uFDF2", "للہ")              # InPage Allah ligature; the print and the reader give ا ل ل ہ
    t = t.replace("ا\u0653", "آ")                # InPage alef + madda mark = آ
    t = re.sub(r"نػ", "\u0769", t)
    t = re.sub(r"لػ", "ڵ", t)
    t = t.replace("ػ", "")
    t = re.sub(r"[٠-٩۰-۹]+", lambda m: m.group(0)[::-1], t)
    t = re.sub(r"ے(?=[\u064B-\u065F\u0670]*" + LETTER.pattern + ")", "ی", t)
    t = re.sub(r"(?<=ا)ئ(?![\u0600-\u06FF])", "ء", t)
    return t.translate(SAME) if same else t


def is_letter(c):
    return unicodedata.category(c)[0] not in "MZPC" and not c.isspace()


FOLD_V = str.maketrans({"ݨ": "ن", "ݩ": "ن", "ڵ": "ل"})
FOLD = False


def letters(s):
    s = s.translate(SAME)
    if FOLD:
        s = s.translate(FOLD_V)
    return "".join(c for c in s if is_letter(c))


def semiglobal(o, t):
    """Edit distance of o against the best substring of t; returns (dist, start, end, ops)."""
    n, m = len(o), len(t)
    prev = [0] * (m + 1)
    back = []
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        bk = [2] + [0] * m
        oi = o[i - 1]
        for j in range(1, m + 1):
            a = prev[j - 1] + (oi != t[j - 1])
            b = prev[j] + 1      # o letter extra (insertion by OCR)
            c = cur[j - 1] + 1   # truth letter missing (deletion by OCR)
            if a <= b and a <= c:
                cur[j], bk[j] = a, 0
            elif b <= c:
                cur[j], bk[j] = b, 2
            else:
                cur[j], bk[j] = c, 1
        back.append(bk)
        prev = cur
    end = min(range(m + 1), key=lambda j: prev[j])
    d = prev[end]
    i, j, ops = n, end, []
    while i > 0:
        k = back[i - 1][j] if j > 0 else 2
        if k == 0:
            if o[i - 1] != t[j - 1]:
                ops.append(("sub", t[j - 1], o[i - 1]))
            i -= 1; j -= 1
        elif k == 2:
            ops.append(("ins", "", o[i - 1])); i -= 1
        else:
            ops.append(("del", t[j - 1], "")); j -= 1
    return d, j, end, ops


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("truth"); ap.add_argument("ocr")
    ap.add_argument("--max-rate", type=float, default=0.35)
    ap.add_argument("--out")
    ap.add_argument("--fold-v", action="store_true", help="score without the small v mark: ݩ=ن, ڵ=ل (and legacy ݨ)")
    a = ap.parse_args()
    global FOLD
    FOLD = a.fold_v
    T = letters(fix_truth(Path(a.truth).read_text(encoding="utf-8")))
    K = 5
    grams = collections.defaultdict(list)
    for i in range(len(T) - K + 1):
        grams[T[i:i + K]].append(i)
    rows = []
    for f in sorted(Path(a.ocr).glob("page_*.json")):
        pg = json.loads(f.read_text(encoding="utf-8"))
        for r in pg["rows"]:
            O = letters(r["text"])
            rows.append({"block": pg["page"], "row": r["row"], "flags": r["flags"], "ocr": r["text"], "o": O})
    used = collections.Counter()
    for r in rows:
        O = r["o"]
        r["n"] = len(O)
        if len(O) < 8:
            r["status"] = "short"; continue
        votes = collections.Counter()
        for i in range(len(O) - K + 1):
            ps = grams.get(O[i:i + K], [])
            if len(ps) <= 20:
                for p in ps:
                    votes[(p - i) // 10] += 1
        if not votes or votes.most_common(1)[0][1] < 2:
            r["status"] = "no_anchor"; continue
        off = votes.most_common(1)[0][0] * 10
        lo, hi = max(0, off - 30), min(len(T), off + len(O) + 40)
        d, s, e, ops = semiglobal(O, T[lo:hi])
        r.update(dist=d, t=T[lo + s:lo + e], tstart=lo + s, ops=ops, rate=d / max(1, len(O)))
        r["status"] = "matched" if r["rate"] <= a.max_rate else "poor"
    m = [r for r in rows if r["status"] == "matched"]
    st = collections.Counter(r["status"] for r in rows)
    print("rows", len(rows), dict(st))
    print("letters in rows: matched", sum(r["n"] for r in m), "all", sum(r["n"] for r in rows))
    for thr in (0.1, 0.2, 0.35, 0.5):
        mm = [r for r in rows if "rate" in r and r["rate"] <= thr]
        E = sum(r["dist"] for r in mm); N = sum(len(r["t"]) for r in mm)
        print(f"  max rate {thr}: rows {len(mm)}, truth letters {N}, edits {E}, letter error {100 * E / max(1, N):.2f}%,"
              f" rows exact {sum(r['dist'] == 0 for r in mm)}")
    cov = set()
    for r in m:
        cov.update(range(r["tstart"], r["tstart"] + len(r["t"])))
    print(f"truth letters covered by matched rows: {len(cov)} of {len(T)} ({100 * len(cov) / len(T):.1f}%)")
    dup = sum(len(r["t"]) for r in m) - len(cov)
    print("letters matched twice (overlap):", dup)
    ops = collections.Counter()
    for r in m:
        for op in r["ops"]:
            ops[op] += 1
    print("most common edits (kind, truth, ocr):")
    for (k, t, o), c in ops.most_common(25):
        print(f"  {c:4d} {k} {t!r} -> {o!r}")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            for r in rows:
                r = dict(r)
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
