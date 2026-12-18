# healthyfy.io – static site (Webflow export)

`docs/` is the complete static site, ready for GitHub Pages ("Deploy from branch", folder `/docs`).
Nothing has been published yet. No remote, no CNAME, no DNS changes.

## Rebuild

```
python3 scripts/build.py <webflow-mirror-dir> <vendor-dir> docs
```

- `<webflow-mirror-dir>` is the wget mirror (`www.healthyfy.io/`, `cdn.prod.website-files.com/`) from 18.12.2026.
- `<vendor-dir>` holds `jquery-3.5.1.min.dc5e7f18c8.js` (from Webflow's cloudfront) and `webfont.js` (Google). Both are already copied to `docs/assets/vendor/`.

## URL scheme

Every page is `<slug>/index.html`, for example `docs/campus/index.html` → `/campus/`, and `docs/en/campus/index.html` → `/en/campus/`.
This works the same way in `python -m http.server` and on GitHub Pages. GitHub Pages redirects the old Webflow URL `/campus` to `/campus/` with a 301, so existing links keep working.
Internal links are relative and have no `.html`. hreflang links (x-default/de/en) are absolute on `https://www.healthyfy.io/...`.

## Checks

```
python3 -m http.server 8471 --bind 127.0.0.1 -d docs &
python3 scripts/check_site.py http://127.0.0.1:8471 docs   # pages 200 + every local href/src/srcset/css url()
python3 scripts/check_sri.py docs                          # integrity hashes match local files
python3 scripts/missing_vs_live.py <mirror-dir>            # read-only: live CDN files missing from the backup
PLAYWRIGHT_BROWSERS_PATH=... python3 scripts/visual_check.py http://127.0.0.1:8471 https://www.healthyfy.io <out>
```

## Still external at runtime

- Google Fonts (Inconsolata), loaded via `webfont.js`.
- Social links and mailto links.
- `webflow.js` stays local. The site needs it for the nav, dropdowns, sliders and IX2 animations. It only contains dormant Webflow code (the badge is shown only with `data-wf-status`, which these pages don't have, and there are no forms).
