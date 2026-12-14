#!/usr/bin/env python3
"""Compare two keyword ranking exports and list what moved.

Usage:
    python3 rank_diff.py before.csv after.csv [--top 10] [--min-move 3]

CSV columns (case-insensitive):
    keyword, position, [url]
Accepted column names for position: position, rank, average position,
avg_position (Google Search Console exports use "Position", an average).
An empty position, "-", or a value above 100 means "not ranked".

Offline only. Output: entered the top N, left the top N, gains, losses,
and URL changes (another page of the site now ranks for the keyword).
"""
import argparse
import csv
import sys

POSITION_KEYS = ("position", "rank", "average position", "avg_position", "avg position")
KEYWORD_KEYS = ("keyword", "query", "top queries", "requête", "requete", "keywords")


def _pos(v):
    v = (v or "").strip().replace(",", ".")
    if v in ("", "-", "n/a"):
        return None
    try:
        p = float(v)
    except ValueError:
        return None
    return p if 0 < p <= 100 else None


def load(text):
    lines = text.splitlines()
    if not lines:
        return {}
    dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t")
    out = {}
    for i, raw in enumerate(csv.DictReader(lines, dialect=dialect), 2):
        row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        kw = next((row[k] for k in KEYWORD_KEYS if row.get(k)), "")
        if not kw:
            raise ValueError(f"line {i}: no keyword column (expected one of: {', '.join(KEYWORD_KEYS)})")
        pos_key = next((k for k in POSITION_KEYS if k in row), None)
        if pos_key is None:
            raise ValueError(f"line {i}: no position column (expected one of: {', '.join(POSITION_KEYS)})")
        out[kw.lower()] = {"keyword": kw, "position": _pos(row[pos_key]), "url": row.get("url", "") or row.get("page", "")}
    return out


def compare(before, after, top=10, min_move=3.0):
    res = {"entered": [], "left": [], "gains": [], "losses": [], "url_changes": [], "new_keywords": [], "unchanged": 0}
    for k, a in after.items():
        b = before.get(k)
        if b is None:
            res["new_keywords"].append((a["keyword"], a["position"]))
            continue
        pb, pa = b["position"], a["position"]
        in_b = pb is not None and pb <= top
        in_a = pa is not None and pa <= top
        if in_a and not in_b:
            res["entered"].append((a["keyword"], pb, pa))
        elif in_b and not in_a:
            res["left"].append((a["keyword"], pb, pa))
        if pb is not None and pa is not None:
            move = pb - pa  # positive = better
            if move >= min_move:
                res["gains"].append((a["keyword"], pb, pa, move))
            elif -move >= min_move:
                res["losses"].append((a["keyword"], pb, pa, move))
            else:
                res["unchanged"] += 1
        if b["url"] and a["url"] and b["url"] != a["url"]:
            res["url_changes"].append((a["keyword"], b["url"], a["url"]))
    res["gains"].sort(key=lambda x: -x[3])
    res["losses"].sort(key=lambda x: x[3])
    return res


def _p(v):
    return "not ranked" if v is None else f"{v:g}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--top", type=int, default=10, help="size of the 'top' group (default 10, page one)")
    ap.add_argument("--min-move", type=float, default=3, help="smallest move to report (default 3 positions)")
    args = ap.parse_args(argv)
    try:
        before = load(open(args.before, newline="", encoding="utf-8-sig").read())
        after = load(open(args.after, newline="", encoding="utf-8-sig").read())
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    r = compare(before, after, args.top, args.min_move)
    print(f"Keywords: {len(before)} before, {len(after)} after; {r['unchanged']} moved less than {args.min_move:g}")
    sections = [
        (f"Entered the top {args.top}", r["entered"], lambda x: f"{x[0]}: {_p(x[1])} -> {_p(x[2])}"),
        (f"Left the top {args.top}", r["left"], lambda x: f"{x[0]}: {_p(x[1])} -> {_p(x[2])}"),
        ("Gains", r["gains"], lambda x: f"{x[0]}: {_p(x[1])} -> {_p(x[2])} (+{x[3]:g})"),
        ("Losses", r["losses"], lambda x: f"{x[0]}: {_p(x[1])} -> {_p(x[2])} ({x[3]:g})"),
        ("Another page now ranks", r["url_changes"], lambda x: f"{x[0]}: {x[1]} -> {x[2]}"),
        ("Only in the second file", r["new_keywords"], lambda x: f"{x[0]}: {_p(x[1])}"),
    ]
    for title, items, fmt in sections:
        print(f"\n{title} ({len(items)})")
        for x in items:
            print("  " + fmt(x))
    return 0


if __name__ == "__main__":
    sys.exit(main())
