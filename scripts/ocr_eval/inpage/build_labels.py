"""Training labels for the UTRNet output-layer fine-tune from the Para 3 InPage pairs.

Input: the rows of score_inp.py --out (matched rows: block, row, tstart and the truth letters t) and the InPage text.
For each matched row the label is the stretch of the fixed InPage text (fix_truth with same=False: ݨ and ڵ kept) from the
first to the last aligned letter, widened to whole words (at most 3 letters), with the marks after the last letter and the punctuation at an end where the OCR
row also has punctuation, whitespace made one space. Digits become the
Persian forms that UTRNet has (۰ to ۹). A row is left out when its label holds a character that UTRNet does not have
(with ڵ and ݨ added), for example the ﷺ sign, or when the OCR row has 4 or more letters beyond the label at one end. Small signs are mapped or removed first (MAP, DROP).

Page split, fixed before any training (plans/PLAN-utrnet-gojri-letters-finetune-20261226.md):
test pages 3 6 11 14 19 22 27 30, validation pages 1 8 17 24, training the other 20 pages.
Run: py -3 -X utf8 scripts/ocr_eval/inpage/build_labels.py --truth local/inpage-test/para3_inp.txt
     --rows local/inpage-test/rows_scored.jsonl --blocks local/inpage-test/blocks/blocks.json
     --crops local/inpage-test/ocr/para3/crops --glyphs local/ocr-tools/utrnet/UrduGlyphs.txt --out local/inpage-test/ft
"""
import argparse
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_inp as S  # noqa: E402

TEST = {3, 6, 11, 14, 19, 22, 27, 30}
VAL = {1, 8, 17, 24}
NEW = "ڵݨ"
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹")
# Signs UTRNet does not have. Mapped to its own form, or removed from the label (the model then writes a blank there).
MAP = {"\u06E1": "\u0652", "\u2212": "-", "\u2026": "..."}  # small high dotless head of khah = sukun; minus; ellipsis
DROP = "\u0610\u0611\u0612\u0613\u064C\u0640\u0601\u060E"  # honorific signs ؐ ؑ ؒ ؓ, dammatan, tatweel, sanah sign, verse sign


def is_punct(c):
    return unicodedata.category(c)[0] in "PS" and c not in "\n"


def split_of(page):
    return "test" if page in TEST else "val" if page in VAL else "train"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--truth", required=True)
    ap.add_argument("--rows", required=True)
    ap.add_argument("--blocks", required=True)
    ap.add_argument("--crops", required=True)
    ap.add_argument("--glyphs", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    F = S.fix_truth(Path(a.truth).read_text(encoding="utf-8"), same=False)
    pos = [i for i, c in enumerate(F) if S.is_letter(c)]
    allowed = set("".join(s.strip("\n") for s in open(a.glyphs, encoding="utf-8"))) | set(NEW) | {" "}
    page_of = {b["block"]: b["page"] for b in json.loads(Path(a.blocks).read_text())}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    kept, dropped, bad = [], collections.Counter(), collections.Counter()
    for line in open(a.rows, encoding="utf-8"):
        r = json.loads(line)
        if r["status"] != "matched":
            continue
        s, e = r["tstart"], r["tstart"] + len(r["t"])
        if s >= len(pos) or e - 1 >= len(pos) or e <= s:
            dropped["no span"] += 1
            continue
        i, j = pos[s], pos[e - 1] + 1
        while j < len(F) and unicodedata.category(F[j]).startswith("M"):
            j += 1
        # a printed row starts and ends at a whole word: widen a label that starts or ends inside a word (at most
        # 3 letters; the alignment drops a first or last letter that the OCR misread)
        for _ in range(3):
            if i > 0 and (S.is_letter(F[i - 1]) or unicodedata.category(F[i - 1]).startswith("M")) and not is_punct(F[i - 1]):
                i -= 1
        for _ in range(3):
            if j < len(F) and (S.is_letter(F[j]) or unicodedata.category(F[j]).startswith("M")) and not is_punct(F[j]):
                j += 1
        # punctuation at a row end: taken from the truth only when the OCR row also starts (ends) with punctuation;
        # punctuation right next to the letter is taken, then after one space more if the OCR end shows it.
        o = r["ocr"].replace("\t", " ").strip()
        if o and is_punct(o[0]):
            while i > 0 and is_punct(F[i - 1]):
                i -= 1
            if i > 1 and F[i - 1] == " " and is_punct(F[i - 2]):
                i -= 2
                while i > 0 and is_punct(F[i - 1]):
                    i -= 1
        if o and is_punct(o[-1]):
            while j < len(F) and is_punct(F[j]):
                j += 1
            if j + 1 < len(F) and F[j] == " " and is_punct(F[j + 1]):
                j += 1
                while j < len(F) and is_punct(F[j]):
                    j += 1
        label = re.sub(r"\s+", " ", F[i:j]).strip().translate(DIGITS)
        for k, v in MAP.items():
            label = label.replace(k, v)
        label = re.sub(" +", " ", "".join(c for c in label if c not in DROP)).strip()
        lab_l = S.letters(label).translate(S.FOLD_V)
        if len(lab_l) < len(r["t"]) or len(lab_l) > len(r["t"]) + 6:
            dropped["letters differ"] += 1
            continue
        # OCR letters outside the label (a heading or a word of the next column inside the crop): leave the row out
        _d, s0, e0, _ops = S.semiglobal(lab_l, r["o"].translate(S.FOLD_V))
        if s0 >= 4 or len(r["o"]) - e0 >= 4:
            dropped["extra OCR letters at an end"] += 1
            continue
        unk = sorted(set(label) - allowed)
        if unk:
            dropped["unknown character"] += 1
            bad.update(unk)
            continue
        crop = Path(a.crops) / f"p{r['block']:03d}" / f"L{r['row']:02d}.png"
        if not crop.exists():
            dropped["no crop"] += 1
            continue
        page = page_of[r["block"]]
        kept.append({"id": f"b{r['block']:03d}r{r['row']:02d}", "block": r["block"], "row": r["row"], "page": page,
                     "split": split_of(page), "crop": crop.as_posix(), "label": label, "ocr": r["ocr"],
                     "rate": round(r["rate"], 4)})
    with open(out / "labels.jsonl", "w", encoding="utf-8") as fh:
        for k in kept:
            fh.write(json.dumps(k, ensure_ascii=False) + "\n")
    cnt = collections.Counter(k["split"] for k in kept)
    lt = collections.Counter()
    for k in kept:
        lt[k["split"]] += len(S.letters(k["label"]))
    print("rows kept", len(kept), dict(cnt), "letters", dict(lt))
    print("dropped", dict(dropped), "unknown characters", dict(bad))
    v = collections.Counter(c for k in kept for c in k["label"] if c in NEW)
    print("ڵ and ݨ in labels:", dict(v))


if __name__ == "__main__":
    main()
