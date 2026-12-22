# Healthyfy website

[www.healthyfy.io](https://www.healthyfy.io/) is published by GitHub Pages from
`main` under `docs/`. Both the apex and www use HTTPS.

The German homepage lives in `homepage/`. Its CSS, JavaScript, images and fonts
are self-hosted. To update just that page, edit the source, run the following
command at the repository root and commit both the source and published files.

```sh
python3 -c "from scripts.build import install_homepage; install_homepage('docs')"
```

The English site and the remaining pages use the static Webflow export.
A full rebuild installs the German homepage after importing those pages.
Run the checks below before publishing.

## Rebuild

```
python3 scripts/build.py <webflow-mirror-dir> vendor docs
```

- `<webflow-mirror-dir>` is the wget mirror (`www.healthyfy.io/`, `cdn.prod.website-files.com/`) from 18.12.2026.
- `vendor/` (in this repo) holds `jquery-3.5.1.min.dc5e7f18c8.js` (from Webflow's cloudfront) and `fonts/`: Inconsolata as self-hosted woff2 subsets (latin, latin-ext, vietnamese) with `inconsolata.css` and the license `OFL.txt` (SIL Open Font License 1.1). The build copies them to `docs/assets/vendor/` and `docs/assets/fonts/` and replaces Webflow's Google `webfont.js` loader with a local stylesheet, so no page calls `fonts.googleapis.com` or `fonts.gstatic.com`.
- The build removes `?subject=Webflow%20Email` from the `mailto:info@healthyfy.io` links.
- The build writes `docs/404.html` from the Impressum page (same header, footer and styles, German text, links to the DE and EN home pages). GitHub Pages serves it for every unknown path, at any depth. An inline script sets `<base>` to the site root (`/<repo>/` on `*.github.io`, `/` on a custom domain), so its relative links work in both cases. Firefox may first preload a few assets relative to the unknown URL (before `<base>` exists); those requests fail quietly, and the page then loads the same assets from the root.

## URL scheme

Every page is `<slug>/index.html`, for example `docs/campus/index.html` → `/campus/`, and `docs/en/campus/index.html` → `/en/campus/`.
This works the same way in `python -m http.server` and on GitHub Pages. GitHub Pages redirects the old Webflow URL `/campus` to `/campus/` with a 301, so existing links keep working.
Internal links are relative and have no `.html`. hreflang links (x-default/de/en) are absolute on `https://www.healthyfy.io/...`.

## Checks

```
python3 -m http.server 8471 --bind 127.0.0.1 -d docs &
python3 scripts/check_site.py http://127.0.0.1:8471 docs   # pages (incl. 404.html) 200 + every local href/src/srcset/css url(), no Google Fonts refs
python3 scripts/check_sri.py docs                          # integrity hashes match local files
python3 scripts/missing_vs_live.py <mirror-dir>            # read-only: live CDN files missing from the backup
PLAYWRIGHT_BROWSERS_PATH=... python3 scripts/visual_check.py http://127.0.0.1:8471 https://www.healthyfy.io <out>
PLAYWRIGHT_BROWSERS_PATH=... python3 scripts/check_404.py docs   # 404.html under the github.io subpath and at a domain root
```

## Still external at runtime

- Social links and mailto links.
- `webflow.js` stays local. The site needs it for the nav, dropdowns, sliders and IX2 animations. It only contains dormant Webflow code (the badge is shown only with `data-wf-status`, which these pages don't have, and there are no forms).
