"""Compare two helper review files of one task for the speaker.

Run: py -3 -X utf8 scripts/review_site/agree.py <file A> <file B> --task <slug>
The text comparison uses the fold of scripts/ocr_eval/ocrlib.py (ک/ك, ہ/ه and legacy ݨ to ݩ)
and the scorer split: letters, marks and spaces are compared apart.
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "scripts", ROOT / "scripts/ocr_eval"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import ocrlib as O  # noqa: E402
from score_prose_review import split as scorer_split  # noqa: E402
from review_site.task_specs import get_spec, mark_label, validate_marks  # noqa: E402

SLUGS = ("small-v", "ocr-rows", "kahawat-errors", "dictionary-spaces", "test-pages", "blog-language")


def space_positions(folded: str) -> set[int]:
    out: set[int] = set()
    n = 0
    gap = False
    for c in folded:
        cat = unicodedata.category(c)
        if cat.startswith("M") or cat[0] in "PC":
            continue
        if c.isspace():
            gap = True
        else:
            if gap and n:
                out.add(n)
            gap = False
            n += 1
    return out


def compare_text(a: str, b: str) -> dict:
    fa = unicodedata.normalize("NFC", a).translate(O.FOLD)
    fb = unicodedata.normalize("NFC", b).translate(O.FOLD)
    la, ma, _na = scorer_split(fa)
    lb, mb, _nb = scorer_split(fb)
    letters = O.ed(la, lb)
    marks = O.ed(ma, mb)
    spaces = len(space_positions(fa) ^ space_positions(fb))
    return {
        "letters": letters,
        "marks": marks,
        "spaces": spaces,
        "same": letters == 0 and marks == 0 and spaces == 0,
        "raw_same": a == b,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file_a")
    ap.add_argument("file_b")
    ap.add_argument("--task", required=True, choices=SLUGS)
    a = ap.parse_args()
    try:
        obj_a = json.loads(Path(a.file_a).read_text(encoding="utf-8"))
        obj_b = json.loads(Path(a.file_b).read_text(encoding="utf-8"))
        spec = validate_marks(a.task, obj_a)
        validate_marks(a.task, obj_b)
    except Exception as e:  # noqa: BLE001
        print("Refused: " + str(e), file=sys.stderr)
        return 1

    ids_a, ids_b = set(obj_a), set(obj_b)
    only_a = ids_a - ids_b
    only_b = ids_b - ids_a
    order = {cid: i for i, cid in enumerate(spec["ids"])}
    common = sorted(ids_a & ids_b, key=lambda x: (order.get(x, 10**9), x))
    differences = []
    marks_same = marks_diff = texts_same = texts_diff = 0
    for cid in common:
        va, vb = obj_a[cid], obj_b[cid]
        ma, mb = spec["mark"](va), spec["mark"](vb)
        marks_ok = ma == mb
        if marks_ok:
            marks_same += 1
        else:
            marks_diff += 1
        ta, tb = spec["text"](va), spec["text"](vb)
        if ta is None:
            text_info = None
            text_ok = True
        else:
            text_info = compare_text(ta, tb)
            text_ok = text_info["same"]
            if text_ok:
                texts_same += 1
            else:
                texts_diff += 1
        if marks_ok and text_ok:
            continue
        differences.append((cid, ma, mb, marks_ok, ta, tb, text_info))

    print(f"task: {a.task}")
    print(f"A: {a.file_a} ({len(obj_a)} cards)")
    print(f"B: {a.file_b} ({len(obj_b)} cards)")
    print(f"common cards: {len(common)}; marks agree: {marks_same}, differ: {marks_diff}; "
          f"texts agree: {texts_same}, differ: {texts_diff}; only A: {len(only_a)}, only B: {len(only_b)}")
    print("fold: ocrlib.FOLD (ک/ك, ہ/ه, legacy ݨ to ݩ)")
    print("Differences:")
    for cid in sorted(only_a, key=lambda x: (order.get(x, 10**9), x)):
        print(f"  {cid}: only in A (mark {mark_label(spec['mark'](obj_a[cid]))})")
    for cid in sorted(only_b, key=lambda x: (order.get(x, 10**9), x)):
        print(f"  {cid}: only in B (mark {mark_label(spec['mark'](obj_b[cid]))})")
    for cid, ma, mb, marks_ok, ta, tb, info in differences:
        mark_txt = "same" if marks_ok else "different"
        print(f"  {cid}: marks A={mark_label(ma)} B={mark_label(mb)} ({mark_txt})")
        if info is None:
            print("    text: not in this task's export")
        elif info["same"]:
            extra = " after fold" if not info["raw_same"] else ""
            print(f"    text: same{extra} (letters 0, marks 0, spaces 0)")
        else:
            print(f"    text: differs (letters {info['letters']}, marks {info['marks']}, spaces {info['spaces']})")
            print(f"    A text: {ta}")
            print(f"    B text: {tb}")
    if not differences and not only_a and not only_b:
        print("  none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
