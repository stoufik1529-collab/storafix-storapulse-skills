#!/usr/bin/env python3
"""Look for the signals that make a page easy to quote by AI assistants.

Usage:
    python3 citability_check.py page.html [--json]
    python3 citability_check.py draft.md
    cat page.html | python3 citability_check.py - --format html

Reads a saved HTML page or a Markdown draft. Reports, without a score:
  - answer first: length of the first paragraph after the main heading
  - question headings (headings that end with "?")
  - tables and lists
  - sentences with a figure, long sentences
  - outbound links (sources), a visible or marked update date
  - claims that need proof (best, number one, cheapest, guaranteed...)

These are writing signals, not rules: a page can follow them all and still
not be cited. Offline only: reads a file or standard input, never the network.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser

ANSWER_MAX_WORDS = 60
LONG_SENTENCE = 30
BLOCK_TAGS = {"p", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "dd", "dt", "blockquote", "figcaption"}
SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "nav", "footer"}
CLAIMS = [
    r"\bbest\b", r"\bnumber one\b", r"\bn[°o]\s?1\b", r"#1\b", r"\bcheapest\b", r"\blowest price\b",
    r"\bguaranteed results?\b", r"\bclinically proven\b", r"\bworld[- ]class\b", r"\bmarket leader\b",
    r"\bmeilleure?s?\b", r"\bnum[ée]ro un\b", r"\ble moins cher\b", r"\bprix le plus bas\b",
    r"\bcliniquement prouv[ée]e?s?\b", r"\bleader du march[ée]\b",
]
UPDATE_RE = re.compile(r"(?i)\b(updated|last updated|last modified|mis à jour|mise à jour|actualisé|aktualisiert|actualizado|aggiornato)\b")
DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/.]\d{1,2}[/.]\d{2,4})\b")


class Html(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []  # (tag, text)
        self.tables = 0
        self.lists = 0
        self.links = []
        self.time_tags = 0
        self.jsonld = []
        self._skip = 0
        self._stack = []
        self._buf = []
        self._in_jsonld = False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in_jsonld, self._buf_ld = True, []
            return
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "table":
            self.tables += 1
        elif tag in ("ul", "ol"):
            self.lists += 1
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "time":
            self.time_tags += 1
        if tag in BLOCK_TAGS:
            self._flush()
            self._stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "script" and self._in_jsonld:
            self.jsonld.append("".join(self._buf_ld))
            self._in_jsonld = False
            return
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag in BLOCK_TAGS and tag in self._stack:
            self._flush()
            while self._stack and self._stack.pop() != tag:
                pass  # close blocks left open inside this one

    def _flush(self):
        text = " ".join("".join(self._buf).split())
        if text and self._stack:
            self.blocks.append((self._stack[-1], text))
        self._buf = []

    def handle_data(self, data):
        if self._in_jsonld:
            self._buf_ld.append(data)
        elif not self._skip and self._stack:
            self._buf.append(data)


def parse_html(text):
    p = Html()
    p.feed(text)
    p.close()
    p._flush()  # text of a block left open at the end of the file
    date_marked = p.time_tags > 0 or any("datemodified" in j.lower() for j in p.jsonld)
    return p.blocks, p.tables, p.lists, p.links, date_marked


def parse_markdown(text):
    blocks, tables, lists, para = [], 0, 0, []
    in_table = in_list = in_code = False
    for line in text.splitlines() + [""]:
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not s:
            if para:
                blocks.append(("p", " ".join(para)))
                para = []
            in_table = in_list = False
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            if para:
                blocks.append(("p", " ".join(para)))
                para = []
            blocks.append((f"h{len(m.group(1))}", m.group(2).strip()))
            continue
        if s.startswith("|"):
            if not in_table:
                tables += 1
                in_table = True
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                blocks.append(("td", " ".join(cells)))
            continue
        m = re.match(r"^(?:[-*+]|\d+[.)])\s+(.*)$", s)
        if m:
            if para:
                blocks.append(("p", " ".join(para)))
                para = []
            if not in_list:
                lists += 1
                in_list = True
            blocks.append(("li", m.group(1)))
            continue
        para.append(s)
    links = re.findall(r"\]\((https?://[^)\s]+)\)", text)
    return blocks, tables, lists, links, False


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def analyse(text, fmt):
    blocks, tables, lists, links, date_marked = (parse_html if fmt == "html" else parse_markdown)(text)
    headings = [t for tag, t in blocks if tag[0] == "h" and tag[1:].isdigit()]
    h_idx = next((i for i, (tag, _) in enumerate(blocks) if tag == "h1"), None)
    if h_idx is None:
        h_idx = next((i for i, (tag, _) in enumerate(blocks) if tag[0] == "h" and tag[1:].isdigit()), -1)
    first_p = next((t for tag, t in blocks[h_idx + 1:] if tag == "p"), None)
    body = [t for tag, t in blocks if not (tag[0] == "h" and tag[1:].isdigit())]
    sents = [s for t in body for s in sentences(t)]
    with_figure = [s for s in sents if re.search(r"\d", s)]
    long_s = [s for s in sents if len(s.split()) > LONG_SENTENCE]
    full = " ".join(t for _, t in blocks)
    claims = sorted({m.group(0).lower() for rx in CLAIMS for m in re.finditer(rx, full, re.I)})
    outbound = [u for u in links if u.startswith(("http://", "https://"))]
    updated = bool(date_marked or (UPDATE_RE.search(full) and DATE_RE.search(full)))

    issues = []
    if first_p is None:
        issues.append(("high", "No paragraph after the main heading: start with a 1 to 3 sentence answer."))
    elif len(first_p.split()) > ANSWER_MAX_WORDS:
        issues.append(("medium", f"First paragraph is {len(first_p.split())} words: put the direct answer in the first {ANSWER_MAX_WORDS} words."))
    if not any(h.endswith("?") for h in headings):
        issues.append(("medium", "No question heading: use the buyers' real questions as H2 or H3."))
    if not with_figure:
        issues.append(("medium", "No sentence with a figure: give precise, checkable facts (size, weight, delay, price, date)."))
    if not outbound:
        issues.append(("low", "No outbound link: cite the source of any figure that is not your own."))
    if not updated:
        issues.append(("low", "No visible update date or dateModified: show when the page was last checked."))
    if tables == 0:
        issues.append(("low", "No table: comparisons and specifications are easier to quote as a table."))
    if sents and len(long_s) / len(sents) > 0.25:
        issues.append(("low", f"{len(long_s)} of {len(sents)} sentences are longer than {LONG_SENTENCE} words."))
    if claims:
        issues.append(("medium", "Claims that need proof or should go: " + ", ".join(claims)))

    return {
        "format": fmt,
        "headings": len(headings),
        "question_headings": sum(1 for h in headings if h.endswith("?")),
        "first_paragraph_words": len(first_p.split()) if first_p else 0,
        "first_paragraph": first_p,
        "tables": tables,
        "lists": lists,
        "sentences": len(sents),
        "sentences_with_figure": len(with_figure),
        "long_sentences": len(long_s),
        "outbound_links": len(outbound),
        "update_date": updated,
        "claims_to_check": claims,
        "issues": [{"level": lv, "message": m} for lv, m in issues],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="HTML or Markdown file, or - for standard input")
    ap.add_argument("--format", choices=("html", "md"), help="default: from the file extension, html for -")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args(argv)
    fmt = args.format or ("md" if args.file.lower().endswith((".md", ".markdown", ".txt")) else "html")
    try:
        text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8", errors="replace").read()
    except OSError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    r = analyse(text, fmt)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"First paragraph: {r['first_paragraph_words']} words")
    print(f"Headings: {r['headings']} ({r['question_headings']} questions)   tables: {r['tables']}   lists: {r['lists']}")
    print(f"Sentences: {r['sentences']} ({r['sentences_with_figure']} with a figure, {r['long_sentences']} long)")
    print(f"Outbound links: {r['outbound_links']}   update date: {'yes' if r['update_date'] else 'no'}")
    if not r["issues"]:
        print("\nNo problem found by this check.")
    for level in ("high", "medium", "low"):
        for i in r["issues"]:
            if i["level"] == level:
                print(f"[{level}] {i['message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
