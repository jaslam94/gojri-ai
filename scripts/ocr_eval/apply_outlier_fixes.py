"""Put the speaker's outlier fixes and the PDF's own English text into a Kahawat-Kosh run folder.

Three steps, in this order, on `<field>` of the run's page_NNN.json (the old text stays in `<field>_before_outlier_fix`):
  1. Speaker text for the fields of build_release_outliers.py (data/reviews/kahawat-outliers/). Key `page|entry|field`,
     entry counted from 0. The OCR text must still be the one the speaker saw, else the script stops. An OK field keeps
     its text. An Unsure field takes the speaker's edit (checked against the print by Claude).
  2. English glosses. The book sets them in Arial, so the PDF text layer holds them exactly; UTRNet reads them badly.
     In a field that the speaker did not see, the OCR's Latin run is replaced by the PDF text. No other letter changes.
     In a field that the speaker did see, ENGLISH below holds the full text: the speaker's Gojri and Urdu, the PDF's
     English, in reading order.
  3. CODES below: places where the digit one and the letter alef, which look the same on screen, were swapped.
ENGLISH and CODES are Claude's corrections, compared with the print on 2026-11-28, not speaker labels.
Fields that the speaker saw (here and in the allah review) get `<field>_checked: "speaker"`; the release does not change
their spaces.

Run: py -3 -X utf8 scripts/ocr_eval/apply_outlier_fixes.py [--run data/ocr/kahawat-final3]
"""
import argparse
import json
import re
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
MARKS = ROOT / "data/reviews/kahawat-outliers/review_marks_20261128.json"
PDF = ROOT / "pdfs/anjumshanasi/Kahawat-Kosh.pdf"
PX = 72 / 200  # the run's row coordinates are pixels at 200 DPI

ENGLISH = {
    "30|7|meaning": "To add fuel to the fire.: کسے چیز کو مچ زیادہ ہونو۔",
    "30|13|meaning": "مُشکل مانھ پھسیو وو: In a fix.",
    "63|16|meaning": "To come of age. بالغ ہونو،",
    "64|3|meaning": "To execute;dispose off. مُکانو، مکلانو",
    "110|6|meaning": "پکی دُشمنی Jealousy,rivalry.",
    "126|0|meaning": "تنگ کرنو، Annoy;trouble;irritate تاہنگ نہیں مُکتی۔",
    "137|3|meaning": "گوجراں کو بہترین کھائبو، مثال: تیرے مُنہ گھی شکر ۔ Feast.",
    "142|10|meaning": "بیگانہ آلو رشتو(سوتیلا سلوک) Bigotry",
}
CODES = {  # key: (wrong, right)
    "43|11|idiom": ("۱کھ", "اکھ"),
    "54|13|meaning": ("۱گلا", "اگلا"),
    "69|11|idiom": ("(۱جیہو)", "(اجیہو)"),
    "66|12|meaning": ("ا۔", "۱۔"),
}
LATIN_RUN = re.compile(r"\(?[A-Za-z](?:[A-Za-z ,;:/'.()\-]*[A-Za-z.)])?")


def pdf_english(page, entry):
    """{field: English text} for one entry, from the non-Nastaliq spans inside its row boxes."""
    spans = [s for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"]
             if not s["font"].upper().startswith("NOOR") and s["text"].strip()]
    out = {}
    for field, rows, right in (("idiom", entry.get("yr") or [], True), ("meaning", entry.get("yl") or [], False)):
        inside = [s for s in spans if ((s["bbox"][0] + s["bbox"][2]) / 2 > 215) == right
                  and any(a * PX - 1 <= (s["bbox"][1] + s["bbox"][3]) / 2 <= b * PX + 1 for a, b in rows)]
        words = sorted((s for s in inside if re.search("[A-Za-z]", s["text"])), key=lambda s: (round(s["bbox"][1] / 4), s["bbox"][0]))
        if not words:
            continue
        text, last = "", None
        for s in words:
            if last is not None and not (abs(s["bbox"][1] - last["bbox"][1]) < 4 and s["bbox"][0] - last["bbox"][2] < 1.5):
                text += " "
            text += s["text"]
            last = s
        stop = any(s["text"].strip() == "." and abs(s["bbox"][1] - last["bbox"][1]) < 4 and s["bbox"][0] >= last["bbox"][2] - 1.5 for s in inside)
        text = " ".join(text.split())
        out[field] = text + "." if stop and not text.endswith(".") else text
    return out


def swap_latin(text, english):
    m = LATIN_RUN.search(text)
    assert m, (text, english)
    before, after = text[:m.start()].rstrip(), text[m.end():].strip()
    if before.endswith("."):  # the English full stop, read a second time before the run
        before = before[:-1].rstrip()
    return " ".join(x for x in (before, english, after) if x)


def non_latin(s):
    return "".join(c for c in s if ord(c) > 127)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "data/ocr/kahawat-final3"))
    a = ap.parse_args()
    marks = json.loads(MARKS.read_text(encoding="utf-8"))
    doc = fitz.open(PDF)
    n = {"speaker": 0, "english": 0, "codes": 0, "changed": 0}
    seen = set()
    for fn in sorted(Path(a.run).glob("page_*.json")):
        j = json.loads(fn.read_text(encoding="utf-8"))
        dirty = False
        for i, e in enumerate(j.get("entries", [])):
            english = pdf_english(doc[j["page"] - 1], e)
            for field in ("idiom", "meaning"):
                key = f"{j['page']}|{i}|{field}"
                old = e.get(field + "_before_outlier_fix", e.get(field, ""))
                new, mark = old, marks.get(key)
                if mark:
                    seen.add(key)
                    assert old == mark["ocr"], (key, old)
                    if mark["m"] != "ok":
                        new = " ".join(mark["text"].split())
                    n["speaker"] += 1
                if key in ENGLISH:
                    new = ENGLISH[key]
                    assert not english.get(field) or english[field] in new, (key, english[field])
                    n["english"] += 1
                elif field in english:
                    assert not mark, ("add this key to ENGLISH", key)
                    new = swap_latin(new, english[field])
                    assert non_latin(new) == non_latin(old), (key, old, new)
                    n["english"] += 1
                if key in CODES:
                    wrong, right = CODES[key]
                    assert new.count(wrong) >= 1, (key, new)
                    new = new.replace(wrong, right, 1)
                    n["codes"] += 1
                if mark or e.get(field + "_before_allah_fix") is not None:
                    dirty |= e.get(field + "_checked") != "speaker"
                    e[field + "_checked"] = "speaker"
                if new != e.get(field, ""):
                    e[field + "_before_outlier_fix"] = old
                    e[field] = new
                    n["changed"] += 1
                    dirty = True
                    print(f"{key}{' (speaker)' if mark else ''}\n   {old}\n   {new}")
        if dirty:
            fn.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
    assert seen == set(marks), set(marks) - seen
    print(n, "in", a.run)


if __name__ == "__main__":
    main()
