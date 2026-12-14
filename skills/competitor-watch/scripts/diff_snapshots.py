#!/usr/bin/env python3
"""Compare two snapshots of a competitor's public catalogue.

Usage:
    python3 diff_snapshots.py before.csv after.csv [--min-change-pct 1]

CSV columns (case-insensitive):
    url (or id), title, price, [in_stock], [currency]
in_stock accepts yes/no, true/false, 1/0, in stock/out of stock.

Prints: new products, removed products, price changes (with percent) and
stock changes. Offline only: you build the snapshots yourself from public
pages, at the pace and within the terms the site allows.
"""
import argparse
import csv
import sys

TRUE = {"yes", "true", "1", "in stock", "instock", "available", "y", "oui"}
FALSE = {"no", "false", "0", "out of stock", "outofstock", "sold out", "soldout", "unavailable", "n", "non"}


def _stock(v):
    v = (v or "").strip().lower()
    if v in TRUE:
        return True
    if v in FALSE:
        return False
    return None


def _price(v):
    v = (v or "").strip().replace(" ", "").replace(" ", "")
    for sym in ("€", "$", "£", "EUR", "USD", "GBP"):
        v = v.replace(sym, "")
    if "," in v and "." in v:
        v = v.replace(",", "") if v.rfind(".") > v.rfind(",") else v.replace(".", "").replace(",", ".")
    else:
        v = v.replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def load(text):
    lines = text.splitlines()
    if not lines:
        return {}
    dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t")
    items = {}
    for i, raw in enumerate(csv.DictReader(lines, dialect=dialect), 2):
        row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        key = row.get("url") or row.get("id")
        if not key:
            raise ValueError(f"line {i}: url or id is required")
        items[key] = {"title": row.get("title", ""), "price": _price(row.get("price")),
                      "in_stock": _stock(row.get("in_stock")), "currency": row.get("currency", "")}
    return items


def diff(before, after, min_change_pct=0.0):
    new = [(k, after[k]) for k in after if k not in before]
    removed = [(k, before[k]) for k in before if k not in after]
    prices, stock = [], []
    for k in after:
        if k not in before:
            continue
        a, b = after[k], before[k]
        if a["price"] is not None and b["price"] is not None and a["price"] != b["price"]:
            pct = (a["price"] - b["price"]) / b["price"] * 100 if b["price"] else None
            if pct is None or abs(pct) >= min_change_pct:
                prices.append((k, a["title"] or b["title"], b["price"], a["price"], pct))
        if a["in_stock"] is not None and b["in_stock"] is not None and a["in_stock"] != b["in_stock"]:
            stock.append((k, a["title"] or b["title"], "back in stock" if a["in_stock"] else "out of stock"))
    prices.sort(key=lambda x: x[4] if x[4] is not None else 0)
    return {"new": new, "removed": removed, "prices": prices, "stock": stock}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--min-change-pct", type=float, default=0.0, help="ignore price changes smaller than this percent")
    args = ap.parse_args(argv)
    try:
        before = load(open(args.before, newline="", encoding="utf-8-sig").read())
        after = load(open(args.after, newline="", encoding="utf-8-sig").read())
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    d = diff(before, after, args.min_change_pct)
    print(f"Products: {len(before)} before, {len(after)} after")
    print(f"\nNew products ({len(d['new'])})")
    for k, v in d["new"]:
        print(f"  + {v['title'] or k}  {v['price'] if v['price'] is not None else '?'}  {k}")
    print(f"\nRemoved products ({len(d['removed'])})")
    for k, v in d["removed"]:
        print(f"  - {v['title'] or k}  {k}")
    print(f"\nPrice changes ({len(d['prices'])})")
    for k, t, old, new, pct in d["prices"]:
        p = f"{pct:+.1f}%" if pct is not None else "n/a"
        print(f"  {t or k}: {old:g} -> {new:g} ({p})")
    print(f"\nStock changes ({len(d['stock'])})")
    for k, t, s in d["stock"]:
        print(f"  {t or k}: {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
