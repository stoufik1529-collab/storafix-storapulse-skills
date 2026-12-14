#!/usr/bin/env python3
"""Reorder point and suggested order quantity from a stock CSV.

Usage:
    python3 reorder.py stock.csv [--period-days 30] [--safety-days 7] [--review-days 14]

Required CSV columns (header names are case-insensitive):
    sku, on_hand, sold_qty, lead_time_days
Optional columns:
    name, on_order, safety_days, pack_size, min_order, unit_cost

Formulas (classic, simple):
    daily_sales    = sold_qty / period_days
    safety_stock   = daily_sales * safety_days
    reorder_point  = daily_sales * lead_time_days + safety_stock
    position       = on_hand + on_order
    if position <= reorder_point:
        order_qty  = daily_sales * (lead_time_days + review_days) + safety_stock - position,
                     rounded up to pack_size and to at least min_order

Offline only. Prints a CSV to standard output; nothing is ordered.
"""
import argparse
import csv
import math
import sys

REQUIRED = ("sku", "on_hand", "sold_qty", "lead_time_days")


def _num(row, key, default=None):
    v = (row.get(key) or "").strip().replace(",", ".")
    if v == "":
        return default
    return float(v)


def compute(rows, period_days=30, safety_days=7, review_days=14):
    if period_days <= 0:
        raise ValueError("period_days must be > 0")
    out = []
    for i, raw in enumerate(rows, 2):
        row = {k.strip().lower(): v for k, v in raw.items() if k}
        missing = [c for c in REQUIRED if not (row.get(c) or "").strip()]
        if missing:
            raise ValueError(f"line {i}: missing {', '.join(missing)}")
        try:
            on_hand = _num(row, "on_hand")
            sold = _num(row, "sold_qty")
            lead = _num(row, "lead_time_days")
            on_order = _num(row, "on_order", 0.0)
            safety = _num(row, "safety_days", float(safety_days))
            pack = _num(row, "pack_size", 1.0) or 1.0
            min_order = _num(row, "min_order", 0.0)
            unit_cost = _num(row, "unit_cost")
        except ValueError:
            raise ValueError(f"line {i}: a number is not valid")
        if min(on_hand, sold, lead, on_order, safety, min_order) < 0 or pack <= 0:
            raise ValueError(f"line {i}: negative value or pack_size <= 0")
        daily = sold / period_days
        safety_stock = daily * safety
        reorder_point = daily * lead + safety_stock
        position = on_hand + on_order
        qty = 0
        if daily == 0:
            status = "no sales in period"
        elif position <= reorder_point:
            need = daily * (lead + review_days) + safety_stock - position
            qty = max(math.ceil(need - 1e-9), 0)
            qty = int(math.ceil(qty / pack) * pack) if qty else 0
            if qty and qty < min_order:
                qty = int(math.ceil(min_order / pack) * pack)
            status = "order now" if position > 0 else "order now (out of stock)"
        else:
            status = "ok"
        cover = round(position / daily, 1) if daily else ""
        out.append({
            "sku": row["sku"].strip(),
            "name": (row.get("name") or "").strip(),
            "status": status,
            "on_hand": _fmt(on_hand),
            "on_order": _fmt(on_order),
            "daily_sales": round(daily, 2),
            "days_of_cover": cover,
            "safety_stock": math.ceil(safety_stock),
            "reorder_point": math.ceil(reorder_point),
            "suggested_qty": qty,
            "order_cost": round(qty * unit_cost, 2) if (qty and unit_cost is not None) else "",
        })
    order = {"order now (out of stock)": 0, "order now": 1, "ok": 2, "no sales in period": 3}
    out.sort(key=lambda r: (order[r["status"]], r["days_of_cover"] if r["days_of_cover"] != "" else 1e9))
    return out


def _fmt(x):
    return int(x) if float(x).is_integer() else x


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="stock CSV file, or - for standard input")
    ap.add_argument("--period-days", type=float, default=30, help="number of days covered by sold_qty (default 30)")
    ap.add_argument("--safety-days", type=float, default=7, help="default days of safety stock (default 7)")
    ap.add_argument("--review-days", type=float, default=14, help="days until you check stock again (default 14)")
    args = ap.parse_args(argv)
    fh = sys.stdin if args.file == "-" else open(args.file, newline="", encoding="utf-8-sig")
    sample = fh.read()
    dialect = csv.Sniffer().sniff(sample.splitlines()[0] if sample else ",", delimiters=",;\t")
    rows = list(csv.DictReader(sample.splitlines(), dialect=dialect))
    try:
        result = compute(rows, args.period_days, args.safety_days, args.review_days)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    if not result:
        print("Error: no rows", file=sys.stderr)
        return 2
    w = csv.DictWriter(sys.stdout, fieldnames=list(result[0].keys()))
    w.writeheader()
    w.writerows(result)
    n = sum(1 for r in result if r["status"].startswith("order now"))
    print(f"{n} item(s) to reorder out of {len(result)}.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
