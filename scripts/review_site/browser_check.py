"""Headless browser checks for the review site (plan section 7, checks 8 and 9).

Starts local HTTP servers on 127.0.0.1 for the repository old pages and the built site.
For each task it clicks three cards in a fixed way on the old local page and on the
site page, downloads both files, compares their JSON structure and values, checks the
download name, stored keys, first-visit help box behaviour, and the load-file round trip.
It also checks the tab key, download names, picture zoom and small-screen picture height,
console errors and outside requests at 390 px and 1280 px, and saves screenshots.
The overflow check runs with real scroll bars at 320 to 1280 px: no page may scroll sideways.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL_PKGS = ROOT / "local/review-test/site-packages"
if LOCAL_PKGS.exists():
    sys.path.insert(0, str(LOCAL_PKGS))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from playwright.sync_api import sync_playwright  # noqa: E402
from review_site import check_cards, shell  # noqa: E402
from review_site.config import TASKS  # noqa: E402

TASK_BY_SLUG = {t["slug"]: t for t in TASKS}
NOON_OLD = "\u0768"
NOON_V = "\u0769"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        pass


class LocalServer:
    def __init__(self, directory: Path):
        self.directory = directory
        handler = functools.partial(QuietHandler, directory=str(directory))
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def chrome_path() -> Path:
    for p in (
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    ):
        if p.exists():
            return p
    raise FileNotFoundError("Chrome or Edge executable not found")


def expected_done(slug: str) -> int:
    return 2 if slug == "test-pages" else 3


def contains_char(obj, ch: str) -> bool:
    if isinstance(obj, str):
        return ch in obj
    if isinstance(obj, dict):
        return any(contains_char(k, ch) or contains_char(v, ch) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return any(contains_char(v, ch) for v in obj)
    return False


def run_small_v_card_check(browser, old_base: str, site_base: str, work: Path) -> dict:
    slug = "small-v"
    task = TASK_BY_SLUG[slug]
    old_rel = task["old_page"].resolve().relative_to(ROOT).as_posix()
    old_url = old_base + "/" + urllib.parse.quote(old_rel, safe="/")
    out_dir = work / "small-v-card"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    results = []
    errors = []
    for width, height, scheme in ((390, 844, "light"), (390, 844, "dark"), (1280, 900, "light"), (1280, 900, "dark")):
        errors_w = []
        old_ctx = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme, accept_downloads=True)
        old_page = old_ctx.new_page()
        old_page.on("pageerror", lambda err, ew=errors_w: ew.append("old: " + str(err)))
        old_page.goto(old_url, wait_until="load")
        old_page.wait_for_selector(".card")
        old_ids = [old_page.locator(".card").nth(i).get_attribute("data-id") for i in range(3)]
        old_page.locator(f'.card[data-id="{old_ids[0]}"] button[data-m="yes"]').click()
        old_page.locator(f'.card[data-id="{old_ids[1]}"] textarea').fill("لفظ " + NOON_V)
        old_page.locator(f'.card[data-id="{old_ids[1]}"] button[data-m="no"]').click()
        old_page.locator(f'.card[data-id="{old_ids[2]}"] button[data-m="unsure"]').click()
        with old_page.expect_download() as di:
            old_page.click("#dl")
        old_path = out_dir / f"old-{width}-{scheme}.json"
        di.value.save_as(str(old_path))
        old_obj = json.loads(old_path.read_text(encoding="utf-8"))
        old_ctx.close()

        site_ctx = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme, accept_downloads=True)
        page = site_ctx.new_page()
        page.on("pageerror", lambda err, ew=errors_w: ew.append("site: " + str(err)))
        page.goto(site_base + "/small-v/index.html", wait_until="networkidle")
        page.wait_for_selector(".card")
        c0 = page.locator(f'.card[data-id="{old_ids[0]}"]')
        c1 = page.locator(f'.card[data-id="{old_ids[1]}"]')
        c2 = page.locator(f'.card[data-id="{old_ids[2]}"]')
        initial_hidden = [
            bool(c0.locator(".sv-edit").evaluate("el => el.hidden")),
            bool(c1.locator(".sv-edit").evaluate("el => el.hidden")),
            bool(c2.locator(".sv-edit").evaluate("el => el.hidden")),
        ]
        choice_metrics = c0.locator(".sv-choices").evaluate(
            """wrap => {
                const rows = Array.from(wrap.querySelectorAll('.sv-choice')).map(function (b) {
                    const r = b.getBoundingClientRect();
                    const word = b.querySelector('.sv-word');
                    const label = b.querySelector('.sv-label');
                    const ur = b.querySelector('.sv-label-ur');
                    return {
                        top: Math.round(r.top), left: Math.round(r.left), w: r.width, h: r.height,
                        wordFont: word ? parseFloat(getComputedStyle(word).fontSize) : 0,
                        wordFamily: word ? getComputedStyle(word).fontFamily : '',
                        labelFont: label ? parseFloat(getComputedStyle(label).fontSize) : 0,
                        labelUrFont: ur ? parseFloat(getComputedStyle(ur).fontSize) : 0,
                        label: label ? label.textContent.trim() : '',
                        labelUr: ur ? ur.textContent.trim() : ''
                    };
                });
                return {wrapW: wrap.getBoundingClientRect().width, buttons: rows};
            }"""
        )
        buttons = choice_metrics["buttons"]
        choice_layout = [
            {"top": b["top"], "left": b["left"], "w": round(b["w"], 1), "h": round(b["h"], 1)}
            for b in buttons
        ]
        expected_labels = [("With v", "وی کے ساتھ"), ("No v", "وی کے بغیر"), ("Not sure", "پتہ نہیں")]
        labels_ok = (
            [(b["label"], b["labelUr"]) for b in buttons] == expected_labels
            and all(b["labelFont"] >= 15 and b["labelUrFont"] >= 15 for b in buttons)
        )
        fonts_ok = all(
            abs(b["wordFont"] - 34) <= 0.6 and "Noto Nastaliq Urdu" in b["wordFamily"]
            for b in buttons if b["label"] in ("With v", "No v")
        )
        if width < 600:
            layout_ok = (
                len(buttons) == 3
                and all(b["h"] >= 44 and abs(b["w"] - choice_metrics["wrapW"]) <= 2 for b in buttons)
                and len({b["top"] for b in buttons}) == 3
            )
        else:
            layout_ok = (
                len(buttons) == 3
                and all(b["h"] >= 44 and b["w"] >= 140 for b in buttons)
                and len({b["top"] for b in buttons}) == 1
            )
        link_metrics = c0.locator(".sv-edit-toggle").evaluate(
            """b => {
                const r = b.getBoundingClientRect();
                const cs = getComputedStyle(b);
                const card = b.closest('.card').getBoundingClientRect();
                const en = b.querySelector('.sv-toggle-en');
                const ur = b.querySelector('.ur');
                const er = en.getBoundingClientRect();
                const urr = ur.getBoundingClientRect();
                const muted = getComputedStyle(b.closest('.card').querySelector('.sv-question .ur')).color;
                return {
                    w: r.width, h: r.height, cardW: card.width, scrollW: b.scrollWidth, clientW: b.clientWidth,
                    border: parseFloat(cs.borderTopWidth) + parseFloat(cs.borderRightWidth) + parseFloat(cs.borderBottomWidth) + parseFloat(cs.borderLeftWidth),
                    bg: cs.backgroundColor, color: cs.color, muted: muted,
                    enDeco: getComputedStyle(en).textDecorationLine, urDeco: getComputedStyle(ur).textDecorationLine,
                    enText: en.textContent.trim(), urText: ur.textContent.trim(),
                    whiteSpace: getComputedStyle(en).whiteSpace + ' ' + getComputedStyle(ur).whiteSpace,
                    sameLine: Math.abs(((er.top + er.bottom) / 2) - ((urr.top + urr.bottom) / 2)) <= Math.max(er.height, urr.height) / 2,
                    enBeforeUr: er.right <= urr.left + 1
                };
            }"""
        )
        hint_metrics = page.locator(".task-head .lead").evaluate(
            """lead => {
                const ur = lead.querySelector('.sv-lead-ur');
                return {
                    en: lead.childNodes[0].textContent.trim(),
                    ur: ur ? ur.textContent.trim() : ''
                };
            }"""
        )
        hint_ok = (
            hint_metrics["en"] == "Tap the word as the picture shows it. To type a different word, tap 'The word is different?'"
            and hint_metrics["ur"] == "لفظ کو تصویر کے مطابق دبائیں۔ مختلف لفظ لکھنے کے لیے ”لفظ مختلف ہے؟“ دبائیں۔"
        )
        link_ok = (
            link_metrics["h"] >= 44
            and link_metrics["border"] == 0
            and link_metrics["bg"] == "rgba(0, 0, 0, 0)"
            and link_metrics["color"] == link_metrics["muted"]
            and "underline" in link_metrics["enDeco"]
            and "underline" in link_metrics["urDeco"]
            and link_metrics["enText"] == "The word is different? Type it"
            and link_metrics["urText"] == "لفظ مختلف ہے؟ لکھیں"
            and link_metrics["whiteSpace"] == "nowrap nowrap"
            and link_metrics["sameLine"]
            and link_metrics["enBeforeUr"]
            and link_metrics["w"] < link_metrics["cardW"] - 10
            and link_metrics["scrollW"] <= link_metrics["clientW"]
        )
        yes_word = c1.locator('.sv-choice[data-m="yes"] .sv-word').inner_text()
        initial_prefill = c1.locator("textarea").evaluate("el => el.value")
        c0.locator('button[data-m="yes"]').click()
        c1.locator(".sv-edit-toggle").click()
        page.wait_for_function(
            "(sel) => { const c = document.querySelector(sel); const e = c && c.querySelector('.sv-edit'); return e && !e.hidden; }",
            arg=f'.card[data-id="{old_ids[1]}"]',
        )
        c1.locator("textarea").fill("لفظ " + NOON_V)
        c1.locator('button[data-m="no"]').click()
        c2.locator('button[data-m="unsure"]').click()
        with page.expect_download() as di:
            page.click("#saveBtn")
        site_path = out_dir / f"site-{width}-{scheme}.json"
        di.value.save_as(str(site_path))
        site_raw = site_path.read_text(encoding="utf-8")
        site_obj = json.loads(site_raw)
        equal = old_obj == site_obj
        no_legacy_noon = NOON_OLD not in site_raw and not contains_char(site_obj, NOON_OLD) and NOON_V in site_raw
        toggle_ok = all(initial_hidden) and yes_word == initial_prefill and c1.locator("textarea").is_visible()
        contrib = out_dir / f"contrib-{width}-{scheme}"
        cp = subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "scripts/review_site/intake.py"),
             str(site_path), "--task", slug, "--name", f"card{width}{scheme}", "--contrib-dir", str(contrib)],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        intake_ok = cp.returncode == 0
        site_ctx.close()

        load_ctx = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme, accept_downloads=True)
        load_page = load_ctx.new_page()
        load_page.on("pageerror", lambda err, ew=errors_w: ew.append("load: " + str(err)))
        load_page.goto(site_base + "/small-v/index.html", wait_until="networkidle")
        load_page.wait_for_selector(".card")
        load_page.set_input_files("#loadFile", str(site_path))
        load_page.wait_for_function(
            "() => { const m = document.getElementById('loadMsg'); return m && !m.hidden && m.textContent.length > 0; }"
        )
        lc1 = load_page.locator(f'.card[data-id="{old_ids[1]}"]')
        lc0 = load_page.locator(f'.card[data-id="{old_ids[0]}"]')
        reopen_ok = (
            not bool(lc1.locator(".sv-edit").evaluate("el => el.hidden"))
            and lc1.locator("textarea").evaluate("el => el.value") == "لفظ " + NOON_V
            and bool(lc0.locator(".sv-edit").evaluate("el => el.hidden"))
        )
        load_ctx.close()
        ok = (
            equal and no_legacy_noon and toggle_ok and layout_ok and labels_ok and fonts_ok
            and link_ok and hint_ok and intake_ok and reopen_ok and not errors_w
        )
        results.append({
            "width": width,
            "scheme": scheme,
            "ok": ok,
            "equal": equal,
            "no_legacy_noon": no_legacy_noon,
            "toggle_ok": toggle_ok,
            "layout_ok": layout_ok,
            "labels_ok": labels_ok,
            "fonts_ok": fonts_ok,
            "link_ok": link_ok,
            "hint_ok": hint_ok,
            "intake_ok": intake_ok,
            "intake_returncode": cp.returncode,
            "reopen_ok": reopen_ok,
            "choice_layout": choice_layout,
            "choice_metrics": choice_metrics,
            "link_metrics": link_metrics,
            "hint_metrics": hint_metrics,
            "errors": errors_w,
        })
        errors.extend(errors_w)
    return {
        "ok": all(r["ok"] for r in results) and not errors,
        "no_legacy_noon": all(r["no_legacy_noon"] for r in results),
        "widths": results,
        "errors": errors,
    }


def click_three_cards(page, slug: str, new_page: bool, ids=None):
    if ids is None:
        all_cards = page.locator(".card")
        ids = [all_cards.nth(i).get_attribute("data-id") for i in range(3)]
    cards = [page.locator(f'.card[data-id="{cid}"]') for cid in ids]
    if slug == "small-v":
        cards[0].locator('button[data-m="yes"]').click()
        c1 = cards[1]
        if new_page and c1.locator(".sv-edit-toggle").count():
            c1.locator(".sv-edit-toggle").click()
        ta = c1.locator("textarea")
        original = ta.input_value()
        ta.fill(original + " ز")
        c1.locator('button[data-m="no"]').click()
        cards[2].locator('button[data-m="unsure"]').click()
    elif slug == "ocr-rows":
        cards[0].locator('button[data-m="ok"]').click()
        c1 = cards[1]
        ta = c1.locator("textarea")
        original = ta.input_value()
        ta.fill(original + " ز")
        c1.locator('input[type="checkbox"][value="crop"]').check()
        c1.locator('button[data-m="wrong"]').click()
        cards[2].locator('button[data-m="unsure"]').click()
    elif slug == "kahawat-errors":
        cards[0].locator('button[data-m="ok"]').click()
        c1 = cards[1]
        ta = c1.locator("textarea")
        original = ta.input_value()
        ta.fill(original + " ز")
        c1.locator('button[data-m="wrong"]').click()
        cards[2].locator('button[data-m="unsure"]').click()
    elif slug == "dictionary-spaces":
        cards[0].locator('button[data-m="ok"]').click()
        c1 = cards[1]
        ta = c1.locator("textarea")
        original = ta.input_value()
        ta.fill(original + " ز")
        c1.locator('input[type="checkbox"][value="spaces"]').check()
        c1.locator('button[data-m="wrong"]').click()
        cards[2].locator('button[data-m="unsure"]').click()
    elif slug == "test-pages":
        done_btn = "button[data-done]" if new_page else "button"
        cards[0].locator(done_btn).click()
        c1 = cards[1]
        ta1 = c1.locator("textarea")
        ta1.fill(ta1.input_value() + " ز")
        c1.locator(done_btn).click()
        c2 = cards[2]
        ta2 = c2.locator("textarea")
        ta2.fill(ta2.input_value() + " ز")
    elif slug == "blog-language":
        cards[0].locator('button[data-m="gju"]').click()
        cards[1].locator('button[data-m="urd"]').click()
        cards[2].locator('button[data-m="same"]').click()
    else:
        raise ValueError("unknown task slug: " + slug)
    return ids


def types_of(obj):
    if isinstance(obj, dict):
        return {k: types_of(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return ["list", [types_of(v) for v in obj]]
    return type(obj).__name__


def same_types(a, b) -> bool:
    return types_of(a) == types_of(b)


def run_export_check(browser, old_base: str, site_base: str, work: Path, task: dict) -> dict:
    slug = task["slug"]
    total = task["total"]
    check_records = check_cards.load_check_cards()["tasks"].get(slug, [])
    check_ids = {rec["id"] for rec in check_records}
    site_total = total + len(check_ids)
    done_expected = expected_done(slug)
    work_dir = work / slug
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)
    old_file = work_dir / "old.json"
    new_file = work_dir / "new.json"

    old_rel = task["old_page"].resolve().relative_to(ROOT).as_posix()
    old_url = old_base + "/" + urllib.parse.quote(old_rel, safe="/")

    # Old local page.
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    old_page = ctx.new_page()
    old_page.goto(old_url, wait_until="load")
    old_page.wait_for_selector(".card")
    old_ids = click_three_cards(old_page, slug, False)
    with old_page.expect_download() as di:
        old_page.click("#dl")
    d = di.value
    old_name = d.suggested_filename
    d.save_as(str(old_file))
    old_ls = old_page.evaluate("Object.keys(localStorage)")
    old_obj = json.loads(old_file.read_text(encoding="utf-8"))
    ctx.close()

    # Site page.
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    page = ctx.new_page()
    page.goto(site_base + f"/{slug}/index.html", wait_until="networkidle")
    page.wait_for_selector(".card")
    howto_key = shell.PREFIX + "howto_seen:" + slug
    howto_first_open = bool(page.evaluate("document.getElementById('howto').open"))
    howto_key_present = bool(page.evaluate("(k) => localStorage.getItem(k) !== null", howto_key))
    page.reload(wait_until="networkidle")
    page.wait_for_selector(".card")
    howto_after_reload_closed = not bool(page.evaluate("document.getElementById('howto').open"))
    today = page.evaluate("GR.today()")
    new_ids = click_three_cards(page, slug, True, old_ids)
    task_progress = page.locator("#topCount").inner_text()
    with page.expect_download() as di:
        page.click("#saveBtn")
    d = di.value
    new_name = d.suggested_filename
    d.save_as(str(new_file))
    new_ls = page.evaluate("Object.keys(localStorage)")
    new_obj = json.loads(new_file.read_text(encoding="utf-8"))
    task_new_obj = {k: v for k, v in new_obj.items() if k not in check_ids}
    check_exported = {k: v for k, v in new_obj.items() if k in check_ids}
    page.goto(site_base + "/index.html", wait_until="networkidle")
    start_progress = page.locator(f'.task-card[data-slug="{slug}"] .progress-text').inner_text()
    ctx.close()

    expected_filename = f"{slug}_helper_{today}.json"
    expected_store_key = shell.PREFIX + task["store_key"]
    expected_task_progress = f"{done_expected} of {site_total} done"
    expected_start_progress = f"on this device: {done_expected} of {site_total} done"
    export_ok = (
        old_ids == new_ids
        and old_obj == task_new_obj
        and set(old_obj) == set(task_new_obj)
        and same_types(old_obj, task_new_obj)
        and all(isinstance(k, str) and k.startswith(shell.PREFIX) for k in new_ls)
        and expected_store_key in new_ls
        and new_name == expected_filename
        and task_progress == expected_task_progress
        and start_progress == expected_start_progress
    )
    howto_ok = howto_first_open and howto_after_reload_closed and howto_key_present

    # Load the saved file back on a fresh page.
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.goto(site_base + f"/{slug}/index.html", wait_until="networkidle")
    page.wait_for_selector(".card")
    with page.expect_file_chooser() as fc:
        page.click("#loadBtn")
    fc.value.set_files(str(new_file))
    page.wait_for_function(
        "() => { var m = document.getElementById('loadMsg'); return m && !m.hidden && m.textContent.length > 0; }"
    )
    load_msg = page.locator("#loadMsg").inner_text()
    load_progress = page.locator("#topCount").inner_text()
    load_ls = page.evaluate("Object.keys(localStorage)")
    loaded_done = page.locator(".card.done").count()
    load_text_ok = True
    if slug != "blog-language":
        for i in (1, 2) if slug == "test-pages" else (1,):
            cid = new_ids[i]
            get_val = page.locator(f'.card[data-id="{cid}"] textarea').input_value()
            if get_val != new_obj[cid]["text"]:
                load_text_ok = False
    load_ok = (
        load_msg.startswith("File loaded")
        and load_progress == expected_task_progress
        and loaded_done == done_expected
        and load_text_ok
        and all(k.startswith(shell.PREFIX) for k in load_ls)
        and expected_store_key in load_ls
    )
    ctx.close()

    raw_new = new_file.read_text(encoding="utf-8")
    no_legacy_noon = NOON_OLD not in raw_new and not contains_char(new_obj, NOON_OLD)
    return {
        "slug": slug,
        "ids": old_ids,
        "ids_match": old_ids == new_ids,
        "ok": export_ok,
        "equal": old_obj == task_new_obj,
        "same_keys": set(old_obj) == set(task_new_obj),
        "same_types": same_types(old_obj, task_new_obj),
        "no_legacy_noon": no_legacy_noon,
        "old_keys": sorted(old_obj),
        "new_keys": sorted(task_new_obj),
        "all_new_keys": sorted(new_obj),
        "check_ids": sorted(check_ids),
        "check_exported": sorted(check_exported),
        "old_filename": old_name,
        "new_filename": new_name,
        "expected_filename": expected_filename,
        "old_local_storage": old_ls,
        "new_local_storage": new_ls,
        "all_storage_prefixed": all(isinstance(k, str) and k.startswith(shell.PREFIX) for k in new_ls),
        "expected_store_key": expected_store_key,
        "store_key_present": expected_store_key in new_ls,
        "task_progress": task_progress,
        "expected_task_progress": expected_task_progress,
        "start_progress": start_progress,
        "expected_start_progress": expected_start_progress,
        "howto_key": howto_key,
        "howto_key_present": howto_key_present,
        "howto_first_open": howto_first_open,
        "howto_after_reload_closed": howto_after_reload_closed,
        "howto_ok": howto_ok,
        "load_msg": load_msg,
        "load_progress": load_progress,
        "loaded_done": loaded_done,
        "load_text_ok": load_text_ok,
        "load_local_storage": load_ls,
        "load_ok": load_ok,
    }


def wait_image(locator) -> None:
    locator.evaluate(
        """async i => {
            if (!(i.complete && i.naturalWidth > 0)) {
                i.loading = 'eager';
                i.src = i.src;
                await new Promise(r => { i.onload = () => r(true); i.onerror = () => r(true); });
            }
            try { await i.decode(); } catch (e) {}
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            return true;
        }"""
    )


def run_filename_check(browser, site_base: str) -> dict:
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    page = ctx.new_page()
    page.goto(site_base + "/small-v/index.html", wait_until="networkidle")
    page.wait_for_selector(".card")
    safe = page.evaluate(
        "() => ({a: GR.safeName('Aslam / Khan'), b: GR.safeName(''), c: GR.safeName('a'.repeat(40)), "
        "d: GR.safeName('Ab_c d')})"
    )
    today = page.evaluate("GR.today()")
    page.fill("#helperName", "Aslam / Khan")
    stored = page.evaluate("localStorage.getItem('gojri_review:name')")
    page.locator('.card button[data-m="yes"]').first.click()
    with page.expect_download() as di:
        page.click("#saveBtn")
    filename = di.value.suggested_filename
    ctx.close()
    expected = f"small-v_Aslam---Khan_{today}.json"
    ok = (
        safe.get("a") == "Aslam---Khan"
        and safe.get("b") == "helper"
        and len(safe.get("c") or "") == 30
        and safe.get("d") == "Ab-c-d"
        and stored == "Aslam / Khan"
        and filename == expected
    )
    return {"ok": ok, "safe_name": safe, "stored_name": stored, "custom_filename": filename, "expected_filename": expected}


def run_tab_check(browser, site_base: str) -> dict:
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(site_base + "/ocr-rows/index.html", wait_until="networkidle")
    page.wait_for_selector(".card")
    howto_text = page.locator("#howto").inner_text()
    exact_note = "A verse has two halves. The text box shows a wide gap between them. Do not delete the gap."
    page.evaluate(
        "() => { var ta = document.querySelector('.card textarea'); ta.focus(); ta.setSelectionRange(0, 0); }"
    )
    tab_size = page.evaluate("getComputedStyle(document.querySelector('.card textarea')).tabSize")
    first_card = page.locator(".card").first
    first_card.locator(".key-gap").click()
    value = first_card.locator("textarea").input_value()
    first_card.locator('button[data-m="wrong"]').click()
    with page.expect_download() as di:
        page.click("#saveBtn")
    path = ROOT / "local/tmp/review-site-check" / "tab-test.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    di.value.save_as(str(path))
    obj = json.loads(path.read_text(encoding="utf-8"))
    cid = first_card.get_attribute("data-id")
    exported = obj.get(cid, {}).get("text", "")
    ok = (
        exact_note in howto_text
        and tab_size == "4"
        and value.startswith("\t")
        and exported == value
        and "\t" in exported
        and not errors
    )
    ctx.close()
    return {"ok": ok, "howto_exact": exact_note in howto_text, "tab_size": tab_size, "value_starts_tab": value.startswith("\t"),
            "export_exact": exported == value, "errors": errors}


def run_ui_check(browser, site_base: str, shots: Path) -> dict:
    errors = []
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(site_base + "/ocr-rows/index.html", wait_until="networkidle")
    page.wait_for_selector(".card img")
    first = page.locator(".card").first
    first.scroll_into_view_if_needed()
    wait_image(first.locator("img"))
    styles = page.evaluate(
        "() => { var img = document.querySelector('.card .pic-scroll img');"
        " var wrap = img.closest('.pic-scroll'); var r = img.getBoundingClientRect();"
        " return {minHeight: getComputedStyle(img).minHeight, height: r.height, overflowX: getComputedStyle(wrap).overflowX,"
        " loading: img.getAttribute('loading'), viewport: document.querySelector('meta[name=viewport]').content}; }"
    )
    first.locator("img").click()
    page.wait_for_selector("#zoomBox:not([hidden])")
    page.wait_for_function("() => { var i = document.querySelector('#zoomBox .zoom-scroll img'); return i && i.complete && i.naturalWidth > 0; }")
    zoom = page.evaluate(
        "() => { var z = document.getElementById('zoomBox'); var img = z.querySelector('.zoom-scroll img');"
        " var b = z.getBoundingClientRect(); var btn = document.getElementById('zoomClose').getBoundingClientRect();"
        " return {w: b.width, h: b.height, natural: img ? img.naturalWidth : 0,"
        " touchAction: getComputedStyle(z.querySelector('.zoom-scroll')).touchAction,"
        " closeW: btn.width, closeH: btn.height}; }"
    )
    shot = shots / "zoom-390.png"
    page.screenshot(path=str(shot))
    page.click("#zoomClose")
    zoom_closed = page.locator("#zoomBox").is_hidden()
    ctx.close()

    # Task 1 word spotlight: the focus position is applied, and the boxed image is centered.
    ctx3 = browser.new_context(viewport={"width": 390, "height": 844})
    p3 = ctx3.new_page()
    p3.goto(site_base + "/small-v/index.html", wait_until="networkidle")
    p3.wait_for_selector(".card img")
    card1 = p3.locator(".card").first
    card1.scroll_into_view_if_needed()
    wait_image(card1.locator("img"))
    spotlight = p3.evaluate(
        "() => { var wrap = document.querySelector('.card .pic-scroll'); var img = wrap.querySelector('img');"
        " var r = img.getBoundingClientRect(); var w = wrap.getBoundingClientRect();"
        " return {focus: wrap.getAttribute('data-focus'), scrollLeft: wrap.scrollLeft,"
        " scrollWidth: wrap.scrollWidth, clientWidth: wrap.clientWidth, wrapLeft: w.left, wrapRight: w.right,"
        " rectLeft: r.left, rectRight: r.right}; }"
    )
    ctx3.close()
    focus_val = float(spotlight["focus"]) if spotlight.get("focus") else -1
    expected_scroll = max(0.0, min(spotlight["scrollWidth"] - spotlight["clientWidth"],
                                     focus_val * spotlight["scrollWidth"] - spotlight["clientWidth"] / 2.0)) if focus_val >= 0 else -999
    spotlight_ok = (
        focus_val >= 0
        and spotlight["scrollWidth"] > spotlight["clientWidth"]
        and abs(spotlight["scrollLeft"] - expected_scroll) <= 3
    )

    small_ok = (
        styles["minHeight"] == "56px"
        and styles["height"] >= 56
        and styles["overflowX"] in ("auto", "scroll")
        and styles["loading"] == "lazy"
    )
    touch_action = zoom["touchAction"] or ""
    pinch_ok_zoom = touch_action in ("manipulation", "auto") or "pinch-zoom" in touch_action
    zoom_ok = (
        zoom["w"] == 390
        and zoom["h"] == 844
        and zoom["natural"] > 0
        and pinch_ok_zoom
        and zoom["closeW"] >= 44
        and zoom["closeH"] >= 44
        and zoom_closed
    )
    pinch_ok = "user-scalable=no" not in styles["viewport"] and "maximum-scale=1" not in styles["viewport"]
    ok = small_ok and zoom_ok and pinch_ok and spotlight_ok and not errors
    return {
        "ok": ok,
        "small_picture": styles,
        "small_picture_ok": small_ok,
        "zoom": zoom,
        "zoom_ok": zoom_ok,
        "zoom_closed": zoom_closed,
        "pinch_ok": pinch_ok,
        "spotlight": spotlight,
        "spotlight_expected_scroll": expected_scroll,
        "spotlight_ok": spotlight_ok,
        "errors": errors,
        "zoom_screenshot": str(shot.relative_to(ROOT)),
    }


def _layout_metrics(page):
    return page.evaluate(
        """() => {
            const card = document.querySelector('.card.page-card');
            const cols = card.querySelector('.page-cols');
            const pic = card.querySelector('.page-pic');
            const edit = card.querySelector('.page-edit');
            const ta = card.querySelector('textarea');
            const head = document.querySelector('.site-top').getBoundingClientRect();
            const pr = pic.getBoundingClientRect();
            const er = edit.getBoundingClientRect();
            const tr = ta.getBoundingClientRect();
            return {
                cols: getComputedStyle(cols).display,
                pic: {x: pr.x, y: pr.y, w: pr.width, h: pr.height, overflowY: getComputedStyle(pic).overflowY,
                      scrollH: pic.scrollHeight, clientH: pic.clientHeight},
                edit: {x: er.x, y: er.y, w: er.width, h: er.height},
                ta: {x: tr.x, y: tr.y, w: tr.width, h: tr.height, overflowY: getComputedStyle(ta).overflowY,
                     scrollH: ta.scrollHeight, clientH: ta.clientHeight, minH: getComputedStyle(ta).minHeight},
                headH: head.height, vh: window.innerHeight
            };
        }"""
    )


def run_layout_check(browser, site_base: str, shots: Path) -> dict:
    errors = []
    # Desktop: side by side, both scroll areas equal to the screen height below the header.
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(site_base + "/test-pages/index.html", wait_until="networkidle")
    page.wait_for_selector(".card.page-card textarea")
    first = page.locator(".card.page-card").first
    first.scroll_into_view_if_needed()
    desktop = _layout_metrics(page)
    wait_image(first.locator(".page-pic img"))
    page.wait_for_timeout(150)
    shot = shots / "test-pages-split-1280.png"
    page.screenshot(path=str(shot))
    ctx.close()
    expected_h = desktop["vh"] - desktop["headH"] - 66.0
    desktop_ok = (
        desktop["cols"] == "grid"
        and desktop["pic"]["x"] < desktop["ta"]["x"]
        and abs(desktop["pic"]["y"] - desktop["ta"]["y"]) <= 60  # keys row sits above the text box
        and abs(desktop["pic"]["h"] - desktop["ta"]["h"]) <= 2
        and desktop["pic"]["overflowY"] in ("auto", "scroll")
        and desktop["ta"]["overflowY"] in ("auto", "scroll")
        and abs(desktop["pic"]["h"] - expected_h) <= 3
        and desktop["ta"]["h"] >= 500
    )

    # Mobile: stacked, tall text box.
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(site_base + "/test-pages/index.html", wait_until="networkidle")
    page.wait_for_selector(".card.page-card textarea")
    first = page.locator(".card.page-card").first
    first.scroll_into_view_if_needed()
    mobile = _layout_metrics(page)
    ctx.close()
    mobile_ok = (
        mobile["cols"] != "grid"
        and mobile["edit"]["y"] >= mobile["pic"]["y"] + mobile["pic"]["h"] - 2
        and mobile["ta"]["minH"] in ("420px", "600px")
        and mobile["ta"]["h"] >= 400
    )

    # Just below 900 px: still stacked.
    ctx = browser.new_context(viewport={"width": 899, "height": 900})
    page = ctx.new_page()
    page.goto(site_base + "/test-pages/index.html", wait_until="networkidle")
    page.wait_for_selector(".card.page-card textarea")
    first = page.locator(".card.page-card").first
    first.scroll_into_view_if_needed()
    narrow = _layout_metrics(page)
    ctx.close()
    narrow_ok = narrow["cols"] != "grid" and narrow["edit"]["y"] >= narrow["pic"]["y"] + narrow["pic"]["h"] - 2

    return {
        "ok": desktop_ok and mobile_ok and narrow_ok and not errors,
        "desktop_ok": desktop_ok,
        "mobile_ok": mobile_ok,
        "narrow_ok": narrow_ok,
        "desktop": desktop,
        "mobile": mobile,
        "narrow": narrow,
        "errors": errors,
        "screenshot": str(shot.relative_to(ROOT)),
    }


def _rule_rows(page):
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('.rule-row')).map(function (r) {
            const en = r.querySelector('.rule-en').getBoundingClientRect();
            const ur = r.querySelector('.rule-ur').getBoundingClientRect();
            return {
                en: {x: en.x, y: en.y, right: en.right, bottom: en.bottom},
                ur: {x: ur.x, y: ur.y, right: ur.right, bottom: ur.bottom},
                borderBottom: getComputedStyle(r).borderBottomWidth
            };
        })"""
    )


