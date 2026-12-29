"""Check and copy one helper review file.

Run: py -3 -X utf8 scripts/review_site/intake.py <file> --task <slug> --name <name>
The file must be valid JSON with known card ids and mark values of the task. Task cards
go to data/reviews/contrib/<slug>/<name>_<YYYYMMDD>.json with the old structure. Check
cards are scored and go to data/reviews/contrib/<slug>/<name>_<YYYYMMDD>.check.json.
Cards whose text holds Arabic ه (U+0647) are listed with their words, so that the speaker
decides ہ or ھ (rule 7); the text is not changed.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "scripts", ROOT / "scripts/ocr_eval"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from review_site import check_cards  # noqa: E402
from review_site.task_specs import get_spec, mark_label  # noqa: E402

DEFAULT_CONTRIB = ROOT / "data/reviews/contrib"
SLUGS = ("small-v", "ocr-rows", "kahawat-errors", "dictionary-spaces", "test-pages", "blog-language")
MAX_BYTES = 2 * 1024 * 1024
TEXT_LIMIT = 5000
TEXT_LIMIT_TEST_PAGES = 20000


def safe_name(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9-]", "-", name.strip())[:30]
    return s or "helper"


def _text_fields(value):
    if isinstance(value, dict):
        for key in ("text", "ocr", "proposed"):
            if isinstance(value.get(key), str):
                yield key, value[key]


def _check_text_limits(slug: str, obj: dict) -> None:
    limit = TEXT_LIMIT_TEST_PAGES if slug == "test-pages" else TEXT_LIMIT
    for cid, value in obj.items():
        for field, text in _text_fields(value):
            if len(text) > limit:
                raise ValueError(f"card {cid}: {field} value is longer than {limit} characters")
            for ch in text:
                if unicodedata.category(ch) == "Cc" and ch not in "\t\n":
                    raise ValueError(f"card {cid}: control character in {field} value: U+{ord(ch):04X}")


ARABIC_HEH = "\u0647"


def heh_cards(obj: dict) -> list:
    """Cards whose helper text ("text") holds Arabic ه (U+0647), with the words that hold it.

    The shown text ("ocr", "proposed") is not read: only what the helper sends back counts.

    Rule 7 asks helpers for ہ or ھ. Inside a word ه looks like ھ, so the speaker decides
    each case. The text is not changed here.
    """
    found = []
    for cid, value in obj.items():
        text = value.get("text") if isinstance(value, dict) else None
        if isinstance(text, str) and ARABIC_HEH in text:
            words = [w for w in re.split(r"\s+", text) if ARABIC_HEH in w]
            found.append((cid, "text", list(dict.fromkeys(words))))
    return found


def _fold_noon(value):
    if isinstance(value, str):
        return value.replace("\u0768", "\u0769")
    if isinstance(value, list):
        return [_fold_noon(v) for v in value]
    if isinstance(value, dict):
        return {k: _fold_noon(v) for k, v in value.items()}
    return value


def _fold(text: str) -> str:
    import ocrlib as O

    text = text.replace("\u0768", "\u0769")
    return unicodedata.normalize("NFC", text).translate(O.FOLD)


def _edits(user_text: str, answer_text: str) -> dict:
    from review_site.agree import compare_text, space_positions

    info = compare_text(user_text, answer_text)
    su = space_positions(_fold(user_text))
    sa = space_positions(_fold(answer_text))
    info["spaces_missing"] = len(sa - su)
    info["spaces_extra"] = len(su - sa)
    return info


def _mark_value(slug: str, value):
    return value if slug == "blog-language" else value.get("m")


def _not_sure(slug: str, value) -> bool:
    return _mark_value(slug, value) == "unsure"


def _score_one(slug: str, record: dict, value) -> dict:
    answer = record["answer"]
    if _not_sure(slug, value):
        return {"answered": False, "not_sure": True, "right": False, "mark": "unsure"}
    mark = _mark_value(slug, value)
    out = {"answered": True, "not_sure": False, "right": False, "mark": mark}
    if slug in ("small-v", "blog-language"):
        out["right"] = mark == answer
        return out
    if slug in ("ocr-rows", "kahawat-errors"):
        known_m = answer["m"]
        edits = _edits(value["text"], answer["text"])
        mark_ok = mark == known_m
        text_ok = _fold(value["text"]) == _fold(answer["text"])
        out["mark_ok"] = mark_ok
        out["text_ok"] = text_ok
        out["edits"] = {
            "letters": edits["letters"],
            "marks": edits["marks"],
            "spaces": edits["spaces"],
            "spaces_missing": edits["spaces_missing"],
            "spaces_extra": edits["spaces_extra"],
        }
        out["right"] = mark_ok and text_ok if known_m == "wrong" else mark_ok
        return out
    if slug == "dictionary-spaces":
        ans_text = answer if isinstance(answer, str) else answer.get("text", "")
        edits = _edits(value["text"], ans_text)
        text_ok = _fold(value["text"]) == _fold(ans_text)
        out["text_ok"] = text_ok
        out["edits"] = {
            "letters": edits["letters"],
            "marks": edits["marks"],
            "spaces_missing": edits["spaces_missing"],
            "spaces_extra": edits["spaces_extra"],
        }
        out["right"] = text_ok
        return out
    raise ValueError("unknown task: " + slug)


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _shown(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--task", required=True, choices=SLUGS)
    ap.add_argument("--name", required=True)
    ap.add_argument("--contrib-dir", default=str(DEFAULT_CONTRIB), help=argparse.SUPPRESS)
    a = ap.parse_args()
    src = Path(a.file)
    try:
        if not src.is_file():
            raise ValueError("file does not exist: " + str(src))
        if src.stat().st_size > MAX_BYTES:
            raise ValueError("file is larger than 2 MB")
        try:
            obj = json.loads(src.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ValueError("file is not valid JSON: " + str(e)) from e
        spec = get_spec(a.task)
        if not isinstance(obj, dict):
            raise ValueError("the file must hold a JSON object")
        check_records = check_cards.load_check_cards()["tasks"].get(a.task, [])
        check_by_id = {r["id"]: r for r in check_records}
        task_ids = set(spec["ids"])
        if len(obj) > len(task_ids) + len(check_records):
            raise ValueError("too many card entries")
        unknown = [k for k in obj if not isinstance(k, str) or (k not in task_ids and k not in check_by_id)]
        if unknown:
            raise ValueError("unknown card id: " + ", ".join(str(x) for x in unknown[:5]))
        for cid, value in obj.items():
            err = spec["validate"](value)
            if err:
                raise ValueError(f"card {cid}: {err}")
        _check_text_limits(a.task, obj)
        task_obj = {k: _fold_noon(v) for k, v in obj.items() if k in task_ids}
        check_obj = {k: _fold_noon(v) for k, v in obj.items() if k in check_by_id}
        scored = {}
        for cid, rec in ((r["id"], r) for r in check_records):
            if cid in check_obj:
                scored[cid] = _score_one(a.task, rec, check_obj[cid])
            else:
                scored[cid] = {"answered": False, "not_sure": False, "right": False, "not_marked": True}
        total_checks = len(check_records)
        answered = sum(1 for s in scored.values() if s.get("answered"))
        right = sum(1 for s in scored.values() if s.get("right"))
        not_sure = sum(1 for s in scored.values() if s.get("not_sure"))
        not_marked = sum(1 for s in scored.values() if s.get("not_marked"))
        wrong = answered - right
        pct = int(round(100 * right / answered)) if answered else 0
        trusted = answered >= 5 and right * 10 >= answered * 9
    except Exception as e:  # noqa: BLE001
        print("Refused: " + str(e), file=sys.stderr)
        return 1

    counts = collections.Counter(spec["mark"](v) for v in task_obj.values())
    order = list(spec["marks"]) + [k for k in counts if k not in spec["marks"]]
    mark_text = ", ".join(f"{mark_label(k)} {counts[k]}" for k in order if counts[k])
    date = datetime.date.today().strftime("%Y%m%d")
    name = safe_name(a.name)
    contrib = Path(a.contrib_dir)
    if not contrib.is_absolute():
        contrib = ROOT / contrib
    dst = contrib / a.task / f"{name}_{date}.json"
    check_dst = contrib / a.task / f"{name}_{date}.check.json"
    try:
        _write_json(dst, task_obj)
        if total_checks:
            cards_out = {}
            for rec in check_records:
                cid = rec["id"]
                entry = dict(scored[cid])
                if cid in check_obj:
                    entry["given"] = check_obj[cid]
                cards_out[cid] = entry
            payload = {
                "task": a.task,
                "name": a.name,
                "date": date,
                "check_cards": total_checks,
                "answered": answered,
                "right": right,
                "wrong": wrong,
                "not_sure": not_sure,
                "not_marked": not_marked,
                "percent_right": pct,
                "trusted": trusted,
                "cards": cards_out,
            }
            _write_json(check_dst, payload)
    except Exception as e:  # noqa: BLE001
        print("Refused: could not copy file: " + str(e), file=sys.stderr)
        return 1
    print(f"task: {a.task}")
    print(f"cards marked: {len(task_obj)} of {len(spec['ids'])}")
    print("marks: " + (mark_text or "none"))
    print("copied to: " + _shown(dst))
    heh = heh_cards({**task_obj, **check_obj})
    if heh:
        print(f"cards with Arabic ه (U+0647): {len(heh)}; decide ہ or ھ for each (text not changed):")
        for cid, field, words in heh:
            print(f"  {cid} ({field}): " + " ".join(words[:8]) + (" ..." if len(words) > 8 else ""))
    if total_checks:
        summary = f"check cards: {answered} of {total_checks} answered, {right} right ({pct}%); not sure {not_sure}"
        if not_marked:
            summary += f"; not marked {not_marked}"
        print(summary)
        if trusted:
            print("trust: trusted for this task")
        else:
            print("trust: not trusted for this task")
        print("check score: " + _shown(check_dst))
        for rec in check_records:
            cid = rec["id"]
            s = scored[cid]
            if not s.get("answered") or s.get("right"):
                continue
            detail = f"  {cid}: wrong"
            if "mark_ok" in s:
                detail += f"; mark {mark_label(s['mark'])} (expected {mark_label(rec['answer']['m'])})"
            if "edits" in s:
                e = s["edits"]
                if a.task == "dictionary-spaces":
                    detail += (f"; letters {e['letters']}, marks {e['marks']}, "
                               f"spaces missing {e['spaces_missing']}, extra {e['spaces_extra']}")
                else:
                    detail += f"; letters {e['letters']}, marks {e['marks']}, spaces {e['spaces']}"
            print(detail)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
