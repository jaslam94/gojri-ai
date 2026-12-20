"""Put the speaker's typed text of the 200-card spacing review into a Kahawat-Kosh run folder.

Source: data/reviews/kahawat-spacing/ (sample.json holds page and entry of each card; spacing_marks_20261121.json holds
the speaker's text, written as words with letters corrected). Card `k` counts entries from 1 on the page.
For each card the idiom of page_NNN.json takes the speaker's text (white space made single). The old text stays in
`idiom_before_spacing_review`, and the field gets `idiom_checked: "speaker"`, so kahawat_release.py adds no spaces.

The run must still hold the text that the card showed, except for the later automatic fixes (the گ rule, the shadda and
the اللہ fix, the spaces after a punctuation mark). The script lists every card where the run differs from the card, and
stops if the row boxes of the card and of the entry differ.
An OK card keeps its text. All OK cards equal the run text on 2026-11-28 (checked), so the speaker's text is the truth.

Run: py -3 -X utf8 scripts/ocr_eval/apply_spacing_review.py [--run data/ocr/kahawat-final3]
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REV = ROOT / "data/reviews/kahawat-spacing"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "data/ocr/kahawat-final3"))
    a = ap.parse_args()
    cards = json.loads((REV / "sample.json").read_text(encoding="utf-8"))
    marks = json.loads((REV / "spacing_marks_20261121.json").read_text(encoding="utf-8"))
    by_page = {}
    for c in cards:
        by_page.setdefault(c["page"], []).append(c)
    n = {"cards": 0, "changed": 0, "same": 0, "already_checked": 0}
    for page, cs in sorted(by_page.items()):
        fn = Path(a.run) / f"page_{page:03d}.json"
        j = json.loads(fn.read_text(encoding="utf-8"))
        dirty = False
        for c in cs:
            e = j["entries"][c["k"] - 1]
            assert e["yr"] == c["yr"], ("row boxes differ", page, c["k"])
            mk = marks[str(c["id"])]
            new = " ".join(mk["text"].split())
            old = e.get("idiom_before_spacing_review", e["idiom"])
            n["cards"] += 1
            if e.get("idiom_checked") == "speaker" and "idiom_before_spacing_review" not in e:
                n["already_checked"] += 1  # a card that the allah or outlier review had already fixed
                assert " ".join(e["idiom"].split()) == new, ("conflict with an earlier speaker fix", page, c["k"], e["idiom"], new)
            if old != c["text"]:
                print(f"card {c['id']} (page {page}, entry {c['k']}): run differs from the card (later automatic fix)\n   card  {c['text']}\n   run   {old}\n   speaker {new}")
            if new != e["idiom"]:
                e["idiom_before_spacing_review"] = old
                e["idiom"] = new
                n["changed"] += 1
                dirty = True
            else:
                n["same"] += 1
            if e.get("idiom_checked") != "speaker":
                e["idiom_checked"] = "speaker"
                dirty = True
        if dirty:
            fn.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
    print(n, "in", a.run)


if __name__ == "__main__":
    main()
