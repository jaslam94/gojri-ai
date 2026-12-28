"""Build the hidden check cards for the review site.

The answer list is scripts/review_site/check_cards.json (tracked, never copied to the site).
Selection and placement use the fixed seed 20261228. Only the site builders add these cards; the
local pages without --site carry no check cards.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK_JSON = Path(__file__).resolve().parent / "check_cards.json"
SEED = 20261228
SLUGS = ("small-v", "ocr-rows", "kahawat-errors", "dictionary-spaces", "test-pages", "blog-language")
EXPECTED_COUNTS = {
    "small-v": 5,
    "ocr-rows": 12,
    "kahawat-errors": 3,
    "dictionary-spaces": 20,
    "test-pages": 0,
    "blog-language": 13,
}
EXAMPLE_KEYS = {
    "ocr-rows": "Banjara|78|15",
    "kahawat-errors": "32|2|idiom",
    "dictionary-spaces": "3",
    "blog-language": "Banjara|60|4",
}
GOLD_DIR = ROOT / "data/gold"
GOLD_GHAZAL = GOLD_DIR / "transcriptions/gojri_ghazal/gojri_ghazal_gold.txt"
RANDOM_OCR_MARKS = ROOT / "data/reviews/random-ocr-rows/review_marks_20261126.json"
KAHAWAT_OUTLIERS = ROOT / "data/reviews/kahawat-outliers/review_marks_20261128.json"
KAHAWAT_RUN = ROOT / "data/ocr/kahawat-final3"
SPACING_MARKS = ROOT / "data/reviews/kahawat-spacing/spacing_marks_20261121.json"
SPACING_SAMPLE = ROOT / "data/reviews/kahawat-spacing/sample.json"
SPACING_SPLIT = ROOT / "data/reviews/kahawat-spacing/split_20261123.json"
LANG_TAGS = ROOT / "data/reviews/prose-language/lang_tags_final_20261124.json"
PROSE_CROPS = ROOT / "data/ocr/prose-aws-full2"
_CARD_COUNT_RE = re.compile(r'(<span class="card-count">)(\d+) / (\d+)(</span>)')
_SMALL_V_ROW_LINES = [2] + list(range(4, 23))


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _small_v_records(task_ids: set[str], rng: random.Random) -> list[dict]:
    lines = GOLD_GHAZAL.read_text(encoding="utf-8").splitlines()
    used_lines = {int(cid.split("|")[1]) for cid in task_ids if cid.startswith("gojri_ghazal|")}
    candidates = []
    for line_no in _SMALL_V_ROW_LINES:
        if line_no in used_lines:
            continue
        line = lines[line_no].replace("\u0768", "\u0769")
        for wi, word in enumerate(line.split()):
            if not re.search("[نلݩڵ]", word):
                continue
            cid = f"gojri_ghazal|{line_no}|{wi}"
            if cid in task_ids:
                continue
            candidates.append({
                "id": cid,
                "word": word,
                "has_v": bool(re.search("[ݩڵ]", word)),
            })
    with_v = sorted((c for c in candidates if c["has_v"]), key=lambda c: c["id"])
    without_v = sorted((c for c in candidates if not c["has_v"]), key=lambda c: c["id"])
    count = EXPECTED_COUNTS["small-v"]
    n_with = (count + 1) // 2
    n_without = count - n_with
    if len(with_v) < n_with or len(without_v) < n_without:
        raise ValueError("not enough small-v check card words on gold page 40")
    picked = rng.sample(with_v, n_with) + rng.sample(without_v, n_without)
    records = []
    for c in picked:
        word = c["word"]
        if c["has_v"]:
            shown = word
            answer = "yes"
        else:
            shown = None
            for i, ch in enumerate(word):
                if ch == "ن":
                    shown = word[:i] + "ݩ" + word[i + 1:]
                    break
                if ch == "ل":
                    shown = word[:i] + "ڵ" + word[i + 1:]
                    break
            if shown is None:
                raise ValueError("small-v word has no ن or ل: " + word)
            answer = "no"
        records.append({"id": c["id"], "answer": answer, "shown": shown})
    return sorted(records, key=lambda r: r["id"])


def _ocr_rows_records(task_ids: set[str], rng: random.Random) -> list[dict]:
    marks = _read_json(RANDOM_OCR_MARKS)
    example = EXAMPLE_KEYS["ocr-rows"]
    pool = []
    for key, value in marks.items():
        if key == example or key in task_ids or not isinstance(value, dict):
            continue
        book, page, row = key.split("|")
        src = PROSE_CROPS / book / "crops" / f"p{int(page):03d}" / f"L{int(row):02d}.png"
        if not src.exists():
            continue
        pool.append(key)
    picked = rng.sample(sorted(pool), EXPECTED_COUNTS["ocr-rows"])
    records = []
    for key in picked:
        v = marks[key]
        records.append({
            "id": key,
            "answer": {"m": v["m"], "text": v["text"]},
            "shown": v["ocr"],
        })
    return sorted(records, key=lambda r: r["id"])


def _field_exists(key: str) -> bool:
    p, ei, field = key.split("|")
    path = KAHAWAT_RUN / f"page_{int(p):03d}.json"
    if not path.exists():
        return False
    page = _read_json(path)
    entries = page.get("entries", [])
    if int(ei) >= len(entries):
        return False
    entry = entries[int(ei)]
    if field == "idiom":
        return bool(entry.get("yr"))
    if field == "meaning":
        return bool(entry.get("yl"))
    return False


def _kahawat_errors_records(task_ids: set[str], rng: random.Random) -> list[dict]:
    marks = _read_json(KAHAWAT_OUTLIERS)
    example = EXAMPLE_KEYS["kahawat-errors"]
    pool = []
    for key, value in marks.items():
        if key == example or key in task_ids or not isinstance(value, dict):
            continue
        if value.get("m") not in ("ok", "wrong"):
            continue
        if not _field_exists(key):
            continue
        pool.append(key)
    picked = rng.sample(sorted(pool), EXPECTED_COUNTS["kahawat-errors"])
    records = []
    for key in picked:
        v = marks[key]
        records.append({
            "id": key,
            "answer": {"m": v["m"], "text": v["text"]},
            "shown": v["ocr"],
        })
    return sorted(records, key=lambda r: r["id"])


def _dictionary_spaces_records(task_ids: set[str], rng: random.Random) -> list[dict]:
    marks = _read_json(SPACING_MARKS)
    sample = {str(e["id"]): e for e in _read_json(SPACING_SAMPLE)}
    split = _read_json(SPACING_SPLIT)
    example = EXAMPLE_KEYS["dictionary-spaces"]
    pool = []
    for idx in sorted(set(split["dev"])):
        key = str(idx)
        if key == example or key in task_ids:
            continue
        if key not in marks or key not in sample:
            continue
        v = marks[key]
        if not isinstance(v, dict) or not isinstance(v.get("text"), str):
            continue
        if not isinstance(sample[key].get("text"), str):
            continue
        pool.append(key)
    picked = rng.sample(pool, EXPECTED_COUNTS["dictionary-spaces"])
    records = []
    for key in picked:
        records.append({
            "id": key,
            "answer": marks[key]["text"],
            "shown": sample[key]["text"],
        })
    return sorted(records, key=lambda r: r["id"])


def _blog_language_records(task_ids: set[str], rng: random.Random) -> list[dict]:
    tags = _read_json(LANG_TAGS)
    example = EXAMPLE_KEYS["blog-language"]
    pool = []
    for key, value in tags.items():
        if key == example or key in task_ids or not isinstance(value, dict):
            continue
        if value.get("tag") not in ("gju", "urd"):
            continue
        if not isinstance(value.get("text"), str) or not value["text"].strip():
            continue
        pool.append(key)
    picked = rng.sample(sorted(pool), EXPECTED_COUNTS["blog-language"])
    records = []
    for key in picked:
        v = tags[key]
        records.append({
            "id": key,
            "answer": v["tag"],
            "shown": v["text"],
        })
    return sorted(records, key=lambda r: r["id"])


def build_records(task_ids_by_slug: dict[str, set[str]] | None = None) -> dict:
    """Return the full check card answer structure, or raise when a rule is broken."""
    task_ids_by_slug = task_ids_by_slug or {}
    tasks: dict[str, list[dict]] = {"test-pages": []}
    builders = (
        ("small-v", _small_v_records),
        ("ocr-rows", _ocr_rows_records),
        ("kahawat-errors", _kahawat_errors_records),
        ("dictionary-spaces", _dictionary_spaces_records),
        ("blog-language", _blog_language_records),
    )
    for slug, fn in builders:
        rng = random.Random(SEED)
        task_ids = set(task_ids_by_slug.get(slug, set()))
        records = fn(task_ids, rng)
        expected = EXPECTED_COUNTS[slug]
        if len(records) != expected:
            raise ValueError(f"{slug}: {len(records)} check cards, expected {expected}")
        ids = [r["id"] for r in records]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{slug}: duplicate check card id")
        overlap = sorted(set(ids) & task_ids)
        if overlap:
            raise ValueError(f"{slug}: check card id equals task card id: {overlap[0]}")
        example = EXAMPLE_KEYS.get(slug)
        if example and example in ids:
            raise ValueError(f"{slug}: check card equals a worked example: {example}")
        tasks[slug] = records
    ordered = {slug: tasks[slug] for slug in SLUGS}
    return {"seed": SEED, "tasks": ordered}


def write_check_cards(task_ids_by_slug: dict[str, set[str]] | None = None) -> Path:
    data = build_records(task_ids_by_slug)
    CHECK_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return CHECK_JSON


def validate_saved(task_ids_by_slug: dict[str, set[str]] | None = None) -> None:
    """Fail the build if the saved answer list breaks a check card rule."""
    if not CHECK_JSON.exists():
        return
    task_ids_by_slug = task_ids_by_slug or {}
    tasks = load_check_cards()["tasks"]
    for slug in SLUGS:
        records = tasks.get(slug, [])
        expected = EXPECTED_COUNTS[slug]
        if len(records) != expected:
            raise ValueError(f"{slug}: {len(records)} check cards in check_cards.json, expected {expected}")
        ids = [r["id"] for r in records]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{slug}: duplicate check card id in check_cards.json")
        overlap = sorted(set(ids) & set(task_ids_by_slug.get(slug, set())))
        if overlap:
            raise ValueError(f"{slug}: check card id equals task card id: {overlap[0]}")
        example = EXAMPLE_KEYS.get(slug)
        if example and example in ids:
            raise ValueError(f"{slug}: check card equals a worked example: {example}")


def load_check_cards() -> dict:
    if not CHECK_JSON.exists():
        raise FileNotFoundError("missing check card answer file: " + str(CHECK_JSON))
    data = _read_json(CHECK_JSON)
    tasks = data.get("tasks")
    if not isinstance(tasks, dict):
        raise ValueError("check_cards.json has no tasks object")
    for slug in SLUGS:
        tasks.setdefault(slug, [])
    return data


def counts() -> dict[str, int]:
    data = load_check_cards()
    return {slug: len(data["tasks"].get(slug, [])) for slug in SLUGS}


def _renumber(cards: list[str]) -> list[str]:
    total = len(cards)
    out = []
    for i, card in enumerate(cards, 1):
        if len(_CARD_COUNT_RE.findall(card)) != 1:
            raise ValueError("a card must hold exactly one card-count label")
        out.append(_CARD_COUNT_RE.sub(
            lambda m, i=i: f"{m.group(1)}{i} / {total}{m.group(4)}", card, count=1
        ))
    return out


def merge_cards(task_html: list[str], check_html: list[str], seed: int = SEED) -> list[str]:
    """Keep task cards in order, insert check cards at fixed-seed random positions, renumber."""
    if not check_html:
        return list(task_html)
    n, m = len(task_html), len(check_html)
    rng = random.Random(seed)
    check_list = list(check_html)
    rng.shuffle(check_list)
    slots = set(rng.sample(range(n + m), m))
    out = []
    ti = ci = 0
    for pos in range(n + m):
        if pos in slots:
            out.append(check_list[ci])
            ci += 1
        else:
            out.append(task_html[ti])
            ti += 1
    return _renumber(out)
