#!/usr/bin/env python3
"""Every integrity="" on a local <script>/<link> must match the file. Exit 1 on mismatch.
Usage: python3 scripts/check_sri.py <docs_dir>"""
import base64, glob, hashlib, html, os, re, sys
docs = sys.argv[1]; n = bad = 0
for f in glob.glob(os.path.join(docs, "**/index.html"), recursive=True) + glob.glob(os.path.join(docs, "404.html")):
    s = open(f, encoding="utf-8").read()
    for tag in re.findall(r'<(?:script|link)[^>]*integrity="[^"]*"[^>]*>', s):
        src = re.search(r'(?:src|href)="([^"]*)"', tag).group(1)
        if src.startswith("http"):
            continue
        alg, want = re.search(r'integrity="([^"]*)"', tag).group(1).split("-", 1)
        path = os.path.normpath(os.path.join(os.path.dirname(f), html.unescape(src).split("?")[0]))
        got = base64.b64encode(hashlib.new(alg, open(path, "rb").read()).digest()).decode()
        n += 1
        if got != want:
            bad += 1; print("SRI MISMATCH", f, src)
print("SRI checked", n, "mismatch", bad)
sys.exit(1 if bad or n == 0 else 0)
