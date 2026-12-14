#!/usr/bin/env python3
"""Check that a business's name, address and phone (NAP) match everywhere.

Usage:
    python3 nap_check.py listings.csv [--reference website]

CSV columns (case-insensitive):
    source, name, address, phone, [website], [hours]
One line per place where the business is listed (website, Google Business
Profile, Apple Maps, Bing Places, Facebook, directories...). The reference
line (default: the first line) is the version the merchant wants everywhere.

Comparison ignores case, accents, punctuation, extra spaces and common
street abbreviations; phones are compared on digits only. With
--country-code 33, "+33 4 ..." and "0033 4 ..." are read as "04 ...".
Offline only.
"""
import argparse
import csv
import re
import sys
import unicodedata

ABBREV = {
    "st": "street", "rd": "road", "ave": "avenue", "av": "avenue", "bd": "boulevard", "blvd": "boulevard",
    "pl": "place", "sq": "square", "r": "rue", "fg": "faubourg", "chem": "chemin", "rte": "route",
    "str": "strasse", "dr": "drive", "ln": "lane",
}
FIELDS = ("name", "address", "phone", "website", "hours")


def norm_text(s, expand=False):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace("ß", "ss")
    words = re.findall(r"[a-z0-9]+", s)
    if expand:
        words = [ABBREV.get(w, w) for w in words]
    return " ".join(words)


def norm_phone(s, country_code=None):
    digits = re.sub(r"\D", "", s or "")
    if (s or "").strip().startswith("+") or (s or "").strip().startswith("00"):
        digits = digits[2:] if (s or "").strip().startswith("00") else digits
        if country_code and digits.startswith(country_code):
            digits = "0" + digits[len(country_code):]
    return digits


def norm_url(s):
    s = (s or "").strip().lower()
    s = re.sub(r"^https?://", "", s)
    s = re.sub(r"^www\.", "", s)
    return s.rstrip("/")


def compare(rows, reference=None, country_code=None):
    clean = []
    for i, raw in enumerate(rows, 2):
        row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        if not row.get("source"):
            raise ValueError(f"line {i}: source is required")
        clean.append(row)
    if not clean:
        raise ValueError("no rows")
    ref = clean[0]
    if reference:
        found = [r for r in clean if r["source"].lower() == reference.lower()]
        if not found:
            raise ValueError(f"reference source '{reference}' not found")
        ref = found[0]

    def key(field, value):
        if field == "phone":
            return norm_phone(value, country_code)
        if field == "website":
            return norm_url(value)
        return norm_text(value, expand=(field == "address"))

    report = []
    for r in clean:
        if r is ref:
            continue
        diffs = []
        for f in FIELDS:
            if not ref.get(f):
                continue
            if not r.get(f):
                diffs.append((f, "missing", ref[f], ""))
            elif key(f, r[f]) != key(f, ref[f]):
                diffs.append((f, "different", ref[f], r[f]))
        report.append((r["source"], diffs))
    return ref["source"], report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="listings CSV, or - for standard input")
    ap.add_argument("--reference", help="source name of the reference line (default: first line)")
    ap.add_argument("--country-code", help="international dialling code without + (for example 33 for France)")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.file == "-" else open(args.file, newline="", encoding="utf-8-sig").read()
    lines = text.splitlines()
    if not lines:
        print("Error: empty file", file=sys.stderr)
        return 2
    dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t")
    try:
        ref, report = compare(list(csv.DictReader(lines, dialect=dialect)), args.reference, args.country_code)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    print(f"Reference: {ref}")
    problems = 0
    for source, diffs in report:
        if not diffs:
            print(f"OK        {source}")
            continue
        problems += 1
        for field, kind, expected, got in diffs:
            print(f"FIX       {source}: {field} {kind} (expected '{expected}'" + (f", found '{got}')" if got else ")"))
    print(f"\n{problems} listing(s) to fix out of {len(report)}.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
