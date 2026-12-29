"""Tests for scripts/review_site/intake.py (phase 7, section 10.2 to 10.4).

Run: py -3 -X utf8 scripts/review_site/test_intake.py
Test files and outputs go under local/tmp/intake-tests/ (inside the repository).
"""
from __future__ import annotations

import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from review_site import check_cards  # noqa: E402
from review_site.task_specs import get_spec  # noqa: E402

INTAKE = ROOT / "scripts/review_site/intake.py"
TMP = ROOT / "local/tmp/intake-tests"
CONTRIB = TMP / "contrib"
DATE = datetime.date.today().strftime("%Y%m%d")


def run_intake(path: Path, task: str, name: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(INTAKE), str(path), "--task", task,
         "--name", name, "--contrib-dir", str(CONTRIB)],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


def write_json(path: Path, obj) -> Path:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def main() -> int:
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True)
    checks = []
    outputs = []

    def check(name: str, ok: bool, detail: str = ""):
        checks.append((name, ok, detail))

    # Files with all check cards right (trusted) and half wrong (not trusted).
    slug = "ocr-rows"
    check_records = check_cards.load_check_cards()["tasks"][slug]
    task_id = get_spec(slug)["ids"][0]
    task_value = {"m": "ok", "ocr": "x", "text": "x", "types": []}
    trusted_obj = {task_id: task_value}
    for rec in check_records:
        ans = rec["answer"]
        trusted_obj[rec["id"]] = {
            "m": ans["m"],
            "ocr": rec["shown"],
            "text": ans["text"],
            "types": [],
        }
    trusted_file = write_json(TMP / "trusted.json", trusted_obj)
    cp = run_intake(trusted_file, slug, "testtrusted")
    outputs.append(("trusted", cp))
    task_saved = CONTRIB / slug / f"testtrusted_{DATE}.json"
    check_saved = CONTRIB / slug / f"testtrusted_{DATE}.check.json"
    task_obj = json.loads(task_saved.read_text(encoding="utf-8")) if task_saved.exists() else {}
    check_obj = json.loads(check_saved.read_text(encoding="utf-8")) if check_saved.exists() else {}
    check("trusted file accepted", cp.returncode == 0, cp.stderr.strip())
    check("trusted output says trusted", "trust: trusted for this task" in cp.stdout, cp.stdout)
    check("trusted task file has only task cards", set(task_obj) == {task_id}, repr(sorted(task_obj)))
    check("trusted check file has all check cards right", check_obj.get("answered") == len(check_records)
          and check_obj.get("right") == len(check_records) and check_obj.get("trusted") is True,
          repr({k: check_obj.get(k) for k in ("answered", "right", "trusted")}))

    not_obj = {task_id: task_value}
    for i, rec in enumerate(check_records):
        ans = rec["answer"]
        if i < len(check_records) // 2:
            wrong_m = "ok" if ans["m"] == "wrong" else "wrong"
            not_obj[rec["id"]] = {
                "m": wrong_m,
                "ocr": rec["shown"],
                "text": rec["shown"],
                "types": [],
            }
        else:
            not_obj[rec["id"]] = {
                "m": ans["m"],
                "ocr": rec["shown"],
                "text": ans["text"],
                "types": [],
            }
    not_file = write_json(TMP / "not-trusted.json", not_obj)
    cp = run_intake(not_file, slug, "testnottrusted")
    outputs.append(("not trusted", cp))
    task_saved_n = CONTRIB / slug / f"testnottrusted_{DATE}.json"
    check_saved_n = CONTRIB / slug / f"testnottrusted_{DATE}.check.json"
    check_obj_n = json.loads(check_saved_n.read_text(encoding="utf-8")) if check_saved_n.exists() else {}
    check("not-trusted file accepted but not trusted", cp.returncode == 0
          and "trust: not trusted for this task" in cp.stdout, cp.stdout)
    check("not-trusted check file is not trusted", check_obj_n.get("trusted") is False
          and check_obj_n.get("right") == len(check_records) // 2,
          repr({k: check_obj_n.get(k) for k in ("answered", "right", "trusted")}))

    # Arabic heh (rule 7): listed with its words, text kept as sent; no list without it.
    heh_ids = get_spec("dictionary-spaces")["ids"][:2]
    heh_text = "lpp: امب کے هیٹھ امب نیہ هوتو"
    heh_file = write_json(TMP / "heh.json", {
        heh_ids[0]: {"m": "wrong", "ocr": heh_text, "text": heh_text, "types": ["spaces"]},
        heh_ids[1]: {"m": "wrong", "ocr": heh_text, "text": "ھوتو ہے", "types": []},
    })
    cp = run_intake(heh_file, "dictionary-spaces", "testheh")
    outputs.append(("Arabic heh list", cp))
    heh_saved = CONTRIB / "dictionary-spaces" / f"testheh_{DATE}.json"
    heh_obj = json.loads(heh_saved.read_text(encoding="utf-8")) if heh_saved.exists() else {}
    check("Arabic heh card listed with its words", cp.returncode == 0
          and "cards with Arabic ه (U+0647): 1;" in cp.stdout
          and f"  {heh_ids[0]} (text): هیٹھ هوتو" in cp.stdout
          and heh_ids[1] not in cp.stdout, cp.stdout)  # card 2: ه only in the shown text, fixed by the helper
    check("Arabic heh text kept as sent", heh_obj.get(heh_ids[0], {}).get("text") == heh_text,
          repr(heh_obj.get(heh_ids[0])))
    check("no heh list without Arabic heh", "U+0647" not in outputs[0][1].stdout, outputs[0][1].stdout)

    # Refusals: new limits.
    big = TMP / "too-big.json"
    big.write_bytes(b"{" + b" " * (2 * 1024 * 1024))
    cp = run_intake(big, slug, "bigfile")
    outputs.append(("refusal: 2 MB plus one byte", cp))
    check("file of 2 MB plus one byte refused", cp.returncode != 0
          and "file is larger than 2 MB" in cp.stderr, cp.stderr.strip())

    small_id = get_spec("small-v")["ids"][0]
    long_file = write_json(TMP / "long-text.json",
                           {small_id: {"m": "yes", "proposed": "x", "text": "x" * 5001}})
    cp = run_intake(long_file, "small-v", "longtext")
    outputs.append(("refusal: text of 5001 characters", cp))
    check("text of 5001 characters refused", cp.returncode != 0 and "longer than 5000" in cp.stderr,
          cp.stderr.strip())

    control_id = get_spec("ocr-rows")["ids"][1]
    control_file = write_json(TMP / "control-char.json",
                              {control_id: {"m": "ok", "ocr": "a\u0001b", "text": "ab", "types": []}})
    cp = run_intake(control_file, "ocr-rows", "control")
    outputs.append(("refusal: control character", cp))
    check("control character refused", cp.returncode != 0 and "control character" in cp.stderr,
          cp.stderr.strip())

    too_many_slug = "kahawat-errors"
    too_many = {cid: {"m": "ok", "ocr": "x", "text": "x", "types": []}
                for cid in get_spec(too_many_slug)["ids"]}
    for rec in check_cards.load_check_cards()["tasks"][too_many_slug]:
        too_many[rec["id"]] = {"m": "ok", "ocr": "x", "text": "x", "types": []}
    too_many["EXTRA"] = {"m": "ok", "ocr": "x", "text": "x", "types": []}
    too_many_file = write_json(TMP / "too-many.json", too_many)
    cp = run_intake(too_many_file, too_many_slug, "toomany")
    outputs.append(("refusal: too many entries", cp))
    check("too many entries refused", cp.returncode != 0 and "too many card entries" in cp.stderr,
          cp.stderr.strip())

    # Old refusals stay.
    bad_id_file = write_json(TMP / "bad-card-id.json",
                             {"NOPE": {"m": "yes", "proposed": "x", "text": "x"}})
    cp = run_intake(bad_id_file, "small-v", "badid")
    outputs.append(("refusal: unknown card id", cp))
    check("unknown card id refused", cp.returncode != 0 and "unknown card id" in cp.stderr, cp.stderr.strip())

    bad_mark_file = write_json(TMP / "bad-mark-value.json",
                               {small_id: {"m": "maybe", "proposed": "x", "text": "x"}})
    cp = run_intake(bad_mark_file, "small-v", "badmark")
    outputs.append(("refusal: bad mark value", cp))
    check("bad mark value refused", cp.returncode != 0 and "unknown mark value" in cp.stderr, cp.stderr.strip())

    bad_json_file = TMP / "not-json.json"
    bad_json_file.write_text("{nope", encoding="utf-8")
    cp = run_intake(bad_json_file, "small-v", "badjson")
    outputs.append(("refusal: not valid JSON", cp))
    check("not JSON refused", cp.returncode != 0 and "not valid JSON" in cp.stderr, cp.stderr.strip())

    cp = run_intake(TMP / "missing.json", "small-v", "missing")
    outputs.append(("refusal: missing file", cp))
    check("missing file refused", cp.returncode != 0 and "does not exist" in cp.stderr, cp.stderr.strip())

    for label, proc in outputs:
        print(f"== {label} (exit {proc.returncode}) ==")
        if proc.stdout.strip():
            print(proc.stdout.rstrip())
        if proc.stderr.strip():
            print(proc.stderr.rstrip())
    print("== results ==")
    for name, ok, detail in checks:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + detail))
    return 0 if all(ok for _n, ok, _d in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
