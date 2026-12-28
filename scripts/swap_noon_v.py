"""Swap noon with small tah U+0768 to noon with small v U+0769 in project data.

Speaker ruling (2026-12-28): U+0768 is not a Gojri letter. A printed small v
over noon is U+0769, like U+06B5 for lam. Every U+0768 in our data was placed
where the print shows the v, so this is a one-to-one swap.

Run: py -3 -X utf8 scripts/swap_noon_v.py            (dry run, lists files)
     py -3 -X utf8 scripts/swap_noon_v.py --apply    (writes files)
Only U+0768 becomes U+0769. Line endings and byte order marks stay as they are.
After --apply the script scans the included paths again and fails if any U+0768
is left.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OLD = "\u0768"
NEW = "\u0769"
OLD_BYTES = OLD.encode("utf-8")
NEW_BYTES = NEW.encode("utf-8")

INCLUDES = (
    "data/gold/transcriptions",
    "data/test-locked/drafts",
    "data/ocr-output",
    "data/ocr",
    "data/decode/out",
    "local/gold-v-review",
    "local/inpage-test",
    "local/ocr-tools/weights/large_gojri_BminN.chars.txt",
    "data/test-locked/review.html",
    "scripts/review_site/check_cards.json",
)

EXCLUDES = (
    "datasets",
    "pdfs",
    "local/asr-runs",
    "local/voice-test-cv28",
    "data/extracted/clean-pdf",
    "data/synth",
    "LOG.md",
    "plans",
)

# Skip binary files: images, fonts, model weights, archives and such.
BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".ico",
    ".pdf", ".ttf", ".otf", ".woff", ".woff2", ".pth", ".pt", ".bin", ".ckpt",
    ".pkl", ".pickle", ".gz", ".zip", ".tar", ".npy", ".npz", ".mp3", ".wav",
    ".mp4", ".mov", ".pyc", ".so", ".dll", ".exe", ".db", ".sqlite",
}


def relpath(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def is_excluded(path: Path) -> bool:
    rel = relpath(path)
    for ex in EXCLUDES:
        if rel == ex or rel.startswith(ex + "/"):
            return True
    return False


def included_files() -> list[tuple[str, Path]]:
    """(include label, file) for every text file inside the included paths."""
    out = []
    seen = set()
    for item in INCLUDES:
        p = ROOT / item
        if not p.exists():
            raise FileNotFoundError("included path does not exist: " + item)
        files = [p] if p.is_file() else sorted(q for q in p.rglob("*") if q.is_file())
        for f in files:
            if f in seen or is_excluded(f):
                continue
            if f.suffix.lower() in BINARY_EXT:
                continue
            seen.add(f)
            out.append((item, f))
    return out


def scan() -> tuple[list[tuple[str, str, int]], int]:
    """Return [(include label, relative path, count)] with counts > 0, and scanned file count."""
    hits = []
    scanned = 0
    for label, f in included_files():
        try:
            data = f.read_bytes()
            text = data.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        n = text.count(OLD)
        if n:
            hits.append((label, relpath(f), n))
    return hits, scanned


def apply_swaps(hits: list[tuple[str, str, int]]) -> int:
    changed = 0
    for _label, rel, expected in hits:
        path = ROOT / rel
        data = path.read_bytes()
        n = data.count(OLD_BYTES)
        if n != expected:
            raise ValueError(f"byte count changed for {rel}: {n} != {expected}")
        text = data.decode("utf-8")
        if text.count(OLD) != n:
            raise ValueError(f"non-canonical UTF-8 form of U+0768 in {rel}")
        path.write_bytes(data.replace(OLD_BYTES, NEW_BYTES))
        changed += n
    return changed


def print_summary(hits: list[tuple[str, str, int]]) -> None:
    by_label: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for label, rel, n in hits:
        by_label[label].append((rel, n))
    print("per path:")
    for label in INCLUDES:
        files = by_label.get(label, [])
        print(f"  {label}: files {len(files)}, U+0768 {sum(n for _, n in files)}")
    print(f"total: files {len(hits)}, U+0768 {sum(n for _, _, n in hits)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="list files and counts without writing (default)")
    mode.add_argument("--apply", action="store_true", help="write the swap U+0768 -> U+0769")
    args = ap.parse_args()
    dry_run = not args.apply

    hits, scanned = scan()
    print(("dry run" if dry_run else "apply") + f": scanned {scanned} UTF-8 files")
    for _label, rel, n in hits:
        print(f"{n:5d}  {rel}")
    print_summary(hits)
    if dry_run:
        return 0

    changed = apply_swaps(hits)
    print(f"changed characters: {changed} in {len(hits)} files")
    left, _ = scan()
    remaining = sum(n for _, _, n in left)
    print(f"after apply: U+0768 count in included paths: {remaining}")
    if remaining:
        for _label, rel, n in left:
            print(f"  LEFT {n:5d}  {rel}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
