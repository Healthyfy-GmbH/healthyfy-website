#!/usr/bin/env python3
"""404.html must work wherever GitHub Pages shows it, with no network calls.

Usage: PLAYWRIGHT_BROWSERS_PATH=... python3 scripts/check_404.py <docs_dir>
Serves docs/ through Playwright request routing under two fake origins:
  https://healthyfy-gmbh.github.io/healthyfy-website/  (project site, subpath)
  https://www.healthyfy.io/                            (custom domain, root)
and opens an unknown, nested URL on each, answered with 404.html (as GH Pages does).
Checks: every same-origin asset is served from docs/ (misses from Firefox's
speculative preloader, made before <base> is set, are listed separately and are
only accepted when the same asset then loads from the site root), no request
leaves the origin, the DE/EN home links resolve to the site root and the EN home,
and both targets exist in docs/. Exit 1 on any failure.
"""
import json
import mimetypes
import os
import sys
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

SITES = {"github-subpath": ("https://healthyfy-gmbh.github.io", "/healthyfy-website/"),
         "custom-domain": ("https://www.healthyfy.io", "/")}


def main(docs):
    out, ok = {}, True
    with sync_playwright() as p:
        b = getattr(p, os.environ.get("VC_ENGINE", "firefox")).launch()
        for name, (origin, root) in SITES.items():
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            res = {"served": 0, "served_paths": [], "missing": [], "external": []}

            def handle(route, _request=None, origin=origin, root=root, res=res):
                # Playwright passes (route, request) to two-argument handlers
                url = route.request.url
                if not url.startswith(origin + "/"):
                    res["external"].append(url)
                    return route.abort()
                path = unquote(urlsplit(url).path)
                if not path.startswith(root):
                    res["missing"].append(path)
                    return route.fulfill(status=404, body="outside site root")
                rel = path[len(root):]
                f = os.path.join(docs, rel)
                if rel == "" or rel.endswith("/"):
                    f = os.path.join(f, "index.html")
                if os.path.isfile(f):
                    res["served"] += 1
                    res["served_paths"].append(path)
                    ctype = mimetypes.guess_type(f)[0] or "application/octet-stream"
                    with open(f, "rb") as fh:
                        return route.fulfill(status=200, body=fh.read(), content_type=ctype)
                if route.request.resource_type == "document":
                    with open(os.path.join(docs, "404.html"), "rb") as fh:
                        return route.fulfill(status=404, body=fh.read(), content_type="text/html")
                res["missing"].append(path)
                return route.fulfill(status=404, body="")

            ctx.route("**/*", handle)
            pg = ctx.new_page()
            pg.goto(origin + root + "gibt-es-nicht/tief/verschachtelt/", wait_until="load", timeout=30000)
            pg.wait_for_timeout(1500)
            res["title"] = pg.title()
            res["base"] = pg.evaluate("document.baseURI")
            res["home_link"] = pg.evaluate(
                "Array.from(document.querySelectorAll('a.footerlink')).find(a=>/Startseite/.test(a.textContent)).href")
            res["en_link"] = pg.evaluate(
                "Array.from(document.querySelectorAll('a.footerlink')).find(a=>/English/.test(a.textContent)).href")
            res["stylesheet_applied"] = pg.evaluate("document.styleSheets.length > 0 && "
                                                    "getComputedStyle(document.querySelector('.navbar')).position !== 'static'")
            want_home, want_en = origin + root, origin + root + "en/"
            # Firefox's speculative preloader fetches head/body assets relative to the
            # 404 URL before the inline script has set <base>; those requests 404 and
            # are then loaded correctly from the root. Only a miss without that
            # correct follow-up load is a real failure.
            bogus = root + "gibt-es-nicht/tief/verschachtelt/"
            res["speculative_misses"] = [m for m in res["missing"]
                                         if m.startswith(bogus) and root + m[len(bogus):] in res["served_paths"]]
            res["missing"] = [m for m in res["missing"] if m not in res["speculative_misses"]]
            del res["served_paths"]
            checks = [res["title"].startswith("Seite nicht gefunden"), res["base"] == want_home,
                      res["home_link"] == want_home, res["en_link"] == want_en,
                      not res["missing"], not res["external"], res["served"] > 5,
                      os.path.isfile(os.path.join(docs, "index.html")),
                      os.path.isfile(os.path.join(docs, "en", "index.html"))]
            res["pass"] = all(checks)
            ok &= res["pass"]
            out[name] = res
            ctx.close()
        b.close()
    print(json.dumps(out, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
