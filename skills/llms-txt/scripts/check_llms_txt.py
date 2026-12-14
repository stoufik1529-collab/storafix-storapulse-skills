#!/usr/bin/env python3
"""Check an llms.txt file against the llmstxt.org format.

Usage:
    python3 check_llms_txt.py llms.txt [--domain example.com]
    cat llms.txt | python3 check_llms_txt.py -

Offline only: it checks the format, it does not open the links.
Exit code 1 if an error is found, 0 otherwise (warnings do not fail).
"""
import argparse
import re
import sys
from urllib.parse import urlparse

LINK_ITEM = re.compile(r"^\s*[-*]\s+\[([^\]]+)\]\(([^)\s]+)\)(?::\s*(.*))?\s*$")


def check(text, domain=None):
    errors, warnings = [], []
    lines = text.splitlines()
    content = [(i + 1, l) for i, l in enumerate(lines) if l.strip()]
    if not content:
        return ["File is empty."], [], {}

    first_no, first = content[0]
    if not first.startswith("# "):
        errors.append(f"Line {first_no}: the file must start with an H1 title ('# Store name').")
    h1 = [n for n, l in content if re.match(r"^#\s", l)]
    if len(h1) > 1:
        errors.append(f"Several H1 titles (lines {', '.join(map(str, h1))}); keep only one.")

    if len(content) < 2 or not content[1][1].startswith(">"):
        warnings.append("No blockquote summary ('> ...') right after the title.")

    sections = []
    plain = []
    links = 0
    current = None
    for n, l in content:
        if l.startswith("## "):
            current = l[3:].strip()
            sections.append(current)
            continue
        if l.startswith("### ") or re.match(r"^#{4,}\s", l):
            warnings.append(f"Line {n}: deeper headings are not part of the format; prefer H2 sections.")
            continue
        m = LINK_ITEM.match(l)
        if current is not None and re.match(r"^\s*[-*]\s", l):
            if not m:
                if "](" in l or re.match(r"^\s*[-*]\s+\[", l):
                    errors.append(f"Line {n}: broken link item; expected '- [name](url): note'.")
                else:
                    plain.append(n)
                continue
            links += 1
            url = m.group(2)
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                errors.append(f"Line {n}: link must be an absolute URL, got '{url}'.")
            elif parsed.scheme == "http":
                warnings.append(f"Line {n}: prefer https for '{url}'.")
            if domain and parsed.netloc and not (parsed.netloc == domain or parsed.netloc.endswith("." + domain)):
                warnings.append(f"Line {n}: link to another site ({parsed.netloc}); check it is on purpose.")

    if plain:
        shown = ", ".join(map(str, plain[:5])) + (", ..." if len(plain) > 5 else "")
        warnings.append(f"{len(plain)} list item(s) without a link (lines {shown}); the format expects "
                        "'- [name](url): note' in H2 sections, so AI tools get a page to open.")
    if not sections:
        warnings.append("No H2 section with links ('## Products', '## Policies'...).")
    if sections and links == 0:
        warnings.append("H2 sections contain no links.")
    dup = sorted({s for s in sections if sections.count(s) > 1})
    if dup:
        warnings.append("Duplicated sections: " + ", ".join(dup))
    if "Optional" in sections and sections[-1] != "Optional":
        warnings.append("The 'Optional' section is usually the last one.")
    words = len(text.split())
    if words > 2500:
        warnings.append(f"{words} words: llms.txt is meant to be a short summary.")
    return errors, warnings, {"sections": sections, "links": links, "words": words}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="llms.txt file, or - for standard input")
    ap.add_argument("--domain", help="store domain, to flag links to other sites")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8", errors="replace").read()
    domain = args.domain.lower().removeprefix("www.") if args.domain else None
    errors, warnings, info = check(text, domain)
    if info:
        print(f"Sections: {', '.join(info['sections']) or 'none'} | links: {info['links']} | words: {info['words']}")
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"warning {w}")
    if not errors and not warnings:
        print("Format looks right.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
