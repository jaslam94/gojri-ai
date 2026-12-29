"""Build the local Gojri AI review site and run the checks of plan section 7.

The site folder is gitignored (local/review-site). The page pictures are copies of
the local crops. The font and its OFL licence are copied from scripts/review_site/fonts.
Run: py -3 -X utf8 scripts/review_site/build_site.py
"""
from __future__ import annotations

import argparse
import csv
import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from review_site import check_cards  # noqa: E402
from review_site import credits as site_credits  # noqa: E402
from review_site import shell  # noqa: E402
from review_site import task_specs  # noqa: E402
from review_site.config import TASKS  # noqa: E402

DEFAULT_OUT = ROOT / "local/review-site"
FONT_SRC = HERE / "fonts"
SHOTS = ROOT / "local/tmp/review-site-shots"
BROWSER_CHECK = HERE / "browser_check.py"
LOCAL_PKGS = ROOT / "local/review-test/site-packages"
ARABIC_CHAR = re.compile("[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")

START_JS = r"""
(function () {
  "use strict";
  document.querySelectorAll(".task-card[data-store-key]").forEach(function (card) {
    var key = card.getAttribute("data-store-key");
    var total = parseInt(card.getAttribute("data-total"), 10) || 0;
    var mode = card.getAttribute("data-count-mode") || "marks";
    var marks = GR.getJSON(key, {});
    var done = 0;
    if (marks && typeof marks === "object" && !Array.isArray(marks)) {
      var keys = Object.keys(marks);
      if (mode === "done") {
        done = keys.filter(function (k) { var v = marks[k]; return !!(v && typeof v === "object" && v.done); }).length;
      } else {
        done = keys.length;
      }
    }
    if (done > total) done = total;
    var text = card.querySelector(".progress-text");
    if (text) text.textContent = "on this device: " + done + " of " + total + " done";
  });
  var rules = document.getElementById("rules");
  if (rules) {
    if (GR.getString("start_rules_seen") === "1") {
      rules.open = false;
    } else {
      rules.open = true;
      GR.setString("start_rules_seen", "1");
    }
  }
})();
"""

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
}


class VisibleText(HTMLParser):
    """Visible text of an HTML page, without script or style blocks."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in ("script", "style"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag.lower() in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())


class TextAudit(HTMLParser):
    """Find Arabic text outside an RTL context and Latin text in Urdu UI lines."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.arabic_outside = []
        self.latin_in_ur = []
        self.arabic_attrs = []

    def _ctx(self):
        if not self.stack:
            return {"rtl": False, "ur_line": False, "ltr": False, "skip": False}
        return self.stack[-1]

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attr = {k.lower(): (v or "") for k, v in attrs}
        for name, value in attr.items():
            if ARABIC_CHAR.search(value):
                self.arabic_attrs.append(f"<{tag} {name}>")
        parent = self._ctx()
        classes = set(attr.get("class", "").split())
        skip = parent["skip"] or tag in ("script", "style")
        rtl = (
            parent["rtl"]
            or attr.get("dir", "").lower() == "rtl"
            or attr.get("lang", "").lower() == "ur"
            or bool(classes & {"ur", "ctx", "txt"})
            or any(c.startswith("ur-") for c in classes)
            or tag in ("bdi",) and attr.get("dir", "").lower() == "rtl"
        )
        has_ur_class = any(c == "ur" or c.startswith("ur-") for c in classes)
        ur_line = parent["ur_line"] or has_ur_class
        ltr = parent["ltr"] or (tag == "bdi" and attr.get("dir", "").lower() == "ltr")
        if tag not in VOID_TAGS:
            self.stack.append({"tag": tag, "rtl": rtl, "ur_line": ur_line, "ltr": ltr, "skip": skip})

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in VOID_TAGS:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        ctx = self._ctx()
        if ctx["skip"]:
            return
        if not ctx["rtl"] and ARABIC_CHAR.search(data):
            snippet = " ".join(data.split())[:70]
            self.arabic_outside.append(snippet)
        if ctx["ur_line"] and not ctx["ltr"] and re.search(r"[A-Za-z]", data):
            snippet = " ".join(data.split())[:70]
            self.latin_in_ur.append(snippet)


def audit_html(text: str) -> TextAudit:
    a = TextAudit()
    a.feed(text)
    a.close()
    return a


