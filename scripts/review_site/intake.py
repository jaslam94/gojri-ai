"""Check and copy one helper review file.

Run: py -3 -X utf8 scripts/review_site/intake.py <file> --task <slug> --name <name>
The file must be valid JSON with card ids and mark values of the task. It is copied
to data/reviews/contrib/<slug>/<name>_<YYYYMMDD>.json only after the check passes.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from review_site.task_specs import get_spec, mark_label, validate_marks  # noqa: E402

DEFAULT_CONTRIB = ROOT / "data/reviews/contrib"
SLUGS = ("small-v", "ocr-rows", "kahawat-errors", "dictionary-spaces", "test-pages", "blog-language")


def safe_name(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9-]", "-", name.strip())[:30]
    return s or "helper"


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
        try:
            obj = json.loads(src.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ValueError("file is not valid JSON: " + str(e)) from e
        spec = validate_marks(a.task, obj)
    except Exception as e:  # noqa: BLE001
        print("Refused: " + str(e), file=sys.stderr)
        return 1

    counts = collections.Counter(spec["mark"](v) for v in obj.values())
    order = list(spec["marks"]) + [k for k in counts if k not in spec["marks"]]
    mark_text = ", ".join(f"{mark_label(k)} {counts[k]}" for k in order if counts[k])
    date = datetime.date.today().strftime("%Y%m%d")
    name = safe_name(a.name)
    contrib = Path(a.contrib_dir)
    if not contrib.is_absolute():
        contrib = ROOT / contrib
    dst = contrib / a.task / f"{name}_{date}.json"
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    except Exception as e:  # noqa: BLE001
        print("Refused: could not copy file: " + str(e), file=sys.stderr)
        return 1
    try:
        shown = dst.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        shown = str(dst)
    print(f"task: {a.task}")
    print(f"cards marked: {len(obj)} of {len(spec['ids'])}")
    print("marks: " + (mark_text or "none"))
    print("copied to: " + shown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
