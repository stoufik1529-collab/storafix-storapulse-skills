#!/usr/bin/env python3
"""Compare supplier quotes on landed cost per unit.

Usage:
    python3 landed_cost.py quotes.csv [--sale-price 49.90] [--vat-rate 20]

Required CSV columns (case-insensitive):
    supplier, unit_price, quantity
Optional columns:
    shipping_total, other_fees_total, duty_rate_pct, fx_rate, moq, lead_time_days, notes

Calculation (per quote, in your currency):
    goods     = unit_price * quantity
    duty      = (goods + shipping_total) * duty_rate_pct / 100   (simplified customs value:
                goods + transport; insurance and local rules are ignored)
    landed    = (goods + shipping_total + other_fees_total + duty) * fx_rate
    unit_cost = landed / quantity
fx_rate converts the quote currency to yours (default 1). Import VAT is left out
because a VAT-registered business usually recovers it; check your own case.
With --sale-price (price paid by the customer, VAT included) and --vat-rate,
the gross margin per unit is shown.

Offline only. Prints a table sorted from cheapest to most expensive unit cost.
"""
import argparse
import csv
import sys


def _num(row, key, default=None):
    v = (row.get(key) or "").strip().replace(",", ".")
    return default if v == "" else float(v)


def compute(rows, sale_price=None, vat_rate=0.0):
    out = []
    for i, raw in enumerate(rows, 2):
        row = {k.strip().lower(): v for k, v in raw.items() if k}
        name = (row.get("supplier") or "").strip()
        if not name:
            raise ValueError(f"line {i}: missing supplier")
        try:
            price = _num(row, "unit_price")
            qty = _num(row, "quantity")
            ship = _num(row, "shipping_total", 0.0)
            other = _num(row, "other_fees_total", 0.0)
            duty_pct = _num(row, "duty_rate_pct", 0.0)
            fx = _num(row, "fx_rate", 1.0)
            moq = _num(row, "moq")
            lead = _num(row, "lead_time_days")
        except ValueError:
            raise ValueError(f"line {i}: a number is not valid")
        if price is None or qty is None:
            raise ValueError(f"line {i}: unit_price and quantity are required")
        if qty <= 0 or price < 0 or ship < 0 or other < 0 or duty_pct < 0 or fx <= 0:
            raise ValueError(f"line {i}: quantity and fx_rate must be > 0, other values >= 0")
        goods = price * qty
        duty = (goods + ship) * duty_pct / 100
        landed = (goods + ship + other + duty) * fx
        unit = landed / qty
        flags = []
        if moq is not None and qty < moq:
            flags.append(f"quantity below MOQ {moq:g}")
        if ship == 0:
            flags.append("no shipping cost given")
        r = {
            "supplier": name,
            "quantity": f"{qty:g}",
            "unit_price": round(price, 4),
            "landed_total": round(landed, 2),
            "landed_unit_cost": round(unit, 4),
            "share_not_goods_pct": round(100 * (1 - goods * fx / landed), 1) if landed else 0,
            "lead_time_days": f"{lead:g}" if lead is not None else "",
            "flags": "; ".join(flags),
            "notes": (row.get("notes") or "").strip(),
        }
        if sale_price is not None:
            net = sale_price / (1 + vat_rate / 100)
            r["margin_per_unit"] = round(net - unit, 2)
            r["margin_pct_of_net_price"] = round(100 * (net - unit) / net, 1) if net else ""
        out.append(r)
    out.sort(key=lambda r: r["landed_unit_cost"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="quotes CSV, or - for standard input")
    ap.add_argument("--sale-price", type=float, help="customer price, VAT included")
    ap.add_argument("--vat-rate", type=float, default=0.0, help="VAT rate in percent included in --sale-price")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.file == "-" else open(args.file, newline="", encoding="utf-8-sig").read()
    lines = text.splitlines()
    if not lines:
        print("Error: empty file", file=sys.stderr)
        return 2
    dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t")
    try:
        result = compute(list(csv.DictReader(lines, dialect=dialect)), args.sale_price, args.vat_rate)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    if not result:
        print("Error: no quotes", file=sys.stderr)
        return 2
    w = csv.DictWriter(sys.stdout, fieldnames=list(result[0].keys()))
    w.writeheader()
    w.writerows(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
