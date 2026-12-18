#!/usr/bin/env python3
"""Local link/asset checker against a running server (python -m http.server).

Usage: python3 scripts/check_site.py <base_url> <docs_dir>
Crawls every docs/**/index.html (and docs/404.html) via HTTP, checks every local href/src/srcset
and every url() inside local CSS. Exit 1 if a page is not 200 or a local
reference is broken (except KNOWN_DEAD_ON_LIVE, which are 404 on live too),
or if a page or local CSS still references Google Fonts hosts.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit, unquote

# Pages linked from the Webflow site that return 404 on live too (checked 18.12).
KNOWN_DEAD_ON_LIVE = {"/features/", "/teste-unsere-app/", "/so-gehts/",
                      "/en/features/", "/en/teste-unsere-app/", "/en/so-gehts/"}
ATTR = re.compile(r'\s(?:href|src|data-src)="([^"]*)"', re.I)
SRCSET = re.compile(r'\ssrcset="([^"]*)"', re.I)
GOOGLE_FONTS = re.compile(r"fonts\.(?:googleapis|gstatic)\.com|ajax\.googleapis\.com", re.I)
CSSURL = re.compile(r'url\(\s*(?:"([^"]+)"|\'([^\']+)\'|([^)\s]+))\s*\)')


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception as e:  # noqa
        return repr(e), b""


def main(base, docs):
    host = urlsplit(base).netloc
    pages = []
    for root, _d, files in os.walk(docs):
        if "index.html" in files:
            p = "/" + os.path.relpath(root, docs).replace(os.sep, "/") + "/"
            pages.append("/" if p == "/./" else p)
    pages.sort()
    # GitHub Pages 404 page; its links are written relative to the site root
    if os.path.exists(os.path.join(docs, "404.html")):
        pages.append("/404.html")
    result = {"pages": {}, "broken": [], "known_dead_on_live": [], "checked_refs": 0, "google_font_refs": []}
    seen = {}
    css_files = set()
    for p in pages:
        st, body = get(base + p)
        result["pages"][p] = st
        html = body.decode("utf-8", "replace")
        if GOOGLE_FONTS.search(html):  # DSGVO: fonts must be self-hosted
            result["google_font_refs"].append(p)
        refs = ATTR.findall(html)
        for s in SRCSET.findall(html):
            refs += [i.strip().split()[0] for i in s.split(",") if i.strip()]
        for ref in refs:
            if not ref or ref.startswith(("mailto:", "tel:", "javascript:", "data:", "#")):
                continue
            absu = urljoin(base + p, ref)
            sp = urlsplit(absu)
            if sp.netloc != host:
                continue
            key = sp.path
            if key not in seen:
                seen[key] = get(base + key)[0]
                result["checked_refs"] += 1
            if key.endswith(".css"):
                css_files.add(key)
            if seen[key] != 200:
                bucket = "known_dead_on_live" if key in KNOWN_DEAD_ON_LIVE else "broken"
                result[bucket].append({"page": p, "ref": ref, "status": seen[key]})
    for css in sorted(css_files):
        st, body = get(base + css)
        if GOOGLE_FONTS.search(body.decode("utf-8", "replace")):
            result["google_font_refs"].append(css)
        for groups in CSSURL.findall(body.decode("utf-8", "replace")):
            ref = next(g for g in groups if g)
            if ref.startswith(("data:", "http", "#")):
                continue
            key = urlsplit(urljoin(base + css, ref.replace(" ", "%20"))).path
            if key not in seen:
                seen[key] = get(base + key)[0]
                result["checked_refs"] += 1
            if seen[key] != 200:
                bucket = "known_dead_on_live" if key in KNOWN_DEAD_ON_LIVE else "broken"
                result[bucket].append({"page": css, "ref": unquote(ref), "status": seen[key]})
    bad_pages = {k: v for k, v in result["pages"].items() if v != 200}
    result["summary"] = {"pages_total": len(pages), "pages_not_200": bad_pages,
                         "broken_total": len(result["broken"]),
                         "known_dead_on_live_total": len(result["known_dead_on_live"]),
                         "google_font_refs_total": len(result["google_font_refs"])}
    print(json.dumps(result, indent=1))
    return 1 if (bad_pages or result["broken"] or result["google_font_refs"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1].rstrip("/"), sys.argv[2]))
