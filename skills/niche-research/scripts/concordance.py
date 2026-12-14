#!/usr/bin/env python3
"""Tally public trend signals per niche: "confirmed by N sources".

Usage:
    python3 concordance.py signals.csv

CSV columns (case-insensitive):
    niche, source, signal, [date], [note]
signal is one of: up, stable, down, none
    up      the source shows growing interest
    stable  interest exists and is flat
    down    interest is falling
    none    the source shows nothing for this niche

Each source counts once per niche (the latest line wins if a date is given,
otherwise the last line). Nothing is estimated: the script only counts what
you recorded. Offline only.
"""
import argparse
import csv
import sys

SIGNALS = ("up", "stable", "down", "none")


def tally(rows):
    per = {}
    for i, raw in enumerate(rows, 2):
        row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        niche, source, signal = row.get("niche", ""), row.get("source", "").lower(), row.get("signal", "").lower()
        if not niche or not source:
            raise ValueError(f"line {i}: niche and source are required")
        if signal not in SIGNALS:
            raise ValueError(f"line {i}: signal must be one of {', '.join(SIGNALS)}")
        date = row.get("date", "")
        key = niche.lower()
        bucket = per.setdefault(key, {"niche": niche, "sources": {}})
        prev = bucket["sources"].get(source)
        if prev is None or not date or not prev[1] or date >= prev[1]:
            bucket["sources"][source] = (signal, date)
    out = []
    for b in per.values():
        counts = {s: 0 for s in SIGNALS}
        for signal, _ in b["sources"].values():
            counts[signal] += 1
        total = len(b["sources"])
        if counts["up"] >= 2 and counts["down"] == 0:
            reading = f"rising, confirmed by {counts['up']} sources"
        elif counts["up"] + counts["stable"] >= 2 and counts["down"] == 0:
            reading = f"steady interest in {counts['up'] + counts['stable']} sources"
        elif counts["down"] >= 2 or counts["down"] > counts["up"] + counts["stable"]:
            reading = "falling or mixed: look closer before investing"
        elif counts["up"] + counts["stable"] == 1 and counts["down"] == 0:
            reading = "only one source: not confirmed"
        elif counts["up"] + counts["stable"] + counts["down"] == 0:
            reading = "no signal found"
        else:
            reading = "mixed signals"
        out.append({"niche": b["niche"], "sources_checked": total, **counts, "reading": reading,
                    "detail": "; ".join(f"{s}={v[0]}" for s, v in sorted(b["sources"].items()))})
    out.sort(key=lambda r: (-r["up"], r["down"], -r["stable"], r["niche"].lower()))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="signals CSV, or - for standard input")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.file == "-" else open(args.file, newline="", encoding="utf-8-sig").read()
    lines = text.splitlines()
    if not lines:
        print("Error: empty file", file=sys.stderr)
        return 2
    dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t")
    try:
        result = tally(list(csv.DictReader(lines, dialect=dialect)))
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    w = csv.DictWriter(sys.stdout, fieldnames=["niche", "sources_checked", *SIGNALS, "reading", "detail"])
    w.writeheader()
    w.writerows(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
