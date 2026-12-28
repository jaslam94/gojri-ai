"""Headless browser checks for the review site (plan section 7, checks 8 and 9).

Starts local HTTP servers on 127.0.0.1 for the repository old pages and the built site.
For each task it clicks three cards in a fixed way on the old local page and on the
site page, downloads both files, compares their JSON structure and values, checks the
download name, stored keys, first-visit help box behaviour, and the load-file round trip.
It also checks the tab key, download names, picture zoom and small-screen picture height,
console errors and outside requests at 390 px and 1280 px, and saves screenshots.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import re
import shutil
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
from review_site import shell  # noqa: E402
from review_site.config import TASKS  # noqa: E402

TASK_BY_SLUG = {t["slug"]: t for t in TASKS}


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


def click_three_cards(page, slug: str, new_page: bool):
    cards = page.locator(".card")
    ids = [cards.nth(i).get_attribute("data-id") for i in range(3)]
    if slug == "small-v":
        cards.nth(0).locator('button[data-m="yes"]').click()
        c1 = cards.nth(1)
        ta = c1.locator("textarea")
        original = ta.input_value()
        ta.fill(original + " ز")
        c1.locator('button[data-m="no"]').click()
        cards.nth(2).locator('button[data-m="unsure"]').click()
    elif slug == "ocr-rows":
        cards.nth(0).locator('button[data-m="ok"]').click()
        c1 = cards.nth(1)
        ta = c1.locator("textarea")
        original = ta.input_value()
        ta.fill(original + " ز")
        c1.locator('input[type="checkbox"][value="crop"]').check()
        c1.locator('button[data-m="wrong"]').click()
        cards.nth(2).locator('button[data-m="unsure"]').click()
    elif slug == "kahawat-errors":
        cards.nth(0).locator('button[data-m="ok"]').click()
        c1 = cards.nth(1)
        ta = c1.locator("textarea")
        original = ta.input_value()
        ta.fill(original + " ز")
        c1.locator('button[data-m="wrong"]').click()
        cards.nth(2).locator('button[data-m="unsure"]').click()
    elif slug == "dictionary-spaces":
        cards.nth(0).locator('button[data-m="ok"]').click()
        c1 = cards.nth(1)
        ta = c1.locator("textarea")
        original = ta.input_value()
        ta.fill(original + " ز")
        c1.locator('input[type="checkbox"][value="spaces"]').check()
        c1.locator('button[data-m="wrong"]').click()
        cards.nth(2).locator('button[data-m="unsure"]').click()
    elif slug == "test-pages":
        done_btn = "button[data-done]" if new_page else "button"
        cards.nth(0).locator(done_btn).click()
        c1 = cards.nth(1)
        ta1 = c1.locator("textarea")
        ta1.fill(ta1.input_value() + " ز")
        c1.locator(done_btn).click()
        c2 = cards.nth(2)
        ta2 = c2.locator("textarea")
        ta2.fill(ta2.input_value() + " ز")
    elif slug == "blog-language":
        cards.nth(0).locator('button[data-m="gju"]').click()
        cards.nth(1).locator('button[data-m="urd"]').click()
        cards.nth(2).locator('button[data-m="same"]').click()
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
    new_ids = click_three_cards(page, slug, True)
    task_progress = page.locator("#topCount").inner_text()
    with page.expect_download() as di:
        page.click("#saveBtn")
    d = di.value
    new_name = d.suggested_filename
    d.save_as(str(new_file))
    new_ls = page.evaluate("Object.keys(localStorage)")
    new_obj = json.loads(new_file.read_text(encoding="utf-8"))
    page.goto(site_base + "/index.html", wait_until="networkidle")
    start_progress = page.locator(f'.task-card[data-slug="{slug}"] .progress-text').inner_text()
    ctx.close()

    expected_filename = f"{slug}_helper_{today}.json"
    expected_store_key = shell.PREFIX + task["store_key"]
    expected_task_progress = f"{done_expected} of {total} done"
    expected_start_progress = f"on this device: {done_expected} of {total} done"
    export_ok = (
        old_ids == new_ids
        and old_obj == new_obj
        and set(old_obj) == set(new_obj)
        and same_types(old_obj, new_obj)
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

    return {
        "slug": slug,
        "ids": old_ids,
        "ids_match": old_ids == new_ids,
        "ok": export_ok,
        "equal": old_obj == new_obj,
        "same_keys": set(old_obj) == set(new_obj),
        "same_types": same_types(old_obj, new_obj),
        "old_keys": sorted(old_obj),
        "new_keys": sorted(new_obj),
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
                cardRight: cr.right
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
                paper: cs.getPropertyValue('--paper').trim(), ink: cs.getPropertyValue('--ink').trim(),
                muted: cs.getPropertyValue('--muted').trim(), rule: cs.getPropertyValue('--rule').trim(),
                accent: cs.getPropertyValue('--accent').trim(), bar: cs.getPropertyValue('--bar').trim(),
                serif: cs.getPropertyValue('--serif').trim(), nastaliq: cs.getPropertyValue('--nastaliq').trim(),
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
        r["borderBottom"] == "1px"
        and r["en"]["right"] <= r["ur"]["x"] + 1
        and r["ur"]["x"] > r["en"]["x"]
        and r["en"]["y"] < r["ur"]["bottom"]
        and r["ur"]["y"] < r["en"]["bottom"]
        for r in rows1280
    )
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
                ok: ar.width >= cr.width - 1 && ar.height >= cr.height - 1.5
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
            and abs(r["urRight"] - r["cardRight"]) <= 1.5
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
        r["leaderShown"]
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
        and done["btnBg"] == "rgb(26, 26, 26)"
        and done["btnColor"] == "rgb(255, 255, 255)"
        and done["state"] == "done"
        and done["stateColor"] == "rgb(138, 28, 28)"
        and done["inMargin"]
        and done["cardBg"] == "rgba(0, 0, 0, 0)"
        and done["cardShadow"] == "none"
        and done["cardRadius"] == "0px"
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
                paper: cs.getPropertyValue('--paper').trim(), ink: cs.getPropertyValue('--ink').trim(),
                accent: cs.getPropertyValue('--accent').trim(),
                btnBg: b.backgroundColor, btnColor: b.color,
                saveBg: bar.backgroundColor, barBg: foot.backgroundColor
            };
        }"""
    )
    ctx.close()
    palette_ok = (
        light["paper"] == "#fbfaf6" and light["ink"] == "#1a1a1a" and light["muted"] == "#5a5650"
        and light["rule"] == "#cfc8bb" and light["accent"] == "#8a1c1c" and light["bar"] == "#ffffff"
        and light["serif"] == '"Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif'
        and light["nastaliq"] == '"Noto Nastaliq Urdu", serif'
        and light["bodyBg"] == "rgb(251, 250, 246)" and light["bodyColor"] == "rgb(26, 26, 26)"
        and "Noto Nastaliq Urdu" in light["urFont"] and "Iowan Old Style" in light["enFont"]
        and dark["paper"] == "#161513" and dark["ink"] == "#ece8df" and dark["accent"] == "#e08a7a"
        and dark["btnBg"] == "rgb(236, 232, 223)" and dark["btnColor"] == "rgb(22, 21, 19)"
        and dark["saveBg"] == "rgb(236, 232, 223)" and dark["barBg"] == "rgb(28, 26, 22)"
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


def run_console_check(browser, site_base: str, shots: Path) -> dict:
    if shots.exists():
        shutil.rmtree(shots)
    shots.mkdir(parents=True, exist_ok=True)
    checks = []
    screenshots = []
    for width, height in ((390, 844), (1280, 900)):
        ctx = browser.new_context(viewport={"width": width, "height": height})
        page = ctx.new_page()
        errors = []
        outside = []
        bad_responses = []
        page.on("console", lambda msg, errors=errors: errors.append(f"console {msg.type}: {msg.text}") if msg.type == "error" else None)
        page.on("pageerror", lambda err, errors=errors: errors.append("pageerror: " + str(err)))
        page.on("request", lambda req, outside=outside, base=site_base: outside.append(req.url) if not req.url.startswith(base) and not req.url.startswith("data:") else None)
        page.on("response", lambda res, bad_responses=bad_responses: bad_responses.append(f"{res.status} {res.url}") if res.status >= 400 else None)

        font_ok = {}
        pages = [("start", "/index.html")] + [(t["slug"], f"/{t['slug']}/index.html") for t in TASKS]
        for name, path in pages:
            page.goto(site_base + path, wait_until="networkidle")
            font_ok[name] = bool(page.evaluate("document.fonts.ready.then(function(){ return document.fonts.check('16px \"Noto Nastaliq Urdu\"'); })"))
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
        checks.append({
            "width": width,
            "errors": errors,
            "outside_requests": sorted(set(outside)),
            "bad_responses": sorted(set(bad_responses)),
            "font_loaded": font_ok,
        })
        ctx.close()
    return {
        "ok": all(
            not c["errors"] and not c["outside_requests"] and not c["bad_responses"] and all(c["font_loaded"].values())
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
            browser.close()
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
        "console": console,
    }
    print(json.dumps(result, ensure_ascii=False))
    ok = (
        filename.get("ok")
        and tab.get("ok")
        and ui.get("ok")
        and layout.get("ok")
        and redesign.get("ok")
        and console.get("ok")
        and all(t.get("ok") and t.get("howto_ok") and t.get("load_ok") for t in exports.values())
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
