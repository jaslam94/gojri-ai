"""Title-page credits shared by the review site builders.

Reads data/pdf-corpus/TITLE-PAGES.tsv once. A book without a row stops the build.
"""
from __future__ import annotations

import csv
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TITLE_PAGES = ROOT / "data/pdf-corpus/TITLE-PAGES.tsv"
CREDITS_NOTE = (
    "Credits are taken from the title page of each book. For three dictionary files with no title page, "
    "the credit is from the page footer. If a credit is wrong, please open an issue."
)
FIELDS = (
    ("title", "Title"),
    ("title_urdu", "Urdu title"),
    ("author_or_poet", "Author or poet"),
    ("compiler_editor", "Compiler or editor"),
    ("translator", "Translator"),
    ("publisher", "Publisher"),
    ("year", "Year"),
)
_CACHE: dict | None = None


def _norm_key(key: object) -> str:
    s = str(key).strip().replace("\\", "/")
    try:
        p = Path(s)
        if p.is_absolute():
            s = p.resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        pass
    return s.lstrip("./")


def load_title_pages() -> dict:
    """Return the title-page table, indexed by pdf path and by file name."""
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    if not TITLE_PAGES.exists():
        raise SystemExit("missing credits file: " + str(TITLE_PAGES))
    by_path: dict[str, dict] = {}
    by_base: dict[str, dict] = {}
    with TITLE_PAGES.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for raw in reader:
            row = {k: (v or "").strip() for k, v in raw.items()}
            path = _norm_key(row.get("pdf", ""))
            if not path:
                continue
            row["_pdf"] = path
            if path in by_path:
                raise SystemExit("duplicate row in TITLE-PAGES.tsv: " + path)
            by_path[path] = row
            base = path.rsplit("/", 1)[-1]
            if base in by_base and by_base[base]["_pdf"] != path:
                raise SystemExit("two books share a file name in TITLE-PAGES.tsv: " + base)
            by_base[base] = row
    _CACHE = {"by_path": by_path, "by_base": by_base}
    return _CACHE


def get_book(key: object) -> dict:
    index = load_title_pages()
    norm = _norm_key(key)
    row = index["by_path"].get(norm)
    if row is None:
        base = norm.rsplit("/", 1)[-1]
        row = index["by_base"].get(base)
    if row is None:
        raise SystemExit("book has no row in data/pdf-corpus/TITLE-PAGES.tsv: " + str(key))
    return row


def credit_html(key: object) -> str:
    """One book credit: all non-empty title-page fields, Urdu title in bdi."""
    row = get_book(key)
    parts = []
    for col, label in FIELDS:
        value = (row.get(col) or "").strip()
        if not value:
            continue
        if col == "author_or_poet":
            if value.endswith("(poet)"):
                label = "Poet"
                value = value[:-len("(poet)")].rstrip()
            else:
                label = "Author"
        if col == "title_urdu":
            value_html = f'<bdi dir="rtl" lang="ur">{html.escape(value)}</bdi>'
        else:
            value_html = html.escape(value)
        parts.append(f'<span class="credit-field"><b>{html.escape(label)}:</b> {value_html}</span>')
    return " &middot; ".join(parts)


def source_titles(keys) -> str:
    """Book titles only: English title and the Urdu title in bdi, comma separated."""
    parts = []
    seen = set()
    for key in keys:
        row = get_book(key)
        if row["_pdf"] in seen:
            continue
        seen.add(row["_pdf"])
        title = row.get("title", "").strip()
        urdu = row.get("title_urdu", "").strip()
        text = html.escape(title)
        if urdu:
            text += f' (<bdi dir="rtl" lang="ur">{html.escape(urdu)}</bdi>)'
        parts.append(f'<span class="source-title">{text}</span>')
    return ", ".join(parts)


def source_link() -> str:
    return '<a href="#credits">(full credits at the bottom of this page)</a>'


def note_html() -> str:
    return "<p>" + html.escape(CREDITS_NOTE) + "</p>"