class CardShape(HTMLParser):
    """Tags, attributes and classes in one card fragment."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = set()
        self.attr_names = set()
        self.tag_attrs = set()
        self.classes = set()

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        self.tags.add(tag)
        for key, value in attrs:
            key = key.lower()
            self.attr_names.add(key)
            self.tag_attrs.add((tag, key))
            if key == "class":
                for cls in (value or "").split():
                    self.classes.add(cls)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def render_start(tasks: list[dict], totals: dict[str, int] | None = None) -> str:
    steps = [
        ("1", "Pick a task.", "ایک کام چنیں۔"),
        (
            "2",
            "Look at the picture and fix the text. Your work saves in this browser by itself.",
            "تصویر دیکھیں اور متن درست کریں۔ آپ کا کام اسی براؤزر میں خود محفوظ رہتا ہے۔",
        ),
        (
            "3",
            "When you stop, press Save my work, then send the file.",
            'جب رکیں تو <bdi dir="ltr">Save my work</bdi> دبائیں، پھر فائل بھیجیں۔',
        ),
    ]
    steps_html = "".join(
        f'<li class="step"><span class="num" aria-hidden="true">{n}</span>'
        f'<div><b>{shell.esc(en)}</b><span class="ur" lang="ur" dir="rtl">{ur_html}</span></div></li>'
        for n, en, ur_html in steps
    )
    cards = []
    for t in tasks:
        href = f'{t["slug"]}/index.html'
        mode = t.get("count_mode", "marks")
        total = (totals or {}).get(t["slug"], t["total"])
        items_label = re.sub(r"^\d+", str(total), t["items_en"], count=1)
        title_html = t.get("title_en_html", shell.esc(t["title_en"]))
        meta = f'{shell.esc(items_label)} &middot; {shell.esc(t["time_en"])}'
        cards.append(
            f'<article class="task-card" data-slug="{shell.esc(t["slug"])}" '
            f'data-store-key="{shell.esc(t["store_key"])}" data-total="{total}" '
            f'data-count-mode="{shell.esc(mode)}">'
            f'<a class="task-row-link" href="{shell.esc(href)}">'
            '<div class="task-row-head">'
            f'<h3 class="task-row-title">{title_html}</h3>'
            '<span class="task-row-leader" aria-hidden="true"></span>'
            f'<span class="task-row-ur ur" lang="ur" dir="rtl">{shell.esc(t["title_ur"])}</span>'
            "</div>"
            '<div class="task-row-sub">'
            f'<span class="task-row-meta">{meta}</span>'
            f'<span class="progress-text">on this device: 0 of {total} done</span>'
            "</div>"
            "</a></article>"
        )
    body = (
        shell.site_header("index.html")
        + '<main class="wrap site-main">'
        + '<section class="hero">'
        + "<h1>Help Gojri AI: check Gojri text</h1>"
        + '<p class="ur ur-main" lang="ur" dir="rtl">گوجری اے آئی کی مدد کریں: گوجری متن چیک کریں</p>'
        + '<p class="lead">Gojri speakers can help check machine-read text. No technical skill is needed. '
        "Your work stays in this browser until you send the file.</p>"
        + f'<ol class="steps">{steps_html}</ol>'
        + "</section>"
        + '<section class="task-section" aria-labelledby="tasks-title">'
        + '<h2 id="tasks-title">Tasks</h2>'
        + f'<div class="task-list">{"".join(cards)}</div>'
        + "</section>"
        + shell.rules_box()
        + "</main>"
        + shell.footer()
    )
    return shell.page("Help Gojri AI: check Gojri text", "", "start-page", body, (shell.COMMON_JS, START_JS))


def build(out: Path) -> Path:
    out = out.resolve()
    local_root = (ROOT / "local").resolve()
    if not out.is_relative_to(local_root):
        raise SystemExit(f"site folder must be inside {local_root}")
    task_ids_by_slug = {t["slug"]: set(task_specs.get_spec(t["slug"])["ids"]) for t in TASKS}
    check_cards.validate_saved(task_ids_by_slug)
    check_cards.write_check_cards(task_ids_by_slug)
    if out.exists():
        shutil.rmtree(out)
    (out / "fonts").mkdir(parents=True)
    for name in ("NotoNastaliqUrdu.ttf", "OFL.txt"):
        src = FONT_SRC / name
        if not src.exists():
            raise FileNotFoundError(src)
        shutil.copy2(src, out / "fonts" / name)
    for t in TASKS:
        cmd = [sys.executable, "-X", "utf8", str(t["builder"]), *t["builder_args"], "--site", str(out)]
        subprocess.run(cmd, cwd=str(ROOT), check=True)
    check_data = check_cards.load_check_cards()["tasks"]
    totals = {t["slug"]: t["total"] + len(check_data.get(t["slug"], [])) for t in TASKS}
    (out / "index.html").write_text(render_start(TASKS, totals), encoding="utf-8")
    return out


def text_files(root: Path) -> list[Path]:
    suffixes = {".html", ".js", ".css", ".json", ".txt", ".svg", ".xml"}
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in suffixes)


def rel(p: Path) -> str:
    return p.resolve().relative_to(ROOT).as_posix()


def run_browser_check(out: Path) -> dict:
    env = os.environ.copy()
    pkg = str(LOCAL_PKGS)
    old_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = pkg + (os.pathsep + old_pp if old_pp else "")
    tmp = ROOT / "local/tmp/browser-temp"
    tmp.mkdir(parents=True, exist_ok=True)
    env["TEMP"] = str(tmp)
    env["TMP"] = str(tmp)
    env["TMPDIR"] = str(tmp)
    try:
        cp = subprocess.run(
            [sys.executable, "-X", "utf8", str(BROWSER_CHECK), "--site", str(out), "--shots", str(SHOTS)],
            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=900,
        )
    except Exception as e:  # noqa: BLE001
        return {"error": type(e).__name__ + ": " + str(e)}
    if cp.returncode != 0 and not cp.stdout.strip():
        return {"error": "browser check exit " + str(cp.returncode) + ": " + cp.stderr[-3000:]}
    lines = [line for line in cp.stdout.strip().splitlines() if line.strip()]
    if not lines:
        return {"error": "browser check gave no output: " + cp.stderr[-3000:]}
    try:
        result = json.loads(lines[-1])
    except Exception as e:  # noqa: BLE001
        return {"error": "browser check output is not JSON: " + type(e).__name__ + ": " + cp.stderr[-1000:]}
    if cp.returncode != 0:
        result["returncode"] = cp.returncode
        result["stderr"] = cp.stderr[-2000:]
    return result


def run_checks(out: Path) -> tuple[list[dict], dict]:
    files = text_files(out)
    all_files = sorted(p for p in out.rglob("*") if p.is_file())
    text = {p: p.read_text(encoding="utf-8", errors="replace") for p in files}
    check_data = check_cards.load_check_cards()["tasks"]
    check_counts = {slug: len(check_data.get(slug, [])) for slug in (t["slug"] for t in TASKS)}
    checks = []

    def add(n, name, ok, detail):
        checks.append({"id": n, "name": name, "status": "pass" if ok else "fail", "detail": detail})

    # 1. No local paths
    path_bad = []
    needles = ("D:", "C:", "\\Users", "local/", "datasets/", "pdfs/")
    for p, t in text.items():
        for needle in needles:
            if needle in t:
                path_bad.append(rel(p) + ": " + repr(needle))
    add(1, "No local path in HTML, JS or JSON", not path_bad, "none" if not path_bad else "; ".join(path_bad[:8]))

    # 2. No email, SAGEMAKER, ARN or access key
    sec_bad = []
    email_re = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    for p, t in text.items():
        if email_re.search(t):
            sec_bad.append(rel(p) + ": email")
        if re.search(r"sagemaker", t, re.I):
            sec_bad.append(rel(p) + ": SAGEMAKER")
        if re.search(r"arn:aws", t, re.I):
            sec_bad.append(rel(p) + ": arn:aws")
        if re.search(r"(?:AKIA|ASIA)[0-9A-Z]{16}", t) or "aws_secret_access_key" in t.lower():
            sec_bad.append(rel(p) + ": access key pattern")
    add(2, "No email, SAGEMAKER, ARN or access key pattern", not sec_bad, "none" if not sec_bad else "; ".join(sec_bad[:8]))

    # 3. No hidden answers
    names_bad = [rel(p) for p in all_files if p.name in {"sample.json", "candidates.json"}]
    hidden_bad = []
    if names_bad:
        hidden_bad.append("sample/candidates files: " + ", ".join(names_bad))
    counts = {}
    for t in TASKS:
        slug = t["slug"]
        h = (out / slug / "index.html").read_text(encoding="utf-8")
        ids = re.findall(r'<section class="card(?:\s[^"]*)?" data-id="([^"]+)"', h)
        counts[slug] = len(ids)
        expected_cards = t["total"] + check_counts[slug]
        if len(ids) != expected_cards or len(set(ids)) != len(ids):
            hidden_bad.append(f"{slug}: {len(ids)} card ids, expected {expected_cards} unique")
        for marker in ("review_marks", "text_fix", "data-answer", "_gold.txt"):
            if marker in h:
                hidden_bad.append(f"{slug}: marker {marker}")
    t1 = (out / "small-v" / "index.html").read_text(encoding="utf-8")
    for bad in ("pipe_ftBminN", "BminN", "check_BminN", "_original.txt", "model reads"):
        if bad in t1:
            hidden_bad.append("small-v: " + bad)
    t4 = (out / "dictionary-spaces" / "index.html").read_text(encoding="utf-8")
    if not all(v in t4 for v in ('value="spaces"', 'value="letters"', 'value="marks"')):
        hidden_bad.append("dictionary-spaces: checkboxes")
    t5 = (out / "test-pages" / "index.html").read_text(encoding="utf-8")
    cards5 = re.findall(
        r'<section class="card page-card" data-id="([^"]+)">.*?<textarea[^>]*>(.*?)</textarea>',
        t5, flags=re.S,
    )
    draft_dir = ROOT / "data/test-locked/drafts"
    drafts_ok = len(cards5) == 20 and t5.count("<textarea") == 20
    for tid, body in cards5:
        dpath = draft_dir / f"{tid}_draft.txt"
        if not dpath.exists() or html_lib.unescape(body) != dpath.read_text(encoding="utf-8"):
            drafts_ok = False
            hidden_bad.append("test-pages: text differs from draft for " + tid)
    if not drafts_ok:
        hidden_bad.append("test-pages: draft text check")
    t5_img = out / "test-pages" / "img"
    src_img = ROOT / "data/test-locked/images"
    if all((src_img / f"T{i:02d}.png").exists() for i in range(1, 21)):
        for i in range(1, 21):
            a = src_img / f"T{i:02d}.png"
            b = t5_img / f"T{i:02d}.png"
            if not b.exists() or a.read_bytes() != b.read_bytes():
                hidden_bad.append("test-pages: page image copy " + a.name)
                break
    t6 = (out / "blog-language" / "index.html").read_text(encoding="utf-8")
    if re.search(r"(?i)\b(draft|score)\b", t6):
        hidden_bad.append("blog-language: hidden tag word")
    for p, t in text.items():
        if re.search(r'"draft"|"score"', t):
            hidden_bad.append(rel(p) + ": quoted hidden field")
    add(3, "No hidden answers, no sample.json or candidates.json", not hidden_bad,
        "cards: " + ", ".join(f"{k} {v}" for k, v in counts.items())
        + "; small-v hides model tag; blog-language hides tagger fields; test-pages texts equal drafts"
        if not hidden_bad else "; ".join(hidden_bad[:10]))

    # 4. File size and forbidden types
    total = sum(p.stat().st_size for p in all_files)
    largest = max(all_files, key=lambda p: p.stat().st_size) if all_files else out
    forbidden = {".pdf", ".wav", ".mp3", ".flac", ".m4a"}
    too_big = [rel(p) for p in all_files if p.stat().st_size > 5 * 1024 * 1024]
    banned = [rel(p) for p in all_files if p.suffix.lower() in forbidden]
    ok4 = not too_big and not banned and total < 50 * 1024 * 1024
    add(4, "No file over 5 MB, total under 50 MB, no PDF or audio", ok4,
        f"total {total / 1e6:.2f} MB; largest {rel(largest)} {largest.stat().st_size / 1e6:.2f} MB"
        + ("" if not too_big else "; over 5 MB: " + ", ".join(too_big))
        + ("" if not banned else "; banned: " + ", ".join(banned)))

    # 5. Pictures and task links exist, pictures are separate files with lazy loading
    img_bad = []
    link_bad = []
    img_count = 0
    for p, t in text.items():
        if p.suffix.lower() != ".html":
            continue
        tags = re.findall(r"<img\b[^>]*>", t, flags=re.I)
        wrapped = len(re.findall(r'<div class="pic-scroll[^"]*"[^>]*><img\b', t, flags=re.I))
        if len(tags) != wrapped:
            img_bad.append(rel(p) + ": picture outside pic-scroll")
        for tag in tags:
            img_count += 1
            m = re.search(r'src="([^"]+)"', tag)
            if not m:
                img_bad.append(rel(p) + ": img without src")
                continue
            src = m.group(1)
            if src.startswith("data:"):
                img_bad.append(rel(p) + ": data URI image")
                continue
            if 'loading="lazy"' not in tag:
                img_bad.append(rel(p) + ": img not lazy: " + src)
            if not (p.parent / src).resolve().is_file():
                img_bad.append(rel(p) + ": missing img " + src)
        for href in re.findall(r'<a\b[^>]*href="([^"]+)"', t, flags=re.I):
            if href.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            if not (p.parent / href).resolve().exists():
                link_bad.append(rel(p) + ": missing link " + href)
    kind_bad = []
    for slug in [t["slug"] for t in TASKS]:
        page_dir = out / slug
        if slug == "blog-language":
            bad = [p for p in page_dir.rglob("*") if p.is_file() and p.name != "index.html"]
            if bad:
                kind_bad.append(slug + ": extra files")
        elif slug == "test-pages":
            expected = {f"T{i:02d}.png" for i in range(1, 21)}
            extra = [p.name for p in (page_dir / "img").iterdir() if p.is_file() and p.name not in expected]
            missing = [n for n in expected if not (page_dir / "img" / n).exists()]
            if len(extra) != 1 or missing:
                kind_bad.append(f"{slug}: image files unexpected ({len(extra)} extra, {len(missing)} missing)")
    font_ok = (out / "fonts/NotoNastaliqUrdu.ttf").is_file() and (out / "fonts/OFL.txt").is_file()
    add(5, "Every picture exists and is lazy loaded; every relative link exists", not img_bad and not link_bad and not kind_bad and font_ok,
        f"{img_count} img tags, all wrapped in pic-scroll; font files present; {len(img_bad)} picture problems, {len(link_bad)} link problems"
        + ("" if not kind_bad else "; " + "; ".join(kind_bad))
        + ("" if not img_bad else "; " + "; ".join(img_bad[:6]))
        + ("" if not link_bad else "; " + "; ".join(link_bad[:6])))

    # 6. Task page notices
    notice_bad = []
    for t in TASKS:
        p = out / t["slug"] / "index.html"
        h = p.read_text(encoding="utf-8")
        for marker in ("Source:", '<h2 id="credits">Credits</h2>', "ask for removal", "comes off the site when the review is done"):
            if marker not in h:
                notice_bad.append(t["slug"] + ": " + marker)
    add(6, "Source line, credits, removal line and comes-off notice on task page", not notice_bad,
        "all six task pages present" if not notice_bad else "; ".join(notice_bad))

    # Browser result (checks 8 and 9); it also supplies the stored keys for check 7
    browser = run_browser_check(out)
    browser_ok = "error" not in browser

    # 7. Storage keys
    keys = [shell.PREFIX + t["store_key"] for t in TASKS]
    key_bad = []
    if len(set(keys)) != len(keys):
        key_bad.append("two tasks use the same key")
    if not all(k.startswith(shell.PREFIX) for k in keys):
        key_bad.append("configured key without prefix")
    direct_bad = []
    for p, t in text.items():
        for m in re.finditer(r"localStorage\.(?:getItem|setItem|removeItem)\(([^\n]{0,120})", t):
            if "PREFIX" not in m.group(1):
                direct_bad.append(rel(p) + ": " + m.group(0)[:80])
    if direct_bad:
        key_bad.extend(direct_bad[:6])
    runtime_keys = []
    if browser_ok:
        for ex in browser.get("exports", {}).values():
            runtime_keys.extend(ex.get("new_local_storage", []))
        if "filename" in browser:
            runtime_keys.append("gojri_review:name")
        runtime_keys = sorted(set(runtime_keys))
        expected = set(keys)
        missing_keys = sorted(expected - set(runtime_keys))
        if missing_keys:
            key_bad.append("missing runtime task keys: " + ", ".join(missing_keys))
        if not all(isinstance(k, str) and k.startswith(shell.PREFIX) for k in runtime_keys):
            key_bad.append("runtime keys not prefixed: " + repr([k for k in runtime_keys if not str(k).startswith(shell.PREFIX)]))
    else:
        key_bad.append("runtime key check unavailable")
    add(7, "All localStorage keys start gojri_review: and tasks use different keys", not key_bad,
        "configured: " + ", ".join(keys) + "; runtime: " + (", ".join(runtime_keys) if runtime_keys else "unavailable")
        + ("" if not key_bad else "; " + "; ".join(key_bad)))

    # 8. Export structure test
    exports = browser.get("exports", {}) if browser_ok else {}
    if browser_ok and exports:
        ok8 = all(ex.get("ok") for ex in exports.values())
        parts = []
        for slug, ex in exports.items():
            parts.append(
                f"{slug}: equal {ex.get('equal')}, keys {ex.get('same_keys')}, types {ex.get('same_types')}, "
                f"file {ex.get('new_filename')}, progress {ex.get('start_progress')}"
            )
            if not ex.get("ok"):
                parts.append("  details: " + json.dumps(ex, ensure_ascii=False)[:600])
        detail8 = "; ".join(parts) + ". Exports without check cards equal the old local export. intake.py is tested separately on these exports."
    else:
        ok8 = False
        detail8 = browser.get("error", "browser check failed")
    add(8, "Headless export test: structure without check cards equals the old local export for every task", ok8, detail8)

    # 9. Console errors and screenshots
    if browser_ok:
        co = browser.get("console", {})
        ok9 = bool(co.get("ok"))
        parts = []
        for c in co.get("checks", []):
            parts.append(
                f"{c['width']}px {c.get('scheme', '')}: console errors {len(c['errors'])}, "
                f"outside requests {len(c['outside_requests'])}, bad responses {len(c['bad_responses'])}, "
                f"font loaded on {sum(bool(v) for v in c['font_loaded'].values())}/{len(c['font_loaded'])} pages, "
                f"card counts {'correct' if c.get('card_counts_ok') else 'wrong'}"
            )
        detail9 = "; ".join(parts)
        if not ok9:
            detail9 += "; " + json.dumps(co.get("checks", []), ensure_ascii=False)[:1200]
    else:
        co = {}
        ok9 = False
        detail9 = browser.get("error", "browser check failed")
    add(9, "No console error at 390 px and 1280 px, light and dark; no outside requests", ok9, detail9)

    # 10. No em dash in any text file
    dash_bad = []
    for p, t in text.items():
        if "\u2014" in t:
            dash_bad.append(rel(p))
    add(10, "No em dash (U+2014) in site text", not dash_bad, "none" if not dash_bad else ", ".join(dash_bad))

    # Extra contract checks for the phase 1 fixes and phase 2 requirements.
    audits = {p: audit_html(t) for p, t in text.items() if p.suffix.lower() == ".html"}
    audit_bad = []
    for p, a in audits.items():
        if a.arabic_outside:
            audit_bad.append(rel(p) + ": Arabic outside bdi/RTL: " + repr(a.arabic_outside[:3]))
        if a.latin_in_ur:
            audit_bad.append(rel(p) + ": Latin in Urdu line: " + repr(a.latin_in_ur[:3]))
        if a.arabic_attrs:
            audit_bad.append(rel(p) + ": Arabic in attribute: " + repr(a.arabic_attrs[:3]))
    start_html = text[out / "index.html"]
    bdi = '<bdi dir="rtl" lang="ur">'
    bdi_naskh = '<bdi class="naskh" dir="rtl" lang="ar">'
    rule_expected = [
        ("Write the letters as the picture shows them.", "تصویر میں حروف جیسے لکھے ہیں، ویسے ہی لکھیں۔"),
        (
            "Spaces follow meaning. Put a space between two words even when the print joins them.",
            "لفظوں کے بیچ فاصلہ معنی کے مطابق رکھیں۔ اگر چھپائی میں دو لفظ جڑے ہوں، تب بھی ان کے بیچ فاصلہ دیں۔",
        ),
        (f"Put a space after {bdi}۔</bdi> and after {bdi}،</bdi>.", "۔ اور ، کے بعد ایک فاصلہ دیں۔"),
        (f"{bdi}ن</bdi> with a small v on top is written {bdi}ݩ</bdi>.", "جس ن کے اوپر چھوٹا وی ہو، اسے ݩ لکھیں۔"),
        (f"{bdi}ل</bdi> with a small v on top is written {bdi}ڵ</bdi>.", "جس ل کے اوپر چھوٹا وی ہو، اسے ڵ لکھیں۔"),
        (
            f"{bdi}ھ</bdi> (do-chashmi he) is a different letter from {bdi}ہ</bdi>. Keep the one the print shows.",
            "ھ (دو چشمی ہ) اور ہ الگ الگ حروف ہیں۔ جو چھپائی میں ہو، وہی رکھیں۔",
        ),
        (
            f"{bdi}ک</bdi> and {bdi_naskh}ك</bdi> (Arabic form) are the same letter. Either is fine. "
            f"Write {bdi}ہ</bdi> or {bdi}ھ</bdi> as the print shows. Do not use {bdi_naskh}ه</bdi> (Arabic form). "
            f"Inside a word it looks like {bdi}ھ</bdi>, so we cannot tell which one you mean.",
            'ک اور <span class="naskh" lang="ar" dir="rtl">ك</span> (عربی شکل) ایک ہی حرف ہیں۔ کوئی بھی لکھ سکتے ہیں۔ '
            'ہ یا ھ ویسے ہی لکھیں جیسے چھپائی میں ہے۔ عربی شکل والا <span class="naskh" lang="ar" dir="rtl">ه</span> استعمال نہ کریں۔ '
            'لفظ کے بیچ میں یہ ھ جیسا لگتا ہے، اس لیے پتہ نہیں چلتا کہ آپ کون سا حرف لکھنا چاہتے ہیں۔',
        ),
        ("Keep zer, zabar and pesh where the print shows them.", "زیر، زبر اور پیش وہیں رکھیں جہاں چھپائی میں ہوں۔"),
        (
            "If you cannot read a word, choose <b>Not sure</b>, or in task 5 write <code>[[...]]</code> around it.",
            'اگر کوئی لفظ نہ پڑھ سکیں تو <bdi dir="ltr">Not sure</bdi> چنیں، یا کام 5 میں اس لفظ کے گرد <bdi dir="ltr">[[...]]</bdi> لکھیں۔',
        ),
        (
            "Task 5 also: <code>[...]</code> for a picture or ornament. Page numbers and headers as printed.",
            'کام 5 میں یہ بھی: تصویر یا نقش و نگار کے لیے <bdi dir="ltr">[...]</bdi> لکھیں۔ صفحہ نمبر اور سرخیاں ویسے ہی لکھیں جیسے چھپی ہوں۔',
        ),
    ]
    rule_snips = [
        f'<li class="rule-row"><span class="rule-num">{i}.</span>'
        f'<div class="rule-en">{en}</div>'
        f'<div class="rule-ur ur" lang="ur" dir="rtl">{ur}</div></li>'
        for i, (en, ur) in enumerate(rule_expected, 1)
    ]
    rules_css_ok = (
        ".rule-row{display:grid;grid-template-columns:1.6rem minmax(0,1fr) minmax(0,1fr)" in start_html
        and "@media (max-width:899px){" in start_html
        and ".rule-row{grid-template-columns:1.6rem minmax(0,1fr);row-gap:2px}" in start_html
        and ".rule-ur{grid-column:2;text-align:right}" in start_html
        and '.naskh{font-family:"Noto Naskh Arabic", "Segoe UI", Tahoma, Arial, sans-serif;font-style:normal}' in start_html
        and 'bdi[dir="rtl"]:not(.naskh){font-family:var(--nastaliq)}' in start_html
        and start_html.count('class="naskh"') == 4
    )
    rules_ok = (
        all(s in start_html for s in rule_snips)
        and start_html.count('class="rule-row"') == 10
        and rules_css_ok
        and f'<p class="note">To type {bdi}ݩ</bdi> or {bdi}ڵ</bdi>, use the letter buttons above each text box. A tap puts the letter at the cursor.</p>' in start_html
    )
    title_bad = []
    type_bad = []
    if '<p class="ur ur-main" lang="ur" dir="rtl">گوجری اے آئی کی مدد کریں: گوجری متن چیک کریں</p>' not in start_html:
        title_bad.append("start hero Urdu line")
    if '<bdi dir="ltr">Save my work</bdi>' not in start_html:
        title_bad.append("start step 3 English button bdi")
    for t in TASKS:
        h = text[out / t["slug"] / "index.html"]
        if f'<p class="ur ur-title" lang="ur" dir="rtl">{shell.esc(t["title_ur"])}</p>' not in h:
            title_bad.append(t["slug"] + ": Urdu title")
        expected_type = f'<p class="type-help">To type {bdi}ݩ</bdi> or {bdi}ڵ</bdi>, use the letter buttons above each text box. A tap puts the letter at the cursor.</p>'
        if t["slug"] == "small-v":
            if expected_type in h:
                type_bad.append("small-v: To type line present")
        elif expected_type not in h:
            type_bad.append(t["slug"] + ": To type line")
    f1_ok = not audit_bad and rules_ok and not title_bad and not type_bad
    f1_detail = (
        "no Arabic outside bdi/RTL, no Latin in Urdu UI lines; 10 rules have exact English and Urdu lines, "
        "Arabic-form ك and ه use class naskh with Naskh face and (Arabic form)/(عربی شکل) words, rule 7 says do not use ه, "
        "row at 900 px and stacked below; To type line on every task page except small-v; Urdu titles clean, no OCR in task 2 title"
        if f1_ok else "; ".join(audit_bad[:4] + title_bad[:4] + type_bad[:4] + ([] if rules_ok else ["rules: exact bilingual lines/layout"]))
    )
    add("F1", "Fix 1 and 3: bdi around Arabic, Urdu lines, rules, To type lines", f1_ok, f1_detail)

    t2 = text[out / "ocr-rows" / "index.html"]
    gap_note = "A verse has two halves. The text box shows a wide gap between them. Do not delete the gap."
    example_note = "The reviewer saw that two words were joined, added a space and chose I fixed it."
    css_all = "\n".join(t for p, t in text.items() if p.suffix.lower() == ".html")
    gap_ok = gap_note in t2 and "Keep the TAB between verse halves" not in t2
    ex_ok = example_note in t2
    tab_css_ok = "tab-size:4" in css_all and "-moz-tab-size:4" in css_all
    tab_tasks = {}
    for t in TASKS:
        h = text[out / t["slug"] / "index.html"]
        area_texts = [html_lib.unescape(x) for x in re.findall(r"<textarea[^>]*>(.*?)</textarea>", h, flags=re.S)]
        tab_tasks[t["slug"]] = any("\t" in x for x in area_texts)
    gap_btn_ok = all(
        ('data-insert-tab="1"' in text[out / t["slug"] / "index.html"]) == tab_tasks[t["slug"]]
        for t in TASKS
    )
    gap_note_ok = all(
        (gap_note in text[out / t["slug"] / "index.html"]) == tab_tasks[t["slug"]]
        for t in TASKS
    )
    tab_browser = browser.get("tab", {}) if browser_ok else {}
    f2_ok = gap_ok and gap_note_ok and ex_ok and tab_css_ok and gap_btn_ok and bool(tab_browser.get("ok"))
    add("F2", "Fix 2 and 5: verse gap note, tab size and gap button, exact example note", f2_ok,
        f"gap note {gap_ok}; gap note only on tab tasks {gap_note_ok}; example note {ex_ok}; tab-size {tab_css_ok}; "
        f"gap button matches tab tasks {gap_btn_ok} ({', '.join(s for s, v in tab_tasks.items() if v) or 'none'}); "
        f"browser tab {tab_browser.get('ok')} (computed tab-size {tab_browser.get('tab_size')}, export exact {tab_browser.get('export_exact')})")

    ui = browser.get("ui", {}) if browser_ok else {}
    css_small_ok = "@media (max-width:599px)" in css_all and "min-height:56px" in css_all
    pics_all_ok = all(
        len(re.findall(r"<img\b", text[out / t["slug"] / "index.html"])) ==
        len(re.findall(r'<div class="pic-scroll[^"]*"[^>]*><img\b', text[out / t["slug"] / "index.html"]))
        for t in TASKS
    )
    f3_ok = bool(ui.get("small_picture_ok")) and bool(ui.get("zoom_ok")) and bool(ui.get("pinch_ok")) and css_small_ok and pics_all_ok
    add("F3", "Fix 4: full-screen zoom and small-screen picture height with lazy loading", f3_ok,
        f"small picture {ui.get('small_picture')}; zoom {ui.get('zoom')}; pinch allowed {ui.get('pinch_ok')}; "
        f"zoom screenshot {ui.get('zoom_screenshot')}")

    if browser_ok and exports:
        howto_ok = all(ex.get("howto_ok") for ex in exports.values())
        howto_bad = [slug for slug, ex in exports.items() if not ex.get("howto_ok")]
        load_ok = all(ex.get("load_ok") for ex in exports.values())
        load_bad = [slug for slug, ex in exports.items() if not ex.get("load_ok")]
    else:
        howto_ok = False
        howto_bad = ["browser check failed"]
        load_ok = False
        load_bad = ["browser check failed"]
    add("F4", "Fix 6: How to do this task opens on first visit and is closed after reload", howto_ok,
        "all six task pages; key gojri_review:howto_seen:<slug>" if howto_ok else "failed: " + ", ".join(howto_bad))
    add("F5", "Load my saved file works on every task page", load_ok,
        "all six task pages restore marks, text and progress" if load_ok else "failed: " + ", ".join(load_bad))
    fname = browser.get("filename", {}) if browser_ok else {}
    add("F6", "Download name uses slug, safe name (max 30, helper fallback) and date", bool(fname.get("ok")),
        f"safe name {fname.get('safe_name')}; custom file {fname.get('custom_filename')}; stored name {fname.get('stored_name')}")

    # Phase 2 review fix 2: plain words and title/credit wording.
    plain_bad = []
    forbidden = re.compile(r"(?i)(gold|ocr|draft|model|pipeline)")
    for p, t in text.items():
        if p.suffix.lower() != ".html":
            continue
        v = VisibleText()
        v.feed(t)
        visible = " ".join(v.parts)
        for m in forbidden.finditer(visible):
            plain_bad.append(rel(p) + ": " + repr(visible[max(0, m.start() - 25):m.end() + 25]))
    t1 = text[out / "small-v" / "index.html"]
    start_t1_ok = (
        '<a class="task-row-link" href="small-v/index.html">' in start_html
        and '<h3 class="task-row-title">Small v on <bdi dir="rtl" lang="ur">ن</bdi> and <bdi dir="rtl" lang="ur">ل</bdi></h3>' in start_html
    )
    title1_ok = 'Small v on <bdi dir="rtl" lang="ur">ن</bdi> and <bdi dir="rtl" lang="ur">ل</bdi></h1>' in t1
    our_text_ok = "Our text now:" not in t1 and "Gold word now:" not in t1
    f7_ok = not plain_bad and start_t1_ok and title1_ok and our_text_ok
    add("F7", "Phase 2 fix 2: plain words, task 1 title, old Our text line gone", f7_ok,
        "0 forbidden words in visible text; title markup; Our text now removed"
        if f7_ok else "; ".join(plain_bad[:6] + [f"start title {start_t1_ok}", f"task title {title1_ok}", f"our text {our_text_ok}"]))

    # Phase 2 review fix 4: task 5 split layout; Phase 2 review fix 1: word boxes.
    split_browser = browser.get("layout", {}) if browser_ok else {}
    f8_ok = bool(split_browser.get("ok"))
    add("F8", "Fix 4: task 5 split layout at 900 px and more, stacked below", f8_ok,
        f"desktop split {split_browser.get('desktop_ok')}; mobile stacked {split_browser.get('mobile_ok')}; "
        f"narrow stacked {split_browser.get('narrow_ok')}; sizes {split_browser.get('desktop', {}).get('pic')} / "
        f"{split_browser.get('desktop', {}).get('ta')}; screenshot {split_browser.get('screenshot')}")
    box_count = t1.count('data-focus="')
    t1_total = next(t["total"] for t in TASKS if t["slug"] == "small-v") + check_counts["small-v"]
    box_bad = []
    if box_count != t1_total or 'class="pic-scroll pic-fit"' in t1:
        box_bad.append(f"data-focus cards {box_count}, expected {t1_total}, fallback picture present")
    if not bool(ui.get("spotlight_ok")):
        box_bad.append("browser spotlight check failed")
    f9_ok = not box_bad
    add("F9", "Fix 1: task 1 word boxes and centering for the cards", f9_ok,
        f"{box_count} of {t1_total} cards have a word box and focus; browser spotlight {ui.get('spotlight_ok')}"
        if f9_ok else "; ".join(box_bad))

    phase3_bad = []
    for t in TASKS:
        h = text[out / t["slug"] / "index.html"]
        form_url = f"https://github.com/jaslam94/gojri-ai/issues/new?template=review-submission.yml&amp;task={t['slug']}"
        if form_url not in h or ">Open the send form</a>" not in h:
            phase3_bad.append(t["slug"] + ": send form link")
    f10_ok = not phase3_bad
    add("F10", "Phase 3: How to send links to the issue form with the task slug", f10_ok,
        "all six task pages link to review-submission.yml with task=<slug>" if f10_ok else "; ".join(phase3_bad))

    # Phase 4: title-page credits, full credits in Source and Credits, exact note, no generic lines.
    generic_lines = (
        "Prof. (Dr.) Rafique Anjum / Anjum Shanasi-linked publications where applicable",
        "Dr. Javaid Rahi (editor/compiler on many volumes in this set)",
        "Original author(s) and publisher as printed in the book; check the title page",
    )
    generic_bad = []
    for p, t in text.items():
        for g in generic_lines:
            if g in t:
                generic_bad.append(rel(p) + ": generic line")
    candidates = list(csv.DictReader(open(ROOT / "data/gold/candidates.csv", encoding="utf-8")))
    task5_pages = list(csv.DictReader(open(ROOT / "data/test-locked/pages.tsv", encoding="utf-8", newline=""), delimiter="\t"))
    t1_card_pids = {cid.split("|")[0] for cid in re.findall(r'<section class="card" data-id="([^"]+)"', t1)}
    t1_card_keys = [r["source_pdf"] for r in candidates if r["id"] in t1_card_pids]
    source_keys = {
        "small-v": t1_card_keys + ["anjumshanasi/Banjara.pdf"],
        "ocr-rows": ["anjumshanasi/Gojri-Afsana.pdf", "anjumshanasi/Zanbeel.pdf", "anjumshanasi/Banjara.pdf"],
        "kahawat-errors": ["anjumshanasi/Kahawat-Kosh.pdf"],
        "dictionary-spaces": ["anjumshanasi/Gojri-English-Dictionary.pdf", "anjumshanasi/Kahawat-Kosh.pdf"],
        "test-pages": [r["pdf"] for r in task5_pages] + ["anjumshanasi/Dil-Darya.pdf"],
        "blog-language": ["anjumshanasi/Banjara.pdf"],
    }
    credits_keys = {k: list(v) for k, v in source_keys.items()}
    credit_bad = []
    if generic_bad:
        credit_bad.extend(generic_bad[:6])
    credits_note = site_credits.CREDITS_NOTE
    source_link = '<a href="#credits">(full credits at the bottom of this page)</a>'
    for t in TASKS:
        slug = t["slug"]
        h = text[out / slug / "index.html"]
        src_m = re.search(r'<p class="source"><b>Source:</b> (.*?)</p>', h, flags=re.S)
        src_block = src_m.group(1) if src_m else ""
        credits_m = re.search(r'<h2 id="credits">Credits</h2>(.*?)</footer>', h, flags=re.S)
        credits_block = credits_m.group(1) if credits_m else ""
        ul_m = re.search(r"<ul>.*?</ul>\s*<p>" + re.escape(html_lib.escape(credits_note)) + r"</p>", credits_block, flags=re.S)
        if not ul_m:
            credit_bad.append(slug + ": credits note not under list")
        if source_link not in src_block:
            credit_bad.append(slug + ": credits link missing")
        for bad_label in ("Author:", "Poet:", "Compiler or editor:", "Translator:", "Publisher:", "Year:", "Urdu title:"):
            if bad_label in src_block:
                credit_bad.append(slug + ": full credit field in source line: " + bad_label)
        for key in dict.fromkeys(source_keys[slug]):
            title_html = site_credits.source_titles([key])
            if title_html not in src_block:
                credit_bad.append(slug + ": source title missing " + key)
        for key in dict.fromkeys(credits_keys[slug]):
            chtml = site_credits.credit_html(key)
            if chtml not in credits_block:
                credit_bad.append(slug + ": credits list missing " + key)
            if '<bdi dir="rtl" lang="ur">' not in chtml:
                credit_bad.append(slug + ": credit lacks bdi " + key)
    f11_ok = not credit_bad
    add("F11", "Phase 4: title-page credits, Source titles only, Credits full credits, credits note, no generic lines",
        f11_ok,
        "all six task pages have title-only Source lines with link, full credits in Credits, exact note under list, 0 generic lines"
        if f11_ok else "; ".join(credit_bad[:10]))

    # Redesign: green band design, contents start page, bilingual rules, palette.
    design_bad = []
    style_text = "\n".join(re.findall(r"<style>(.*?)</style>", css_all, flags=re.S))
    for old in ("#fbfaf6", "Palatino", "Iowan Old Style", "#8a1c1c", "#e08a7a", "border-bottom:1px dotted"):
        if old in style_text:
            design_bad.append("old style value " + old)
    for token in ("ok-bg", ".progress-bar", ".tag{"):
        if token in style_text:
            design_bad.append("old style token " + token)
    for need in (
        "--page:#eef2f0", "--paper:#ffffff", "--ink:#16201c", "--muted:#56635d", "--rule:#d5ddd9", "--rule-strong:#b9c5bf",
        "--accent:#0e5a43", "--accent-strong:#0a4635", "--accent-soft:#e3f1ea", "--on-accent:#ffffff",
        "--hi:#fff1c7", "--hi-line:#d99a00", "--band:#0e4a39", "--on-band:#ffffff", "--on-band-muted:#bfe0d2",
        "--bar:#ffffff", "--focus:#d99a00",
        "--page:#0d1311", "--paper:#151d1a", "--ink:#e6ece9", "--muted:#a3b2ab", "--rule:#28342f", "--rule-strong:#3a4a43",
        "--accent:#5cc79f", "--accent-strong:#7ad6b2", "--accent-soft:#16302a", "--on-accent:#06140f",
        "--hi:#3a3010", "--hi-line:#e5b53a", "--band:#0b2a21", "--on-band-muted:#a9cfc0",
        "--bar:#151d1a", "--focus:#e5b53a",
        '--sans:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;',
        "--serif:var(--sans);", "--radius:10px;",
        '--nastaliq:"Noto Nastaliq Urdu", serif;',
        '.naskh{font-family:"Noto Naskh Arabic", "Segoe UI", Tahoma, Arial, sans-serif;font-style:normal}',
        "outline:3px solid var(--focus)", "min-height:44px",
        ".task-row-leader{display:none}",
        ".card.done{border-color:var(--accent);box-shadow:inset 4px 0 0 var(--accent)}",
        ".pic-scroll{margin:12px 0 0;background:#fff;border:1px solid var(--rule);border-radius:8px",
    ):
        if need not in style_text:
            design_bad.append("missing style " + need)
    if start_html.count('class="task-row-link"') != len(TASKS):
        design_bad.append("start row links")
    if start_html.count('<article class="task-card"') != len(TASKS):
        design_bad.append("start task cards")
    if start_html.count('class="progress-bar"') or start_html.count('class="tag"'):
        design_bad.append("start page has progress bar or tag")
    if len(re.findall(r'<span class="progress-text">on this device: 0 of \d+ done</span>', start_html)) != len(TASKS):
        design_bad.append("start progress text format")
    if 'About this project:</b> <a href="' + shell.REPO_URL + '#about-this-project">' not in start_html:
        design_bad.append("footer README link")
    if "AI does much of the work" in start_html or "not for commercial use" in start_html:
        design_bad.append("long footer notice still present")
    if 'class="btn primary"' in start_html:
        design_bad.append("start page has filled primary button")
    for t in TASKS:
        h = text[out / t["slug"] / "index.html"]
        expected_labels = t["total"] + check_counts[t["slug"]]
        if h.count('class="card-count"') != expected_labels or h.count('class="card-margin"') != expected_labels:
            design_bad.append(t["slug"] + ": margin labels")
        if h.count('class="btn primary"') != 1 or 'id="saveBtn" class="btn primary">Save my work' not in h:
            design_bad.append(t["slug"] + ": only Save my work is filled")
    red = browser.get("redesign", {}) if browser_ok else {}
    if not red.get("ok"):
        design_bad.append("browser redesign check failed")
    f12_ok = not design_bad
    add(
        "F12",
        "Redesign: green band design, contents start page, bilingual rules, palette and targets",
        f12_ok,
        "green band and accent palette light and dark, sans and Nastaliq stacks, rounded paper cards, no leader dots, "
        "6 contents rows with whole-row links and no progress bars, margin labels, white bottom bar; "
        f"rules row at 1280 and stacked at 900/390 {red.get('desk_ok')}/{red.get('stacked_ok')}; "
        f"Arabic forms Naskh distinct {red.get('naskh_ok')}; "
        f"start rows {red.get('start_ok')}; start mobile stacked below 600 {red.get('start_mobile_ok')}; "
        f"start row layout from 600 {red.get('start_wide_ok')}; 44 px targets {red.get('targets_ok')}; "
        f"choice buttons one row {red.get('buttons_ok')}; done mark in margin {red.get('done_ok')}; "
        f"palette/fonts {red.get('palette_ok')}"
        if f12_ok else "; ".join(design_bad[:10]),
    )

    # Phase 7: check cards and their answer leak checks.
    check_bad = []
    task_ids_by_slug = {t["slug"]: set(task_specs.get_spec(t["slug"])["ids"]) for t in TASKS}
    for t in TASKS:
        slug = t["slug"]
        records = check_data.get(slug, [])
        expected = max(3, (t["total"] + 9) // 10) if slug != "test-pages" else 0
        if expected != check_cards.EXPECTED_COUNTS[slug] or len(records) != expected:
            check_bad.append(f"{slug}: {len(records)} check cards, expected {expected}")
        ids = [r["id"] for r in records]
        if len(set(ids)) != len(ids):
            check_bad.append(slug + ": duplicate check id")
        overlap = sorted(set(ids) & task_ids_by_slug[slug])
        if overlap:
            check_bad.append(slug + ": check id equals task id: " + overlap[0])
        example = check_cards.EXAMPLE_KEYS.get(slug)
        if example and example in ids:
            check_bad.append(slug + ": check id equals worked example: " + example)
        page_html = text[out / slug / "index.html"]
        for cid in ids:
            if page_html.count(f'data-id="{html_lib.escape(cid, quote=True)}"') != 1:
                check_bad.append(f"{slug}: check card id count wrong on page: {cid}")
        # Answer text from sources must not appear on the site where it differs from the shown text.
        answer_text = None
        for rec in records:
            ans = rec["answer"]
            if isinstance(ans, dict) and isinstance(ans.get("text"), str):
                answer_text = ans["text"]
            elif slug == "dictionary-spaces" and isinstance(ans, str):
                answer_text = ans
            else:
                answer_text = None
            if answer_text is not None and answer_text != rec.get("shown"):
                for p, body in text.items():
                    if answer_text in body or answer_text in html_lib.unescape(body):
                        check_bad.append(f"{slug} {rec['id']}: answer text in {rel(p)}")
            # Every check card book is in the Source line and Credits section.
            if slug == "small-v":
                pdf = "anjumshanasi/Gojri-Ghazal.pdf"
            elif slug in ("ocr-rows", "blog-language"):
                book = rec["id"].split("|")[0]
                pdf = {"Banjara": "anjumshanasi/Banjara.pdf",
                       "Dil-Darya": "anjumshanasi/Dil-Darya.pdf"}.get(book)
            elif slug in ("kahawat-errors", "dictionary-spaces"):
                pdf = "anjumshanasi/Kahawat-Kosh.pdf"
            else:
                pdf = None
            if pdf is not None:
                if site_credits.credit_html(pdf) not in page_html:
                    check_bad.append(f"{slug}: check card book credit missing: {pdf}")
                if site_credits.source_titles([pdf]) not in page_html:
                    check_bad.append(f"{slug}: check card book source missing: {pdf}")
    split = json.loads((ROOT / "data/reviews/kahawat-spacing/split_20261123.json").read_text(encoding="utf-8"))
    dev_ids = {str(x) for x in split["dev"]}
    locked_ids = {str(x) for x in split["test"]}
    for rec in check_data.get("dictionary-spaces", []):
        if rec["id"] not in dev_ids or rec["id"] in locked_ids:
            check_bad.append("dictionary-spaces: check card not in dev half: " + rec["id"])
    answer_bad = []
    for p, t in text.items():
        if "check_cards.json" in t:
            answer_bad.append(rel(p) + ": check_cards.json name")
        if re.search(r"check\s+card", t, flags=re.I):
            answer_bad.append(rel(p) + ": words check card")
    for p in all_files:
        if p.name == "check_cards.json":
            answer_bad.append(rel(p) + ": check_cards.json file")
    check_bad.extend(answer_bad)
    f13_ok = not check_bad
    add(
        "F13",
        "Phase 7: check card counts, ids, source books, dev-only, no answers or check_cards.json on site",
        f13_ok,
        "counts: " + ", ".join(f"{slug} {len(check_data.get(slug, []))}" for slug in check_cards.SLUGS)
        + "; all check ids differ from task ids and worked examples; no answer text on site where it differs from shown; "
        "no check_cards.json and no words check card on site; dictionary-spaces dev only; check card books in Source and Credits"
        if f13_ok else "; ".join(check_bad[:12]),
    )

    ccheck = browser.get("check_card_check", {}) if browser_ok else {}
    f14_ok = bool(ccheck.get("ok"))
    add(
        "F14",
        "Phase 7 browser: marked check card in export, intake split and score, 2 MB load refusal",
        f14_ok,
        f"{ccheck.get('task')} check card {ccheck.get('card_id')}: export {ccheck.get('export_ok')}; "
        f"intake split {ccheck.get('split_ok')} (return {ccheck.get('intake_returncode')}); "
        f"check answered {ccheck.get('check_answered')}, right {ccheck.get('check_right')}; "
        f"load refusal: {ccheck.get('big_load_message')!r}"
        if f14_ok else json.dumps(ccheck, ensure_ascii=False)[:1000],
    )

    # Small-v card: no Our text now, and the choice buttons hold both word forms.
    small_bad = []
    t1_page = text[out / "small-v" / "index.html"]
    if "Our text now" in t1_page:
        small_bad.append("Our text now still present")
    for mark_text in re.findall(r"<mark>(.*?)</mark>", t1_page, flags=re.S):
        if "\u0769" in mark_text or "\u0768" in mark_text or "ڵ" in mark_text:
            small_bad.append("mark holds small v: " + html_lib.unescape(mark_text)[:40])
    t1_cards = re.findall(
        r'(<section class="card[^"]*" data-id="([^"]+)">.*?</section>)', t1_page, flags=re.S
    )
    if len(t1_cards) != 44 + check_counts["small-v"]:
        small_bad.append(f"small-v card count {len(t1_cards)}")
    for full, cid in t1_cards:
        ta = re.search(r"<textarea[^>]*>(.*?)</textarea>", full, flags=re.S)
        if not ta:
            small_bad.append("missing textarea: " + cid)
            continue
        with_v = html_lib.unescape(ta.group(1))
        without_v = with_v.replace("\u0769", "ن").replace("\u0768", "ن").replace("ڵ", "ل")
        def button_parts(mark):
            b = re.search(r'<button[^>]*data-m="' + mark + r'"[^>]*>(.*?)</button>', full, flags=re.S)
            if not b:
                return None, ""
            w = re.search(r'<span class="sv-word[^"]*"[^>]*>(.*?)</span>', b.group(1), flags=re.S)
            return (html_lib.unescape(w.group(1)) if w else None), html_lib.unescape(b.group(1))
        yes_word, yes_text = button_parts("yes")
        no_word, no_text = button_parts("no")
        _, unsure_text = button_parts("unsure")
        if yes_word != with_v:
            small_bad.append(f"yes word differs from with-v word: {cid}")
        if no_word != without_v:
            small_bad.append(f"no word differs from without-v word: {cid}")
        if "With v" not in yes_text or "No v" not in no_text or "Not sure" not in unsure_text:
            small_bad.append("button label missing: " + cid)
    add(
        "F15",
        "Small-v card: no Our text now; choice buttons hold the without-v and with-v words",
        not small_bad,
        f"{len(t1_cards)} cards: no Our text now, no small v in mark, yes/no buttons hold the with-v/without-v words"
        if not small_bad else "; ".join(small_bad[:8]),
    )

    # Phase 7 follow-up: check cards and task cards use the same attributes and classes.
    parity_bad = []
    for t in TASKS:
        slug = t["slug"]
        records = check_data.get(slug, [])
        if not records:
            continue
        check_ids = {r["id"] for r in records}
        h = text[out / slug / "index.html"]
        cards = re.findall(
            r'(<section class="card[^"]*" data-id="([^"]+)">.*?</section>)', h, flags=re.S
        )
        task_shapes, check_shapes = [], []
        for full, cid in cards:
            shape = CardShape()
            shape.feed(full)
            shape.close()
            (check_shapes if cid in check_ids else task_shapes).append(shape)
        if not task_shapes or not check_shapes:
            parity_bad.append(slug + ": missing task or check card")
            continue
        for label, field in (("attributes", "attr_names"), ("classes", "classes"),
                             ("tag attributes", "tag_attrs"), ("tags", "tags")):
            task_set = set().union(*(getattr(s, field) for s in task_shapes))
            check_set = set().union(*(getattr(s, field) for s in check_shapes))
            if task_set != check_set:
                parity_bad.append(
                    f"{slug} {label}: only task {sorted(task_set - check_set)}, only check {sorted(check_set - task_set)}"
                )
    add(
        "F16",
        "Check cards and task cards have the same HTML attributes and classes for every task",
        not parity_bad,
        "small-v, ocr-rows, kahawat-errors, dictionary-spaces, blog-language: attribute names, tag attributes, tags and classes equal"
        if not parity_bad else "; ".join(parity_bad[:8]),
    )

    # Noon with small v: U+0769 in project data, site pages, check cards and exports; no U+0768 remains.
    noon_bad = []
    for p, body in text.items():
        if "\u0768" in body:
            noon_bad.append(rel(p) + ": holds U+0768")
    check_json_text = (HERE / "check_cards.json").read_text(encoding="utf-8")
    if "\u0768" in check_json_text:
        noon_bad.append("check_cards.json holds U+0768")
    if "\u0768" in json.dumps(check_data, ensure_ascii=False):
        noon_bad.append("check card records hold U+0768")
    if "\u0769" not in t1_page:
        noon_bad.append("small-v page holds no U+0769")
    if not browser_ok:
        noon_bad.append("browser export check unavailable")
    else:
        export_data = browser.get("exports", {})
        if not export_data:
            noon_bad.append("no exports recorded")
        for slug, ex in export_data.items():
            if not ex.get("no_legacy_noon"):
                noon_bad.append(f"{slug}: export holds U+0768")
        ccheck = browser.get("check_card_check", {})
        if not ccheck.get("no_legacy_noon"):
            noon_bad.append("check card export holds U+0768")
        if not browser.get("small_v_card", {}).get("no_legacy_noon"):
            noon_bad.append("small-v card browser export holds U+0768")
    small_v_card = browser.get("small_v_card", {}) if browser_ok else {}
    if browser_ok and not small_v_card.get("ok"):
        noon_bad.append("small-v card browser test failed")
    add(
        "F17",
        "Noon-v: no U+0768 in any site page, check card or export; small-v browser test passes",
        not noon_bad,
        "0 site text files, check_cards.json and check card records hold U+0768; all six exports, one check card "
        "export and the small-v card export hold no U+0768; small-v card test at 390/1280 equals old export and passes intake"
        if not noon_bad else "; ".join(noon_bad[:8]),
    )
    overflow = browser.get("overflow", {}) if browser_ok else {}
    add(
        "F18",
        "No page scrolls sideways at 320, 360, 390, 768 and 1280 px, light and dark, with real scroll bars",
        bool(overflow.get("ok")),
        "7 pages x 5 widths x 2 schemes: page width equals window width, no element past the edge"
        if overflow.get("ok") else json.dumps(overflow.get("bad", [])[:6], ensure_ascii=False),
    )

    stats = {
        "total_bytes": total,
        "total_mb": round(total / 1e6, 2),
        "largest": rel(largest),
        "largest_bytes": largest.stat().st_size,
        "files": len(all_files),
        "text_files": len(files),
        "browser": {
            "exports": exports if browser_ok else browser,
            "console": co if browser_ok else {},
            "tab": tab_browser,
            "ui": ui,
            "filename": fname,
            "layout": split_browser,
            "redesign": red,
        },
    }
    return checks, stats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args()
    out = build(Path(a.out))
    checks, stats = run_checks(out)
    print("site:", rel(out))
    print("size:", f"{stats['total_mb']:.2f} MB", "largest:", stats["largest"], f"{stats['largest_bytes'] / 1e6:.2f} MB", "files:", stats["files"])
    for c in checks:
        print(f"{str(c['id']):>2s} {c['status'].upper():4s} {c['name']}: {c['detail']}")
    shots = list(stats["browser"].get("console", {}).get("screenshots", []))
    zoom_shot = stats["browser"].get("ui", {}).get("zoom_screenshot")
    if zoom_shot and zoom_shot not in shots:
        shots.append(zoom_shot)
    layout_shot = stats["browser"].get("layout", {}).get("screenshot")
    if layout_shot and layout_shot not in shots:
        shots.append(layout_shot)
    print("screenshots:", "; ".join(shots))
    return 0 if all(c["status"] == "pass" for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
