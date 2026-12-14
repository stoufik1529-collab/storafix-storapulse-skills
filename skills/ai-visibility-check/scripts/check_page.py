#!/usr/bin/env python3
"""Check the search basics of one saved HTML page.

Usage:
    python3 check_page.py page.html [--json]
    cat page.html | python3 check_page.py -

Offline only: reads a local file or standard input, never the network.
Length limits below are common guidelines, not rules: Google cuts titles and
descriptions by pixel width, so the exact cut varies.
"""
import argparse
import json
import sys
from html.parser import HTMLParser

TITLE_MAX = 60
DESCRIPTION_MIN = 70
DESCRIPTION_MAX = 160


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.titles = []
        self.descriptions = []
        self.canonicals = []
        self.robots = []
        self.hreflangs = []
        self.og = {}
        self.h1 = []
        self.jsonld = []
        self._in_title = False
        self._in_h1 = False
        self._in_jsonld = False
        self._buf = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html" and a.get("lang"):
            self.lang = a["lang"]
        elif tag == "title":
            self._in_title, self._buf = True, []
        elif tag == "h1":
            self._in_h1, self._buf = True, []
        elif tag == "meta":
            name = a.get("name", "").lower()
            prop = a.get("property", "").lower()
            if name == "description":
                self.descriptions.append(a.get("content", "").strip())
            elif name in ("robots", "googlebot"):
                self.robots.append(a.get("content", "").lower())
            if prop.startswith("og:"):
                self.og[prop] = a.get("content", "")
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonicals.append(a.get("href", ""))
            if "alternate" in rel and a.get("hreflang"):
                self.hreflangs.append((a["hreflang"], a.get("href", "")))
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in_jsonld, self._buf = True, []

    def handle_endtag(self, tag):
        if tag == "title" and self._in_title:
            self.titles.append("".join(self._buf).strip())
            self._in_title = False
        elif tag == "h1" and self._in_h1:
            self.h1.append(" ".join("".join(self._buf).split()))
            self._in_h1 = False
        elif tag == "script" and self._in_jsonld:
            self.jsonld.append("".join(self._buf))
            self._in_jsonld = False

    def handle_data(self, data):
        if self._in_title or self._in_h1 or self._in_jsonld:
            self._buf.append(data)


def jsonld_types(blocks):
    types, errors = [], 0

    def walk(node):
        if isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, str):
                types.append(t)
            elif isinstance(t, list):
                types.extend(str(x) for x in t)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for block in blocks:
        try:
            walk(json.loads(block))
        except ValueError:
            errors += 1
    return types, errors


def analyse(html):
    p = PageParser()
    p.feed(html)
    issues = []  # (level, message)

    def add(level, msg):
        issues.append((level, msg))

    if not p.titles or not p.titles[0]:
        add("high", "No <title>. Add a unique title that names the product or page and the brand.")
    elif len(p.titles) > 1:
        add("medium", f"{len(p.titles)} <title> tags. Keep one.")
    elif len(p.titles[0]) > TITLE_MAX:
        add("low", f"Title is {len(p.titles[0])} characters; it may be cut in results (guideline about {TITLE_MAX}).")

    if not p.descriptions or not p.descriptions[0]:
        add("medium", "No meta description. Write one or two sentences that say what the page offers.")
    elif len(p.descriptions) > 1:
        add("medium", f"{len(p.descriptions)} meta descriptions. Keep one.")
    else:
        n = len(p.descriptions[0])
        if n < DESCRIPTION_MIN:
            add("low", f"Meta description is short ({n} characters).")
        elif n > DESCRIPTION_MAX:
            add("low", f"Meta description is {n} characters; it may be cut (guideline about {DESCRIPTION_MAX}).")

    if any("noindex" in r or r.strip() == "none" for r in p.robots):
        add("high", "Meta robots contains noindex: this page asks not to be shown in search results.")

    if not p.canonicals:
        add("medium", "No canonical link. Add <link rel=\"canonical\" href=\"...\"> pointing to the main URL of this page.")
    elif len(set(p.canonicals)) > 1:
        add("high", "Several different canonical links. Keep one.")
    elif p.canonicals[0] and not p.canonicals[0].startswith(("http://", "https://")):
        add("low", "Canonical is a relative URL; an absolute URL is safer.")

    if not p.lang:
        add("low", "No lang attribute on <html>.")

    if len(p.h1) == 0:
        add("medium", "No H1 heading.")
    elif len(p.h1) > 1:
        add("low", f"{len(p.h1)} H1 headings; one clear H1 is easier to read for people and machines.")

    types, bad = jsonld_types(p.jsonld)
    if bad:
        add("high", f"{bad} JSON-LD block(s) are not valid JSON and will be ignored.")
    if not types:
        add("medium", "No JSON-LD structured data found (see the structured-data skill).")

    if p.hreflangs and not any(h[0].lower() == "x-default" for h in p.hreflangs):
        add("low", "hreflang links present without x-default.")

    return {
        "title": p.titles[0] if p.titles else None,
        "description": p.descriptions[0] if p.descriptions else None,
        "canonical": p.canonicals[0] if p.canonicals else None,
        "lang": p.lang,
        "h1": p.h1,
        "robots": p.robots,
        "hreflang": p.hreflangs,
        "jsonld_types": sorted(set(types)),
        "open_graph": sorted(p.og),
        "issues": [{"level": lvl, "message": m} for lvl, m in issues],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="HTML file, or - for standard input")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args(argv)
    html = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8", errors="replace").read()
    r = analyse(html)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"Title: {r['title']!r}")
    print(f"Description: {r['description']!r}")
    print(f"Canonical: {r['canonical']!r}   lang: {r['lang']!r}")
    print(f"H1: {r['h1']}")
    print(f"JSON-LD types: {', '.join(r['jsonld_types']) or 'none'}")
    if not r["issues"]:
        print("\nNo problem found by this check.")
    for level in ("high", "medium", "low"):
        for i in r["issues"]:
            if i["level"] == level:
                print(f"[{level}] {i['message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
