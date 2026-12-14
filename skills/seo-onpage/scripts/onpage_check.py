#!/usr/bin/env python3
"""On-page SEO check of one saved HTML page.

Usage:
    python3 onpage_check.py page.html [--url https://shop.example/products/x] [--json]
    cat page.html | python3 onpage_check.py - --url https://shop.example/

--url is the address of the page itself. With it, the check also tells
internal from external links, and whether the canonical and hreflang
point back to this page.

Checks: title, meta description, meta robots, canonical, lang, viewport,
heading outline (H1 count, skipped levels, empty headings), hreflang
(codes, absolute URLs, self reference, x-default), images (alt, width and
height, lazy loading of the first image), links (empty or generic anchor
text, nofollow on internal links), and static weight signals (HTML size,
scripts in <head> without async or defer, stylesheets). Speed itself is
not measured: use PageSpeed Insights or Lighthouse for Core Web Vitals.

Length limits are common guidelines, not rules: Google cuts titles and
descriptions by pixel width. Offline only: never uses the network.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

TITLE_MIN, TITLE_MAX = 30, 60
DESC_MIN, DESC_MAX = 70, 160
HTML_KB_WARN = 500
GENERIC_ANCHORS = {
    "click here", "here", "read more", "more", "learn more", "link", "this page", "en savoir plus",
    "cliquez ici", "ici", "lire la suite", "plus", "voir plus", "hier", "mehr", "aquí", "leer más", "qui",
}
HREFLANG_RE = re.compile(r"^(?:x-default|[a-z]{2,3}(?:-[a-z]{4})?(?:-(?:[a-z]{2}|\d{3}))?)$", re.I)


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.titles, self.descriptions, self.robots, self.canonicals = [], [], [], []
        self.viewport = False
        self.hreflang = []
        self.headings = []  # (level, text)
        self.images = []  # attrs
        self.links = []  # {"href", "text", "rel"}
        self.head_scripts_blocking = 0
        self.scripts = 0
        self.stylesheets = 0
        self.og = set()
        self._in_head = False
        self._title = None
        self._heading = None
        self._link = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "html" and a.get("lang"):
            self.lang = a["lang"]
        elif tag == "head":
            self._in_head = True
        elif tag == "body":
            self._in_head = False
        elif tag == "title":
            self._title = []
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name == "description":
                self.descriptions.append(a.get("content", "").strip())
            elif name in ("robots", "googlebot"):
                self.robots.append(a.get("content", "").lower())
            elif name == "viewport":
                self.viewport = True
            if a.get("property", "").lower().startswith("og:"):
                self.og.add(a["property"].lower())
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonicals.append(a.get("href", "").strip())
            if "alternate" in rel and "hreflang" in a:
                self.hreflang.append((a.get("hreflang", "").strip(), a.get("href", "").strip()))
            if "stylesheet" in rel:
                self.stylesheets += 1
        elif tag == "script":
            if a.get("type", "").lower() in ("application/ld+json", "application/json"):
                return
            self.scripts += 1
            if self._in_head and "src" in a and "async" not in a and "defer" not in a and a.get("type", "").lower() != "module":
                self.head_scripts_blocking += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self._heading = (int(tag[1]), [])
        elif tag == "img":
            self.images.append(a)
            if self._link is not None:
                self._link["text"].append(a.get("alt", ""))
        elif tag == "a" and "href" in a:
            self._link = {"href": a["href"].strip(), "text": [a.get("aria-label", "")], "rel": a.get("rel", "").lower()}

    def handle_endtag(self, tag):
        if tag == "title" and self._title is not None:
            self.titles.append(" ".join("".join(self._title).split()))
            self._title = None
        elif tag == "head":
            self._in_head = False
        elif self._heading and tag == f"h{self._heading[0]}":
            self.headings.append((self._heading[0], " ".join("".join(self._heading[1]).split())))
            self._heading = None
        elif tag == "a" and self._link is not None:
            self._link["text"] = " ".join(" ".join(self._link["text"]).split())
            self.links.append(self._link)
            self._link = None

    def handle_data(self, data):
        if self._title is not None:
            self._title.append(data)
        if self._heading is not None:
            self._heading[1].append(data)
        if self._link is not None:
            self._link["text"].append(data)


def _norm(url):
    p = urlsplit(url)
    path = p.path or "/"
    return f"{p.scheme.lower()}://{p.netloc.lower()}{path}" + (f"?{p.query}" if p.query else "")


def analyse(html, url=None):
    p = Page()
    p.feed(html)
    p.close()
    issues = []

    def add(level, msg):
        issues.append({"level": level, "message": msg})

    # title and description
    if not p.titles or not p.titles[0]:
        add("high", "No <title>.")
    else:
        if len(p.titles) > 1:
            add("medium", f"{len(p.titles)} <title> tags; keep one.")
        n = len(p.titles[0])
        if n < TITLE_MIN:
            add("low", f"Title is short ({n} characters): name the product or page, a key detail and the brand.")
        elif n > TITLE_MAX:
            add("low", f"Title is {n} characters; it may be cut in results (guideline about {TITLE_MAX}).")
    if not p.descriptions or not p.descriptions[0]:
        add("medium", "No meta description.")
    else:
        if len(p.descriptions) > 1:
            add("medium", f"{len(p.descriptions)} meta descriptions; keep one.")
        n = len(p.descriptions[0])
        if n < DESC_MIN:
            add("low", f"Meta description is short ({n} characters).")
        elif n > DESC_MAX:
            add("low", f"Meta description is {n} characters; it may be cut (guideline about {DESC_MAX}).")

    # indexing
    if any("noindex" in r or r.strip() == "none" for r in p.robots):
        add("high", "Meta robots contains noindex: the page asks not to be shown in search results.")
    if not p.canonicals:
        add("medium", "No canonical link.")
    elif len(set(p.canonicals)) > 1:
        add("high", "Several different canonical links; keep one.")
    else:
        c = p.canonicals[0]
        if not c.startswith(("http://", "https://")):
            add("low", "Canonical is not an absolute URL.")
        if url and c and _norm(urljoin(url, c)) != _norm(url):
            add("medium", f"Canonical points to another URL ({c}): check that this page is meant to be a copy of it.")

    # language and mobile
    if not p.lang:
        add("low", "No lang attribute on <html>.")
    if not p.viewport:
        add("medium", "No meta viewport: the page may not display well on phones.")

    # headings
    h1 = [t for lv, t in p.headings if lv == 1]
    if not h1:
        add("medium", "No H1 heading.")
    elif len(h1) > 1:
        add("low", f"{len(h1)} H1 headings; one clear H1 is easier to read.")
    empty = sum(1 for _, t in p.headings if not t)
    if empty:
        add("low", f"{empty} empty heading(s).")
    prev = 0
    skipped = []
    for lv, t in p.headings:
        if prev and lv > prev + 1:
            skipped.append(f"H{prev} -> H{lv}")
        prev = lv
    if skipped:
        add("low", "Heading levels skipped: " + ", ".join(sorted(set(skipped))) + ".")

    # hreflang
    if p.hreflang:
        codes = [c.lower() for c, _ in p.hreflang]
        bad = sorted({c for c in codes if not HREFLANG_RE.match(c)})
        if bad:
            add("medium", "hreflang codes not valid: " + ", ".join(bad) + " (use a language like 'fr' or 'fr-BE').")
        dup = sorted({c for c in codes if codes.count(c) > 1})
        if dup:
            add("medium", "hreflang codes listed twice: " + ", ".join(dup) + ".")
        if any(not h.startswith(("http://", "https://")) for _, h in p.hreflang):
            add("medium", "hreflang links must be absolute URLs.")
        if "x-default" not in codes:
            add("low", "hreflang without x-default.")
        if url and not any(_norm(urljoin(url, h)) == _norm(url) for _, h in p.hreflang):
            add("medium", "hreflang list does not include this page itself.")

    # images
    no_alt = sum(1 for i in p.images if "alt" not in i)
    empty_alt = sum(1 for i in p.images if "alt" in i and not i["alt"].strip())
    no_size = sum(1 for i in p.images if not (i.get("width") and i.get("height")))
    if no_alt:
        add("medium", f"{no_alt} image(s) without an alt attribute: describe product images; use alt=\"\" for decoration only.")
    if no_size:
        add("low", f"{no_size} image(s) without width and height: the layout may jump while loading.")
    if p.images and p.images[0].get("loading", "").lower() == "lazy":
        add("low", "The first image is lazy-loaded; if it is the main visual, load it normally.")

    # links
    host = urlsplit(url).netloc.lower() if url else None
    internal = external = 0
    empty_anchor, generic, nofollow_internal = 0, set(), 0
    for ln in p.links:
        href = ln["href"]
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        target = urlsplit(urljoin(url, href)) if url else urlsplit(href)
        is_internal = (not target.netloc) or (host is not None and target.netloc.lower() == host)
        if is_internal:
            internal += 1
            if "nofollow" in ln["rel"]:
                nofollow_internal += 1
        else:
            external += 1
        text = ln["text"].strip().lower()
        if not text:
            empty_anchor += 1
        elif text.strip(" .:!»>") in GENERIC_ANCHORS:
            generic.add(text)
    if empty_anchor:
        add("medium", f"{empty_anchor} link(s) with no text, no image alt and no aria-label.")
    if generic:
        add("low", "Generic link text: " + ", ".join(sorted(generic)) + ". Say where the link goes.")
    if nofollow_internal:
        add("low", f"{nofollow_internal} internal link(s) marked nofollow.")
    if url and internal == 0:
        add("medium", "No internal link: link to the related categories, products or guides.")

    # weight signals
    kb = len(html.encode("utf-8")) / 1024
    if kb > HTML_KB_WARN:
        add("low", f"HTML is {kb:.0f} KB; large pages are slower to load and to read.")
    if p.head_scripts_blocking:
        add("low", f"{p.head_scripts_blocking} script(s) in <head> without async or defer can delay display.")

    if not {"og:title", "og:image"} <= p.og:
        add("low", "Open Graph og:title or og:image missing: shared links look poor.")

    return {
        "title": p.titles[0] if p.titles else None,
        "description": p.descriptions[0] if p.descriptions else None,
        "canonical": p.canonicals[0] if p.canonicals else None,
        "lang": p.lang,
        "headings": [f"H{lv} {t}" for lv, t in p.headings],
        "hreflang": p.hreflang,
        "images": len(p.images),
        "links": {"internal": internal, "external": external} if url else {"total": len(p.links)},
        "html_kb": round(kb, 1),
        "scripts": p.scripts,
        "stylesheets": p.stylesheets,
        "issues": issues,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="HTML file, or - for standard input")
    ap.add_argument("--url", help="the page's own URL (for internal links, canonical and hreflang checks)")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args(argv)
    if args.url and not args.url.startswith(("http://", "https://")):
        print("Error: --url must start with https:// or http://", file=sys.stderr)
        return 2
    try:
        html = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8", errors="replace").read()
    except OSError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    r = analyse(html, args.url)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"Title: {r['title']!r}")
    print(f"Description: {r['description']!r}")
    print(f"Canonical: {r['canonical']!r}   lang: {r['lang']!r}")
    print("Outline: " + (" | ".join(r["headings"][:12]) or "no heading"))
    print(f"Images: {r['images']}   links: {r['links']}   HTML: {r['html_kb']} KB   scripts: {r['scripts']}   stylesheets: {r['stylesheets']}")
    if not r["issues"]:
        print("\nNo problem found by this check.")
    for level in ("high", "medium", "low"):
        for i in r["issues"]:
            if i["level"] == level:
                print(f"[{level}] {i['message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
