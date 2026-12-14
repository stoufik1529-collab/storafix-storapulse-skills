#!/usr/bin/env python3
"""Count visits coming from AI assistants in an analytics or log export.

Usage:
    python3 ai_referrers.py export.csv [--source-column "Session source"] [--count-column Sessions]

The CSV needs a column with the referrer or traffic source (auto-detected
among: source, session source, referrer, referer, session source / medium,
utm_source, first user source) and optionally a count column (sessions,
visits, users, views, count). Without a count column, each line counts as 1
(useful for raw access logs converted to CSV).

A visit is classed as AI when its source contains one of the known assistant
domains below (or a subdomain of one) (also when it appears as utm_source, as ChatGPT adds
utm_source=chatgpt.com to many links). The list is maintained by hand and may
miss new assistants; add your own with --extra-domain.
Offline only.
"""
import argparse
import csv
import re
import sys

AI_DOMAINS = {
    "chatgpt.com": "ChatGPT",
    "chat.openai.com": "ChatGPT",
    "openai.com": "OpenAI",
    "perplexity.ai": "Perplexity",
    "claude.ai": "Claude",
    "gemini.google.com": "Gemini",
    "bard.google.com": "Gemini",
    "copilot.microsoft.com": "Microsoft Copilot",
    "chat.mistral.ai": "Le Chat (Mistral)",
    "chat.deepseek.com": "DeepSeek",
    "meta.ai": "Meta AI",
    "you.com": "You.com",
    "phind.com": "Phind",
    "grok.com": "Grok",
    "poe.com": "Poe",
}
SOURCE_KEYS = ("source", "session source", "session source / medium", "referrer", "referer",
               "utm_source", "first user source", "session source/medium", "source / medium")
TOTAL_LABELS = {"total", "grand total", "totals", "(total)", "total général", "totaux"}
COUNT_KEYS = ("sessions", "visits", "users", "total users", "views", "count", "pageviews")


HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+")


def classify(source, domains):
    """Return the assistant name if a host in the source is a known domain or one of its subdomains."""
    for host in HOST.findall((source or "").lower()):
        for d, name in domains.items():
            if host == d or host.endswith("." + d):
                return name
    return None


def count(rows, domains, source_col=None, count_col=None):
    total, ai_total, per = 0.0, 0.0, {}
    for i, raw in enumerate(rows, 2):
        row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        sc = source_col.lower() if source_col else next((k for k in SOURCE_KEYS if k in row), None)
        if sc is None or sc not in row:
            raise ValueError(f"line {i}: no source column found; use --source-column")
        if row[sc].strip().lower() in TOTAL_LABELS:
            continue  # summary line of the export, not a source
        cc = count_col.lower() if count_col else next((k for k in COUNT_KEYS if k in row), None)
        n = 1.0
        if cc:
            v = row.get(cc, "").replace(",", "").replace(" ", "")
            try:
                n = float(v) if v else 0.0
            except ValueError:
                continue  # total lines or notes in some exports
        total += n
        name = classify(row[sc], domains)
        if name:
            ai_total += n
            per[name] = per.get(name, 0.0) + n
    return total, ai_total, dict(sorted(per.items(), key=lambda x: -x[1]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="CSV export, or - for standard input")
    ap.add_argument("--source-column")
    ap.add_argument("--count-column")
    ap.add_argument("--extra-domain", action="append", default=[], help="domain=Label, repeatable")
    args = ap.parse_args(argv)
    domains = dict(AI_DOMAINS)
    for item in args.extra_domain:
        d, _, label = item.partition("=")
        domains[d.strip().lower()] = label.strip() or d.strip()
    text = sys.stdin.read() if args.file == "-" else open(args.file, newline="", encoding="utf-8-sig").read()
    # Analytics exports often start with comment lines (#); skip them.
    lines = [l for l in text.splitlines() if l.strip() and not l.startswith("#")]
    if not lines:
        print("Error: empty file", file=sys.stderr)
        return 2
    dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t")
    try:
        total, ai, per = count(list(csv.DictReader(lines, dialect=dialect)), domains, args.source_column, args.count_column)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    share = (ai / total * 100) if total else 0.0
    print(f"Total: {total:g}")
    print(f"From AI assistants: {ai:g} ({share:.2f}%)")
    for name, n in per.items():
        print(f"  {name}: {n:g}")
    print("\nNote: some AI visits arrive without a referrer and are counted as direct traffic, so this is a floor, not the full picture.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
