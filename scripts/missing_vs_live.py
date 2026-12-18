#!/usr/bin/env python3
"""Read-only: fetch live healthyfy.io pages, list Webflow CDN files not in the backup.
Usage: python3 scripts/missing_vs_live.py <backup_dir>"""
import html, json, os, re, sys, urllib.request
from urllib.parse import unquote
PAGES = ["", "campus", "datenschutzbestimmungen", "impressum", "luna-app", "partner-werden",
         "therapiebegleitung", "uber-uns", "uber-uns-old", "wissenschaft-wirksamkeit"]
PAGES += ["en" + ("/" + p if p else "") for p in PAGES]
ID = "645bd98866f68971500fdf9e"
B = os.path.join(sys.argv[1], "cdn.prod.website-files.com", ID)
def get(u):
    r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(r, timeout=20) as f:
        return f.status, f.read().decode("utf-8", "replace")
urls, status = set(), {}
for p in PAGES:
    st, h = get("https://www.healthyfy.io/" + p)
    status["/" + p] = st
    urls.update(re.findall(r'https://cdn\.prod\.website-files\.com/[^"\'\s,]+', html.unescape(h)))
missing, other = [], []
for u in sorted(urls):
    path = unquote(u.split("cdn.prod.website-files.com/", 1)[1].split("?")[0])
    if not path.startswith(ID + "/"):
        other.append(u); continue
    rel = path[len(ID) + 1:]
    while rel and not os.path.exists(os.path.join(B, rel)) and rel.endswith(")") and rel.count(")") > rel.count("("):
        rel = rel[:-1]  # css url(...) closing paren
    if not os.path.exists(os.path.join(B, rel)):
        missing.append(u)
print(json.dumps({"live_status": status, "cdn_urls_on_live": len(urls),
                  "missing_in_backup": missing, "non_site_cdn_urls": other}, indent=1))
