#!/usr/bin/env python3
"""Build a clean static healthyfy.io from the Webflow wget mirror.

Usage: python3 scripts/build.py <backup_dir> <vendor_dir> <out_dir>

- backup_dir: mirror with www.healthyfy.io/ and cdn.prod.website-files.com/
- vendor_dir: jquery-3.5.1.min.dc5e7f18c8.js + fonts/ (Inconsolata woff2 + CSS +
              OFL.txt, self-hosted so no page calls Google; repo copy: vendor/)
- out_dir:    output (docs/ for GitHub Pages "deploy from /docs")

URL scheme: every page becomes <slug>/index.html so /campus/ works the same in
`python -m http.server` and on GitHub Pages (GH Pages 301s /campus -> /campus/,
so old Webflow URLs keep working). Internal links are written relative, SEO
links (hreflang, canonical, og:url) absolute on https://www.healthyfy.io.
The backup is only read, never modified.

Also writes 404.html (GitHub Pages serves it for every unknown path, at any
depth): Impressum header/footer, DE text, links to DE and EN home. An inline
script sets <base> to the site root (/<repo>/ on *.github.io, / on a custom
domain), so the relative links work wherever the 404 is shown.
"""
import html as htmllib
import json
import os
import posixpath
import re
import shutil
import sys
from urllib.parse import quote, unquote, urlsplit

SITE = "https://www.healthyfy.io"
WF_ID = "645bd98866f68971500fdf9e"
CDN_DIR = f"cdn.prod.website-files.com/{WF_ID}"
HOST_DIR = "www.healthyfy.io"
# Links that point to pages Webflow itself does not serve (404 on live, 18.12).
KNOWN_DEAD_ON_LIVE = {"/features/", "/teste-unsere-app/"}
NOT_IN_SITEMAP = {"/uber-uns-old/", "/en/uber-uns-old/"}

ATTR_RE = re.compile(r'(\s(?:href|src|srcset|data-src|content)=)"([^"]*)"', re.I)
LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.I)
# Webflow's default contact link carries a form-builder subject; drop it.
WEBFLOW_MAILTO_SUBJECT = "?subject=Webflow%20Email"
GOOGLE_FONT_HOSTS = ("fonts.googleapis.com", "fonts.gstatic.com")
WEBFONT_RE = re.compile(
    r'<script src="https://ajax\.googleapis\.com/ajax/libs/webfont/[^"]*webfont\.js" type="text/javascript"></script>'
    r'<script type="text/javascript">WebFont\.load\(\{\s*google:\s*\{\s*families:\s*\["Inconsolata:400,700"\]\s*\}\}\);</script>')
NOT_FOUND_TEMPLATE = "www.healthyfy.io/impressum.html"
NOT_FOUND_BASE_JS = (
    "<script>(function(){var p=location.pathname.split('/'),b='/';"
    "if(/\\.github\\.io$/.test(location.hostname)&&p.length>2&&p[1])b='/'+p[1]+'/';"
    "var e=document.createElement('base');e.href=b;document.head.appendChild(e);})();</script>")
NOT_FOUND_CONTENT = (
    '<section class="section-top datenshutz"><div class="content"><div class="block-top impressum">'
    '<div class="div-block-17 label"><div class="label-tag">Fehler 404</div></div>'
    '<h1 class="heading-top impressum">Seite nicht gefunden</h1></div></div></section>'
    '<div class="section bg"><div class="content"><div class="paragraph-margin-3"><div class="paragraph-42">'
    'Die aufgerufene Seite gibt es nicht (mehr). Vielleicht hat sich die Adresse geändert.</div></div>'
    '<div class="paragraph-margin-3"><div class="paragraph-42">'
    '<a href="./" class="footerlink">Zur Startseite</a> &middot; '
    '<a href="en/" hreflang="en" class="footerlink">English homepage</a></div></div></div></div>')


def page_url(mirror_rel):
    """www.healthyfy.io/en/campus.html -> /en/campus/"""
    p = mirror_rel[len(HOST_DIR) + 1:]
    if p == "index.html":
        return "/"
    if p.endswith(".html"):
        p = p[:-5]
    if p.endswith("/index"):
        p = p[:-6]
    return "/" + p.strip("/") + "/"


def url_to_out(url):
    return url.lstrip("/") + "index.html"


def rel(from_url, target):
    """Relative link from page URL dir to a site path (both start with /)."""
    r = posixpath.relpath(target, from_url.rstrip("/") or "/")
    if target.endswith("/") and not r.endswith("/"):
        r = (r + "/") if r != "." else "./"
    return r


