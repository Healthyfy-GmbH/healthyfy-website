#!/usr/bin/env python3
"""Headless screenshots (local vs live) + JS behaviour smoke test.

Usage: PLAYWRIGHT_BROWSERS_PATH=... python3 scripts/visual_check.py <local_base> <live_base> <out_dir>
Live is only read (GET), nothing is submitted.
"""
import json
import os
import sys

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

PAGES = {"de": "/", "en": "/en/"}
LIVE_PATH = {"de": "/", "en": "/en"}


def settle(page):
    # trigger scroll-based Webflow interactions so both sides render fully
    h = page.evaluate("document.body.scrollHeight")
    for y in range(0, h, 600):
        page.evaluate(f"window.scrollTo(0,{y})")
        page.wait_for_timeout(120)
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(1500)


def diff(a, b):
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    w, h = min(ia.width, ib.width), min(ia.height, ib.height)
    d = ImageChops.difference(ia.crop((0, 0, w, h)), ib.crop((0, 0, w, h))).convert("L")
    changed = sum(1 for p in d.getdata() if p > 32)
    return {"size_local": ia.size, "size_live": ib.size,
            "compared_area": [w, h], "pct_pixels_diff_gt32": round(100.0 * changed / (w * h), 3)}


def main(local, live, out):
    os.makedirs(out, exist_ok=True)
    res = {"screens": {}, "console_errors": {}, "failed_requests": {}, "external_hosts": {}, "js": {}}
    with sync_playwright() as p:
        b = getattr(p, os.environ.get("VC_ENGINE", "firefox")).launch()  # chromium crashes in the runner sandbox (GPU process)
        for lang, path in PAGES.items():
            for side, base, pth in (("local", local, path), ("live", live, LIVE_PATH[lang])):
                ctx = b.new_context(viewport={"width": 1440, "height": 900})
                pg = ctx.new_page()
                errs, fails, hosts = [], [], set()
                pg.on("console", lambda m, errs=errs: errs.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e, errs=errs: errs.append("pageerror: %s" % e))
                pg.on("requestfailed", lambda r, fails=fails: fails.append(r.url))
                pg.on("request", lambda r, hosts=hosts: hosts.add(r.url.split("/")[2]))
                pg.goto(base + pth, wait_until="networkidle", timeout=60000)
                settle(pg)
                shot = os.path.join(out, f"{side}-{lang}-1440.png")
                pg.screenshot(path=shot, full_page=True)
                top = os.path.join(out, f"{side}-{lang}-1440-top.png")
                pg.screenshot(path=top)
                key = f"{side}-{lang}"
                res["console_errors"][key] = errs
                res["failed_requests"][key] = fails
                res["external_hosts"][key] = sorted(hosts)
                ctx.close()
            res["screens"][lang] = {
                "full": diff(os.path.join(out, f"local-{lang}-1440.png"), os.path.join(out, f"live-{lang}-1440.png")),
                "top": diff(os.path.join(out, f"local-{lang}-1440-top.png"), os.path.join(out, f"live-{lang}-1440-top.png")),
            }
        # JS behaviour on the local copy (mobile menu, dropdown, slider, language switch)
        ctx = b.new_context(viewport={"width": 390, "height": 844})
        pg = ctx.new_page()
        pg.goto(local + "/", wait_until="networkidle")
        pg.wait_for_timeout(800)
        js = {}
        js["webflow_loaded"] = pg.evaluate("typeof window.Webflow === 'object' || typeof window.Webflow === 'function'")
        js["jquery_loaded"] = pg.evaluate("typeof window.jQuery === 'function'")
        btn = pg.locator(".w-nav-button").first
        btn.click()
        pg.wait_for_timeout(700)
        js["mobile_menu_open_after_click"] = pg.evaluate(
            "!!document.querySelector('.w-nav-button.w--open') || !!document.querySelector('.w-nav-overlay [data-nav-menu-open]')")
        pg.screenshot(path=os.path.join(out, "local-de-390-menu-open.png"))
        ctx.close()
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.goto(local + "/", wait_until="networkidle")
        pg.wait_for_timeout(800)
        dd = pg.locator(".w-dropdown-toggle:visible").first
        if dd.count():
            dd.hover()
            dd.click()
            pg.wait_for_timeout(600)
            js["dropdown_open_after_click"] = pg.evaluate("!!document.querySelector('.w-dropdown-list.w--open')")
        sl = pg.evaluate("document.querySelectorAll('.w-slider').length")
        js["sliders_on_home"] = sl
        if sl:
            js["slider_nav_dots_rendered"] = pg.evaluate("document.querySelectorAll('.w-slider-nav .w-slider-dot').length")
        js["ix2_init"] = pg.evaluate("document.documentElement.className")
        # language switch: both EN links sit in collapsed locale dropdowns, so a plain
        # a[href='en/'] is hidden. Open the visible locale dropdown (via its arrow icon:
        # the toggle also holds a link back to the DE page), then click the visible EN link.
        en = pg.locator("a[hreflang='en']:visible").first
        if not en.count():
            arrow = pg.locator(".dropdown-locale .w-dropdown-toggle:visible .w-icon-dropdown-toggle").first
            arrow.click()
            en.wait_for(state="visible", timeout=5000)
            js["lang_switch_via"] = "locale dropdown"
        else:
            js["lang_switch_via"] = "visible link"
        en.click()
        pg.wait_for_load_state("networkidle")
        js["lang_switch_url"] = pg.url
        js["lang_switch_html_lang"] = pg.evaluate("document.documentElement.lang")
        ctx.close()
        res["js"] = js
        b.close()
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"), sys.argv[2].rstrip("/"), sys.argv[3])