def _start_layout(page):
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('.task-card')).map(function (c) {
            const cr = c.getBoundingClientRect();
            const a = c.querySelector('.task-row-link');
            const ar = a.getBoundingClientRect();
            const acs = getComputedStyle(a);
            const en = c.querySelector('.task-row-title').getBoundingClientRect();
            const ur = c.querySelector('.task-row-ur').getBoundingClientRect();
            const meta = c.querySelector('.task-row-meta').getBoundingClientRect();
            const prog = c.querySelector('.task-row-link .progress-text').getBoundingClientRect();
            const leader = c.querySelector('.task-row-leader');
            const lr = leader.getBoundingClientRect();
            return {
                leaderShown: getComputedStyle(leader).display !== 'none' && lr.width > 0,
                enX: en.x, enY: en.y, enRight: en.right, enBottom: en.bottom,
                urX: ur.x, urY: ur.y, urRight: ur.right, urBottom: ur.bottom,
                metaX: meta.x, metaY: meta.y, metaBottom: meta.bottom,
                progX: prog.x, progY: prog.y, progBottom: prog.bottom,
                cardRight: cr.right,
                contentRight: ar.right - parseFloat(acs.paddingRight)
            };
        })"""
    )


def run_redesign_check(browser, site_base: str) -> dict:
    errors = []
    # Light start page: palette, fonts, contents rows, rules row layout above 900 px.
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(site_base + "/index.html", wait_until="networkidle")
    light = page.evaluate(
        """() => {
            const cs = getComputedStyle(document.documentElement);
            const body = getComputedStyle(document.body);
            const rules = document.getElementById('rules');
            const naskh = document.querySelector('.rule-en .naskh');
            const naskhUr = document.querySelector('.rule-ur .naskh');
            return {
                page: cs.getPropertyValue('--page').trim(),
                paper: cs.getPropertyValue('--paper').trim(), ink: cs.getPropertyValue('--ink').trim(),
                muted: cs.getPropertyValue('--muted').trim(), rule: cs.getPropertyValue('--rule').trim(),
                accent: cs.getPropertyValue('--accent').trim(), bar: cs.getPropertyValue('--bar').trim(),
                focus: cs.getPropertyValue('--focus').trim(),
                sans: cs.getPropertyValue('--sans').trim(), serif: cs.getPropertyValue('--serif').trim(),
                nastaliq: cs.getPropertyValue('--nastaliq').trim(),
                bodyBg: body.backgroundColor, bodyColor: body.color, rulesOpen: !!(rules && rules.open),
                urFont: getComputedStyle(document.querySelector('.rule-ur')).fontFamily,
                enFont: getComputedStyle(document.body).fontFamily,
                naskhFont: naskh ? getComputedStyle(naskh).fontFamily : '',
                naskhUrFont: naskhUr ? getComputedStyle(naskhUr).fontFamily : '',
                naskhCount: document.querySelectorAll('.naskh').length,
                kafFont: getComputedStyle(document.querySelector('.rule-en bdi:not(.naskh)')).fontFamily
            };
        }"""
    )
    rows1280 = _rule_rows(page)
    desk_ok = len(rows1280) == 10 and light["rulesOpen"] and all(
        r["en"]["right"] <= r["ur"]["x"] + 1
        and r["ur"]["x"] > r["en"]["x"]
        and r["en"]["y"] < r["ur"]["bottom"]
        and r["ur"]["y"] < r["en"]["bottom"]
        for r in rows1280
    ) and all(r["borderBottom"] == "1px" for r in rows1280[:-1])
    naskh_ok = (
        light["naskhCount"] == 4
        and "Noto Naskh Arabic" in light["naskhFont"]
        and "Segoe UI" in light["naskhFont"]
        and "Noto Naskh Arabic" in light["naskhUrFont"]
        and "Noto Nastaliq Urdu" in light["kafFont"]
        and "Noto Naskh Arabic" not in light["kafFont"]
    )
    start_rows = page.evaluate(
        """() => Array.from(document.querySelectorAll('.task-card')).map(function (c) {
            const a = c.querySelector('.task-row-link');
            const p = c.querySelector('.progress-text');
            if (!a) return {ok: false};
            const cr = c.getBoundingClientRect();
            const ar = a.getBoundingClientRect();
            return {
                slug: c.getAttribute('data-slug'), store: c.getAttribute('data-store-key'),
                total: c.getAttribute('data-total'),
                ok: ar.width >= cr.width - 2.5 && ar.height >= cr.height - 2.5
                    && (a.getAttribute('href') || '').endsWith('/index.html')
                    && !!p && /^on this device: 0 of \\d+ done$/.test(p.textContent)
                    && c.querySelectorAll('.progress-bar,.tag').length === 0
            };
        })"""
    )
    start_ok = len(start_rows) == len(TASKS) and all(r.get("ok") for r in start_rows)
    page.set_viewport_size({"width": 899, "height": 900})
    page.wait_for_timeout(60)
    rows899 = _rule_rows(page)
    page.set_viewport_size({"width": 599, "height": 900})
    page.wait_for_timeout(60)
    start599 = _start_layout(page)
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(60)
    rows390 = _rule_rows(page)
    start390 = _start_layout(page)
    stacked_ok = all(
        len(rows) == 10
        and all(r["ur"]["y"] >= r["en"]["bottom"] - 1 and r["ur"]["x"] >= r["en"]["x"] - 1 for r in rows)
        for rows in (rows899, rows390)
    )

    def mobile_start(rows):
        return len(rows) == len(TASKS) and all(
            not r["leaderShown"]
            and r["urY"] >= r["enBottom"] - 1
            and abs(r["urRight"] - r["contentRight"]) <= 1.5
            and r["metaY"] >= r["urBottom"] - 1
            and r["progY"] >= r["metaBottom"] - 1
            and abs(r["progX"] - r["metaX"]) <= 1.5
            for r in rows
        )

    start_mobile_ok = mobile_start(start390) and mobile_start(start599)
    page.set_viewport_size({"width": 600, "height": 900})
    page.wait_for_timeout(60)
    start600 = _start_layout(page)
    start_wide_ok = len(start600) == len(TASKS) and all(
        not r["leaderShown"]
        and r["urX"] >= r["enRight"] - 1
        and r["enY"] < r["urBottom"] and r["urY"] < r["enBottom"]
        and r["metaY"] < r["progBottom"] and r["progY"] < r["metaBottom"]
        for r in start600
    )
    ctx.close()

    # Light task page: 44 px targets, one-row choice buttons, selected and done styles.
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="light")
    page = ctx.new_page()
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(site_base + "/ocr-rows/index.html", wait_until="networkidle")
    page.wait_for_selector(".card")
    targets = page.evaluate(
        """() => Array.from(document.querySelectorAll(
                '.site-top .brand,.site-top .back,.btn,.key,.link-btn,summary,.toolbar label,.checks label'
            )).filter(function (el) {
                const r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
            }).map(function (el) {
                const r = el.getBoundingClientRect();
                return {tag: el.tagName, cls: el.className, text: (el.textContent || '').trim().slice(0, 24),
                        w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10};
            })"""
    )
    targets_ok = bool(targets) and all(t["h"] >= 43.5 and t["w"] >= 43.5 for t in targets)
    buttons_y = page.evaluate(
        """() => Array.from(document.querySelectorAll('.card button[data-m]')).slice(0, 3).map(
            function (b) { return Math.round(b.getBoundingClientRect().top); }
        )"""
    )
    buttons_ok = len(buttons_y) == 3 and len(set(buttons_y)) == 1
    page.locator('.card button[data-m="ok"]').first.click()
    done = page.evaluate(
        """() => {
            const c = document.querySelector('.card');
            const b = c.querySelector('button[data-m="ok"]');
            const st = c.querySelector('.state');
            const bc = getComputedStyle(b), sc = getComputedStyle(st), cc = getComputedStyle(c);
            return {
                pressed: b.getAttribute('aria-pressed'), btnBg: bc.backgroundColor, btnColor: bc.color,
                state: st.textContent, stateColor: sc.color,
                inMargin: !!st.closest('.card-margin'), cardBg: cc.backgroundColor,
                cardShadow: cc.boxShadow, cardRadius: cc.borderTopLeftRadius
            };
        }"""
    )
    done_ok = (
        done["pressed"] == "true"
        and done["btnBg"] == "rgb(14, 90, 67)"
        and done["btnColor"] == "rgb(255, 255, 255)"
        and done["state"] == "done"
        and done["stateColor"] == "rgb(14, 90, 67)"
        and done["inMargin"]
        and done["cardBg"] == "rgb(255, 255, 255)"
        and "inset" in done["cardShadow"] and "rgb(14, 90, 67)" in done["cardShadow"]
        and done["cardRadius"] == "10px"
    )
    page.goto(site_base + "/blog-language/index.html", wait_until="networkidle")
    page.wait_for_selector(".card")
    blog_buttons = page.evaluate(
        """() => Array.from(document.querySelectorAll('.card .btns .btn')).slice(0, 5).map(function (b) {
            const r = b.getBoundingClientRect();
            return {y: Math.round(r.top), w: r.width, h: r.height};
        })"""
    )
    buttons_ok = (
        buttons_ok
        and len(blog_buttons) == 5
        and len(set(b["y"] for b in blog_buttons)) == 1
        and all(b["w"] >= 43.5 and b["h"] >= 43.5 for b in blog_buttons)
    )
    ctx.close()

    # Dark palette and selected button text.
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, color_scheme="dark")
    page = ctx.new_page()
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(site_base + "/small-v/index.html", wait_until="networkidle")
    page.wait_for_selector(".card")
    page.locator('.card button[data-m="yes"]').first.click()
    dark = page.evaluate(
        """() => {
            const cs = getComputedStyle(document.documentElement);
            const b = getComputedStyle(document.querySelector('.card button[data-m="yes"]'));
            const bar = getComputedStyle(document.getElementById('saveBtn'));
            const foot = getComputedStyle(document.querySelector('.bottom-bar'));
            return {
                page: cs.getPropertyValue('--page').trim(),
                paper: cs.getPropertyValue('--paper').trim(), ink: cs.getPropertyValue('--ink').trim(),
                muted: cs.getPropertyValue('--muted').trim(), rule: cs.getPropertyValue('--rule').trim(),
                accent: cs.getPropertyValue('--accent').trim(), focus: cs.getPropertyValue('--focus').trim(),
                btnBg: b.backgroundColor, btnColor: b.color,
                saveBg: bar.backgroundColor, barBg: foot.backgroundColor
            };
        }"""
    )
    ctx.close()
    palette_ok = (
        light["page"] == "#eef2f0" and light["paper"] == "#ffffff" and light["ink"] == "#16201c"
        and light["muted"] == "#56635d" and light["rule"] == "#d5ddd9" and light["accent"] == "#0e5a43"
        and light["bar"] == "#ffffff" and light["focus"] == "#d99a00"
        and light["sans"] == 'system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif'
        and light["serif"] == light["sans"]
        and light["nastaliq"] == '"Noto Nastaliq Urdu", serif'
        and light["bodyBg"] == "rgb(238, 242, 240)" and light["bodyColor"] == "rgb(22, 32, 28)"
        and "Noto Nastaliq Urdu" in light["urFont"] and "Segoe UI" in light["enFont"]
        and "Palatino" not in light["enFont"] and "Iowan" not in light["enFont"]
        and dark["page"] == "#0d1311" and dark["paper"] == "#151d1a" and dark["ink"] == "#e6ece9"
        and dark["muted"] == "#a3b2ab" and dark["rule"] == "#28342f" and dark["accent"] == "#5cc79f"
        and dark["focus"] == "#e5b53a"
        and dark["btnBg"] == "rgb(92, 199, 159)" and dark["btnColor"] == "rgb(6, 20, 15)"
        and dark["saveBg"] == "rgb(92, 199, 159)" and dark["barBg"] == "rgb(21, 29, 26)"
    )
    ok = (
        desk_ok and stacked_ok and naskh_ok and start_ok and start_mobile_ok and start_wide_ok
        and targets_ok and buttons_ok and done_ok and palette_ok and not errors
    )
    return {
        "ok": ok,
        "desk_ok": desk_ok,
        "stacked_ok": stacked_ok,
        "naskh_ok": naskh_ok,
        "start_ok": start_ok,
        "start_mobile_ok": start_mobile_ok,
        "start_wide_ok": start_wide_ok,
        "targets_ok": targets_ok,
        "buttons_ok": buttons_ok,
        "done_ok": done_ok,
        "palette_ok": palette_ok,
        "light": light,
        "dark": dark,
        "rows1280": rows1280[:1],
        "rows899": rows899[:1],
        "start_rows": start_rows,
        "start390": start390[:1],
        "start600": start600[:1],
        "targets": targets,
        "buttons_y": buttons_y,
        "done": done,
        "errors": errors,
    }


def run_check_card_check(browser, site_base: str, work: Path) -> dict:
    slug = "ocr-rows"
    errors = []
    records = check_cards.load_check_cards()["tasks"][slug]
    rec = records[0]
    cid = rec["id"]
    answer = rec["answer"]
    check_ids = {r["id"] for r in records}
    out_dir = work / "check-card-flow"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    page = ctx.new_page()
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(site_base + f"/{slug}/index.html", wait_until="networkidle")
    page.wait_for_selector(".card")
    all_ids = page.locator(".card").evaluate_all("els => els.map(e => e.dataset.id)")
    task_ids = [x for x in all_ids if x not in check_ids]
    task_id = task_ids[0]
    card = page.locator(f'.card[data-id="{cid}"]')
    ta = card.locator("textarea")
    if answer["m"] == "wrong":
        ta.fill(answer["text"])
    card.locator(f'button[data-m="{answer["m"]}"]').click()
    page.locator(f'.card[data-id="{task_id}"] button[data-m="ok"]').click()
    today = page.evaluate("GR.today()")
    with page.expect_download() as di:
        page.click("#saveBtn")
    export_path = out_dir / "check-export.json"
    di.value.save_as(str(export_path))
    export_raw = export_path.read_text(encoding="utf-8")
    obj = json.loads(export_raw)
    no_legacy_noon = NOON_OLD not in export_raw and not contains_char(obj, NOON_OLD)
    export_ok = (
        cid in obj
        and task_id in obj
        and obj[cid].get("m") == answer["m"]
        and (answer["m"] != "wrong" or obj[cid].get("text") == answer["text"])
    )
    contrib = out_dir / "contrib"
    cmd = [
        sys.executable, "-X", "utf8", str(ROOT / "scripts/review_site/intake.py"),
        str(export_path), "--task", slug, "--name", "checktest", "--contrib-dir", str(contrib),
    ]
    cp = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=120)
    task_file = contrib / slug / f"checktest_{today}.json"
    check_file = contrib / slug / f"checktest_{today}.check.json"
    split_ok = False
    task_saved = {}
    check_saved = {}
    if cp.returncode == 0 and task_file.exists() and check_file.exists():
        task_saved = json.loads(task_file.read_text(encoding="utf-8"))
        check_saved = json.loads(check_file.read_text(encoding="utf-8"))
        split_ok = (
            task_id in task_saved
            and cid not in task_saved
            and check_saved.get("check_cards") == len(records)
            and check_saved.get("cards", {}).get(cid, {}).get("answered") is True
            and check_saved.get("cards", {}).get(cid, {}).get("right") is True
        )
    big_ctx = browser.new_context(viewport={"width": 390, "height": 844})
    big_page = big_ctx.new_page()
    big_page.on("pageerror", lambda err: errors.append(str(err)))
    big_page.goto(site_base + f"/{slug}/index.html", wait_until="networkidle")
    big_page.wait_for_selector(".card")
    big_page.set_input_files(
        "#loadFile",
        files=[{"name": "big.json", "mimeType": "application/json", "buffer": b"x" * (2 * 1024 * 1024 + 1)}],
    )
    big_page.wait_for_function(
        "() => { const m = document.getElementById('loadMsg'); return m && !m.hidden && m.textContent.length > 0; }"
    )
    big_msg = big_page.locator("#loadMsg").inner_text()
    big_ok = "larger than 2 MB" in big_msg
    big_ctx.close()
    ctx.close()
    ok = export_ok and no_legacy_noon and split_ok and big_ok and not errors
    return {
        "ok": ok,
        "task": slug,
        "card_id": cid,
        "task_id": task_id,
        "export_ok": export_ok,
        "no_legacy_noon": no_legacy_noon,
        "split_ok": split_ok,
        "intake_returncode": cp.returncode,
        "intake_stdout": cp.stdout,
        "intake_stderr": cp.stderr,
        "task_keys": sorted(task_saved),
        "check_answered": check_saved.get("answered"),
        "check_right": check_saved.get("right"),
        "trusted": check_saved.get("trusted"),
        "big_load_message": big_msg,
        "big_ok": big_ok,
        "errors": errors,
    }


OVERFLOW_JS = """() => {
    const vw = document.documentElement.clientWidth;
    const wide = [];
    for (const el of document.querySelectorAll('body *')) {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || (r.right <= vw + 0.5 && r.left >= -0.5)) continue;
        let p = el.parentElement, clipped = false;
        while (p && p !== document.body) {
            if (getComputedStyle(p).overflowX !== 'visible') {
                const pr = p.getBoundingClientRect();
                if (pr.right <= vw + 0.5 && pr.left >= -0.5) { clipped = true; break; }
            }
            p = p.parentElement;
        }
        if (!clipped) wide.push((el.tagName + '.' + String(el.className)).slice(0, 60));
    }
    return {vw: vw, sw: document.documentElement.scrollWidth, wide: Array.from(new Set(wide)).slice(0, 8)};
}"""


def run_overflow_check(site_base: str) -> dict:
    """No page may scroll sideways. Runs with real scroll bars: 100vw counts the bar."""
    pages = [("start", "/index.html")] + [(t["slug"], f"/{t['slug']}/index.html") for t in TASKS]
    bad = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=str(chrome_path()), headless=True, ignore_default_args=["--hide-scrollbars"]
        )
        for width in (320, 360, 390, 768, 1280):
            for scheme in ("light", "dark"):
                ctx = browser.new_context(viewport={"width": width, "height": 800}, color_scheme=scheme)
                page = ctx.new_page()
                for name, path in pages:
                    page.goto(site_base + path, wait_until="networkidle")
                    page.evaluate("document.fonts.ready")
                    r = page.evaluate(OVERFLOW_JS)
                    if r["sw"] > r["vw"] or r["wide"]:
                        bad.append({"width": width, "scheme": scheme, "page": name, **r})
                ctx.close()
        browser.close()
    return {"ok": not bad, "bad": bad}


def run_console_check(browser, site_base: str, shots: Path) -> dict:
    if shots.exists():
        shutil.rmtree(shots)
    shots.mkdir(parents=True, exist_ok=True)
    checks = []
    screenshots = []
    check_data = check_cards.load_check_cards()["tasks"]
    expected_cards = {t["slug"]: t["total"] + len(check_data.get(t["slug"], [])) for t in TASKS}
    expected_cards["start"] = len(TASKS)
    pages = [("start", "/index.html")] + [(t["slug"], f"/{t['slug']}/index.html") for t in TASKS]
    for width, height in ((390, 844), (1280, 900)):
        for scheme in ("light", "dark"):
            ctx = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme)
            page = ctx.new_page()
            errors = []
            outside = []
            bad_responses = []
            page.on("console", lambda msg, errors=errors: errors.append(f"console {msg.type}: {msg.text}") if msg.type == "error" else None)
            page.on("pageerror", lambda err, errors=errors: errors.append("pageerror: " + str(err)))
            page.on("request", lambda req, outside=outside, base=site_base: outside.append(req.url) if not req.url.startswith(base) and not req.url.startswith("data:") else None)
            page.on("response", lambda res, bad_responses=bad_responses: bad_responses.append(f"{res.status} {res.url}") if res.status >= 400 else None)

            font_ok = {}
            card_counts = {}
            for name, path in pages:
                page.goto(site_base + path, wait_until="networkidle")
                font_ok[name] = bool(page.evaluate("document.fonts.ready.then(function(){ return document.fonts.check('16px \"Noto Nastaliq Urdu\"'); })"))
                card_counts[name] = page.locator(".task-card" if name == "start" else ".card").count()
                if scheme != "light":
                    continue
                if name == "start":
                    shot = shots / f"start-{width}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    screenshots.append(str(shot.relative_to(ROOT)))
                else:
                    shot = shots / f"{name}-{width}.png"
                    page.screenshot(path=str(shot))
                    screenshots.append(str(shot.relative_to(ROOT)))
                    first = page.locator(".card").first
                    first.scroll_into_view_if_needed()
                    first.evaluate("el => { const r = el.getBoundingClientRect(); window.scrollBy(0, r.top - 64); }")
                    if first.locator("img").count() > 0:
                        wait_image(first.locator("img"))
                    page.wait_for_timeout(150)
                    shot_card = shots / f"{name}-card-{width}.png"
                    page.screenshot(path=str(shot_card))
                    screenshots.append(str(shot_card.relative_to(ROOT)))
            card_counts_ok = all(card_counts.get(k) == v for k, v in expected_cards.items())
            checks.append({
                "width": width,
                "scheme": scheme,
                "errors": errors,
                "outside_requests": sorted(set(outside)),
                "bad_responses": sorted(set(bad_responses)),
                "font_loaded": font_ok,
                "card_counts": card_counts,
                "card_counts_ok": card_counts_ok,
            })
            ctx.close()
    return {
        "ok": all(
            not c["errors"] and not c["outside_requests"] and not c["bad_responses"]
            and all(c["font_loaded"].values()) and c["card_counts_ok"]
            for c in checks
        ),
        "checks": checks,
        "screenshots": screenshots,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--shots", required=True)
    a = ap.parse_args()
    site_dir = Path(a.site).resolve()
    shots = Path(a.shots).resolve()
    tmp = ROOT / "local/tmp"
    browser_tmp = tmp / "browser-temp"
    work = tmp / "review-site-check"
    for d in (browser_tmp, work):
        d.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(browser_tmp)
    os.environ["TMP"] = str(browser_tmp)
    os.environ["TMPDIR"] = str(browser_tmp)

    old_server = LocalServer(ROOT)
    site_server = LocalServer(site_dir)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=str(chrome_path()), headless=True)
            exports = {}
            for task in TASKS:
                exports[task["slug"]] = run_export_check(browser, old_server.base, site_server.base, work, task)
            filename = run_filename_check(browser, site_server.base)
            tab = run_tab_check(browser, site_server.base)
            console = run_console_check(browser, site_server.base, shots)
            ui = run_ui_check(browser, site_server.base, shots)
            layout = run_layout_check(browser, site_server.base, shots)
            redesign = run_redesign_check(browser, site_server.base)
            check_card_check = run_check_card_check(browser, site_server.base, work)
            small_v_card = run_small_v_card_check(browser, old_server.base, site_server.base, work)
            browser.close()
        overflow = run_overflow_check(site_server.base)
    finally:
        old_server.close()
        site_server.close()

    result = {
        "exports": exports,
        "filename": filename,
        "tab": tab,
        "ui": ui,
        "layout": layout,
        "redesign": redesign,
        "check_card_check": check_card_check,
        "small_v_card": small_v_card,
        "console": console,
        "overflow": overflow,
    }
    print(json.dumps(result, ensure_ascii=False))
    ok = (
        filename.get("ok")
        and tab.get("ok")
        and ui.get("ok")
        and layout.get("ok")
        and redesign.get("ok")
        and check_card_check.get("ok")
        and small_v_card.get("ok")
        and console.get("ok")
        and overflow.get("ok")
        and all(t.get("ok") and t.get("howto_ok") and t.get("load_ok") for t in exports.values())
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