def install_homepage(out):
    """Keep the Luna homepage when rebuilding the remaining Webflow pages."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "homepage")
    shutil.copyfile(os.path.join(src, "index.html"), os.path.join(out, "index.html"))
    assets = os.path.join("assets", "healthyfy-luna")
    shutil.copytree(os.path.join(src, assets), os.path.join(out, assets), dirs_exist_ok=True)


class Builder:
    def __init__(self, backup, vendor, out):
        self.backup, self.vendor, self.out = backup, vendor, out
        self.pages = {}
        self.unresolved = []  # (page, ref)
        self.rewrites = 0

    def resolve(self, page_mirror, ref):
        """Return ('page'|'asset'|'ext', site_path_or_url, fragment)."""
        ref = ref.strip()
        if not ref or ref.startswith(("mailto:", "tel:", "#", "data:", "javascript:")):
            return ("ext", ref, "")
        # Webflow bug on live: href="https://en/partner-werden#x"
        if ref.startswith("https://en/"):
            ref = SITE + "/en/" + ref[len("https://en/"):]
        if ref.startswith("//"):
            ref = "https:" + ref
        if urlsplit(ref).netloc.lower() in GOOGLE_FONT_HOSTS:
            return ("ext", ref, "")
        sp = urlsplit(ref)
        frag = ("#" + sp.fragment) if sp.fragment else ""
        if sp.scheme in ("http", "https"):
            host = sp.netloc.lower()
            if host in ("www.healthyfy.io", "healthyfy.io"):
                path = sp.path or "/"
                if path == "/":
                    return ("page", "/", frag)
                if path.startswith("/" + CDN_DIR):
                    return ("asset", "/assets" + path[len(CDN_DIR) + 1:], frag)
                return ("page", "/" + path.strip("/").removesuffix(".html") + "/", frag)
            if host == "cdn.prod.website-files.com" and sp.path.startswith("/" + WF_ID + "/"):
                return ("asset", "/assets/" + sp.path[len(WF_ID) + 2:], frag)
            return ("ext", ref, "")
        # relative (wget --convert-links output)
        joined = posixpath.normpath(posixpath.join(posixpath.dirname(page_mirror), unquote(sp.path)))
        if joined.startswith(CDN_DIR + "/"):
            return ("asset", "/assets/" + joined[len(CDN_DIR) + 1:], frag)
        if joined.startswith(HOST_DIR) and (joined.endswith(".html") or joined == HOST_DIR):
            if joined == HOST_DIR:
                return ("page", "/", frag)
            return ("page", page_url(joined), frag)
        if not sp.path:
            return ("ext", ref, "")
        return ("unknown", ref, frag)

    def fix_ref(self, page_mirror, purl, ref, absolute=False):
        orig = ref
        # wget writes spaces in file names as the HTML entity &#32;
        kind, target, frag = self.resolve(page_mirror, htmllib.unescape(ref))
        if kind == "ext":
            return orig
        if kind == "unknown":
            self.unresolved.append((purl, orig))
            return orig
        self.rewrites += 1
        if kind == "asset":
            enc = quote(target, safe="/()")
            return (SITE + enc) if absolute else rel(purl, enc)
        return (SITE + target + frag) if absolute else (rel(purl, target) + frag)

    def process_html(self, page_mirror, html, purl=None):
        purl = purl or page_url(page_mirror)

        # SEO <link> tags first: hreflang/canonical must stay absolute.
        def link_tag(m):
            tag = m.group(0)
            low = tag.lower()
            if 'rel="alternate"' in low or 'rel="canonical"' in low:
                return re.sub(r'href="([^"]*)"',
                              lambda h: 'href="%s"' % self.fix_ref(page_mirror, purl, h.group(1), absolute=True),
                              tag)
            if 'rel="preconnect"' in low and ("website-files.com" in low or any(h in low for h in GOOGLE_FONT_HOSTS)):
                return ""
            if 'rel="stylesheet"' in low:
                # wget --convert-links rewrote url() inside the CSS, so Webflow's
                # SRI hash no longer matches and browsers would block the CSS.
                tag = re.sub(r'\s(?:integrity|crossorigin)="[^"]*"', "", tag)
            return tag
        html = LINK_TAG_RE.sub(link_tag, html)
        # protect the already-absolute SEO tags from the generic relative pass
        protected = []
        def protect(m):
            low = m.group(0).lower()
            if 'rel="alternate"' in low or 'rel="canonical"' in low:
                protected.append(m.group(0))
                return "\x00SEO%d\x00" % (len(protected) - 1)
            return m.group(0)
        html = LINK_TAG_RE.sub(protect, html)

        def attr(m):
            prefix, val = m.group(1), m.group(2)
            name = prefix.strip().rstrip("=").lower()
            if name == "content":
                # only og:image / twitter:image style absolute asset urls
                if "website-files.com" in val or val.startswith("../"):
                    return '%s"%s"' % (prefix, self.fix_ref(page_mirror, purl, val, absolute=True))
                return m.group(0)
            if name == "srcset":
                parts = []
                for item in val.split(","):
                    bits = item.strip().split()
                    if not bits:
                        continue
                    bits[0] = self.fix_ref(page_mirror, purl, bits[0])
                    parts.append(" ".join(bits))
                return '%s"%s"' % (prefix, ", ".join(parts))
            return '%s"%s"' % (prefix, self.fix_ref(page_mirror, purl, val))
        html = ATTR_RE.sub(attr, html)
        html = re.sub("\x00SEO(\\d+)\x00", lambda m: protected[int(m.group(1))], html)

        # third-party Webflow-hosted scripts -> local copies
        html = re.sub(r'src="https://d3e54v103j8qbb\.cloudfront\.net/js/jquery-3\.5\.1\.min\.dc5e7f18c8\.js\?site=[^"]*"',
                      'src="%s"' % rel(purl, "/assets/vendor/jquery-3.5.1.min.dc5e7f18c8.js"), html)
        # Google Fonts loader -> self-hosted Inconsolata (DSGVO: no request to Google)
        html, n = WEBFONT_RE.subn(
            '<link href="%s" rel="stylesheet" type="text/css"/>' % rel(purl, "/assets/fonts/inconsolata.css"), html)
        if n != 1:
            raise SystemExit("%s: expected exactly one WebFont.load block, found %d" % (page_mirror, n))
        html = html.replace("mailto:info@healthyfy.io" + WEBFLOW_MAILTO_SUBJECT, "mailto:info@healthyfy.io")
        # Webflow badge: never shown without data-wf-status, keep a hard guard anyway.
        html = html.replace("</head>", "<style>.w-webflow-badge{display:none!important}</style></head>", 1)
        return html, purl

    def build_404(self):
        """404.html from the Impressum page, links written as if it lived at /."""
        with open(os.path.join(self.backup, NOT_FOUND_TEMPLATE), encoding="utf-8") as fh:
            src = fh.read()
        html, _ = self.process_html(NOT_FOUND_TEMPLATE, src, purl="/")
        start = html.index('<section class="section-top datenshutz">')
        end = html.index('<section ', start + 1)
        while 'class="section-footer' not in html[end:html.index(">", end)]:
            end = html.index('<section ', end + 1)
        html = html[:start] + NOT_FOUND_CONTENT + html[end:]
        html = re.sub(r"<title>[^<]*</title>", "<title>Seite nicht gefunden | Healthyfy</title>", html, count=1)
        html = re.sub(r'<link rel="(?:alternate|canonical)"[^>]*>', "", html)
        html = re.sub(r'<meta content="[^"]*" (?:property="og:title"|name="twitter:title")/>', "", html)
        html = html.replace('<meta charset="utf-8"/>', '<meta charset="utf-8"/>' + NOT_FOUND_BASE_JS, 1)
        # language switch: DE -> home, EN -> EN home
        html = re.sub(r'(<a hreflang="de" href=")[^"]*"( aria-current="page")?', r'\1./"', html)
        html = re.sub(r'(<a hreflang="en" href=")[^"]*"', r'\1en/"', html)
        html = html.replace(" w--current", "").replace(' aria-current="page"', "")
        html = html.replace('href="impressum/" class="current-locale', 'href="./" class="current-locale')
        if 'name="robots"' not in html:
            html = html.replace("</head>", '<meta name="robots" content="noindex"></head>', 1)
        with open(os.path.join(self.out, "404.html"), "w", encoding="utf-8") as fh:
            fh.write(html)

    def run(self):
        if os.path.exists(self.out):
            shutil.rmtree(self.out)
        os.makedirs(self.out)
        # assets
        shutil.copytree(os.path.join(self.backup, CDN_DIR), os.path.join(self.out, "assets"))
        os.makedirs(os.path.join(self.out, "assets/vendor"))
        shutil.copy2(os.path.join(self.vendor, "jquery-3.5.1.min.dc5e7f18c8.js"),
                     os.path.join(self.out, "assets/vendor"))
        shutil.copytree(os.path.join(self.vendor, "fonts"), os.path.join(self.out, "assets/fonts"))
        # pages
        for root, _dirs, files in os.walk(os.path.join(self.backup, HOST_DIR)):
            for f in sorted(files):
                if not f.endswith(".html"):
                    continue
                full = os.path.join(root, f)
                mirror_rel = os.path.relpath(full, self.backup)
                with open(full, encoding="utf-8") as fh:
                    html = fh.read()
                html, purl = self.process_html(mirror_rel, html)
                dst = os.path.join(self.out, url_to_out(purl))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "w", encoding="utf-8") as fh:
                    fh.write(html)
                self.pages[purl] = mirror_rel
        self.build_404()
        install_homepage(self.out)
        # GitHub Pages helpers
        open(os.path.join(self.out, ".nojekyll"), "w").close()
        # Custom domain for GitHub Pages (the build wipes docs/, so write it here)
        with open(os.path.join(self.out, "CNAME"), "w") as fh:
            fh.write("www.healthyfy.io\n")
        urls = sorted(u for u in self.pages if u not in NOT_IN_SITEMAP)
        with open(os.path.join(self.out, "sitemap.xml"), "w") as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
            for u in urls:
                fh.write("  <url><loc>%s%s</loc></url>\n" % (SITE, u))
            fh.write("</urlset>\n")
        with open(os.path.join(self.out, "robots.txt"), "w") as fh:
            fh.write("User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % SITE)
        return {"pages": sorted(self.pages), "rewrites": self.rewrites,
                "unresolved": self.unresolved}


if __name__ == "__main__":
    b = Builder(*sys.argv[1:4])
    print(json.dumps(b.run(), indent=1))
