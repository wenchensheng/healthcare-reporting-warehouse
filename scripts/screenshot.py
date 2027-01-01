"""Serve docs/ locally, drive the site in headless Chrome, fail on JS errors, save screenshots to images/.

Usage: python scripts/screenshot.py [--chrome /usr/bin/google-chrome]
Requires: pip install -r requirements-dev.txt (and `python -m playwright install chromium`, or pass --chrome).
Checks: no page errors or console errors at desktop (1280x900) and phone (390x844); every tab renders;
10 report cards with charts; dictionary search filters results and highlights matches.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "images"
VIEWPORTS = {"desktop": {"width": 1280, "height": 900}, "phone": {"width": 390, "height": 844}}


def serve(port: int):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / "docs"))
    http.server.SimpleHTTPRequestHandler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def check(cond: bool, msg: str, failures: list[str]):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        failures.append(msg)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome", help="path to a Chrome/Chromium executable")
    ap.add_argument("--port", type=int, default=8781)
    args = ap.parse_args()
    IMAGES.mkdir(exist_ok=True)
    srv = serve(args.port)
    base = f"http://127.0.0.1:{args.port}/index.html"
    errors: list[str] = []
    failures: list[str] = []
    try:
        with sync_playwright() as p:
            launch = {"args": ["--disable-gpu", "--no-sandbox"]}
            if args.chrome:
                launch["executable_path"] = args.chrome
            browser = p.chromium.launch(**launch)
            for vp_name, vp in VIEWPORTS.items():
                print(f"[{vp_name} {vp['width']}x{vp['height']}]")
                ctx = browser.new_context(viewport=vp, device_scale_factor=2 if vp_name == "phone" else 1,
                                          is_mobile=vp_name == "phone", has_touch=vp_name == "phone")
                page = ctx.new_page()
                page.on("pageerror", lambda e, name=vp_name: errors.append(f"{name} pageerror: {e}"))
                page.on("console", lambda m, name=vp_name: errors.append(f"{name} console.{m.type}: {m.text}") if m.type == "error" else None)
                page.goto(base + "#overview", wait_until="networkidle")
                page.wait_for_selector("body[data-ready='1']", timeout=15000)
                check(page.locator("#kpis .kpi").count() == 8, "overview shows 8 KPI tiles", failures)
                page.screenshot(path=str(IMAGES / f"{vp_name}_overview.png"))

                page.goto(base + "#reports")
                page.wait_for_timeout(200)
                n_cards = page.locator("#report-cards article.report").count()
                n_charts = page.locator("#report-cards .chart svg").count()
                check(n_cards == 10 and n_charts == 10, f"report gallery: {n_cards} cards, {n_charts} charts", failures)
                page.screenshot(path=str(IMAGES / f"{vp_name}_reports.png"))
                card = page.locator("#r06_denials_by_payer_reason")
                card.locator("summary", has_text="SQL").click()
                card.scroll_into_view_if_needed()
                card.screenshot(path=str(IMAGES / f"{vp_name}_report_card_denials.png"))

                page.goto(base + "#dictionary")
                page.wait_for_timeout(150)
                before = page.locator("#dict-results tbody tr").count()
                page.fill("#dict-search", "denial")
                page.wait_for_timeout(150)
                after = page.locator("#dict-results tbody tr").count()
                marks = page.locator("#dict-results mark").count()
                count_text = page.inner_text("#dict-count")
                check(0 < after < before and marks > 0, f"dictionary search 'denial': {before} -> {after} rows, {marks} highlights ({count_text})", failures)
                check("q=denial" in page.url, "search term is kept in the URL", failures)
                page.screenshot(path=str(IMAGES / f"{vp_name}_dictionary_search.png"))
                page.fill("#dict-search", "zzzz-no-match")
                page.wait_for_timeout(100)
                check("No tables or columns match" in page.inner_text("#dict-results"), "empty search shows a no-match message", failures)
                page.fill("#dict-search", "")
                page.click("[data-layer='fact']")
                n_fact = page.locator("#dict-results article").count()
                check(n_fact == 3, f"layer filter 'Facts' shows {n_fact} tables", failures)
                page.goto(base + "#dictionary?q=scd")
                page.wait_for_timeout(150)
                check(page.input_value("#dict-search") == "scd", "deep link #dictionary?q=scd fills the search box", failures)

                page.goto(base + "#erd")
                page.wait_for_timeout(300)
                loaded = page.evaluate("document.getElementById('erd-img').naturalWidth > 0")
                check(loaded, "ERD image loads", failures)
                page.screenshot(path=str(IMAGES / f"{vp_name}_erd.png"))

                page.goto(base + "#quality")
                page.wait_for_timeout(150)
                n_pass = page.locator("#checks .badge:not(.fail)").count()
                check(n_pass == 6, f"data quality tab: {n_pass}/6 checks pass", failures)
                page.screenshot(path=str(IMAGES / f"{vp_name}_quality.png"))
                ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    try:
        combine()
    except Exception as exc:  # Pillow is optional
        print(f"(skipped combined image: {exc})")
    if errors:
        print("JS errors:\n  " + "\n  ".join(errors))
    print("no JS errors" if not errors else f"{len(errors)} JS errors")
    return 1 if errors or failures else 0


def combine():
    from PIL import Image, ImageDraw

    desk = [Image.open(IMAGES / f"desktop_{n}.png") for n in ("overview", "reports", "dictionary_search", "erd")]
    phone = [Image.open(IMAGES / f"phone_{n}.png") for n in ("overview", "reports", "dictionary_search", "quality")]
    dw = 640
    desk = [im.resize((dw, int(im.height * dw / im.width))) for im in desk]
    ph = desk[0].height * 2 + 20
    phone = [im.resize((int(im.width * ph / im.height), ph)) for im in phone]
    pad = 20
    width = pad + (dw + pad) * 2 + sum(im.width + pad for im in phone)
    height = pad + ph + pad + 30
    canvas = Image.new("RGB", (width, height), "#e2e8f0")
    draw = ImageDraw.Draw(canvas)
    for i, im in enumerate(desk):
        canvas.paste(im, (pad + (i % 2) * (dw + pad), pad + 30 + (i // 2) * (im.height + 20)))
    x = pad + (dw + pad) * 2
    for im in phone:
        canvas.paste(im, (x, pad + 30))
        x += im.width + pad
    draw.text((pad, 10), "Desktop 1280x900", fill="#0f172a")
    draw.text((pad + (dw + pad) * 2, 10), "Phone 390x844", fill="#0f172a")
    canvas.save(IMAGES / "site_screens.png", optimize=True)
    print(f"[combined] images/site_screens.png {canvas.size}")


if __name__ == "__main__":
    sys.exit(main())
