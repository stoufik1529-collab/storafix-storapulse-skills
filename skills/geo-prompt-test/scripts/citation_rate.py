#!/usr/bin/env python3
"""Count how often AI assistants cite a brand, from a grid filled by hand.

Usage:
    python3 citation_rate.py --template questions.txt [--assistants "ChatGPT,Claude,Gemini,Perplexity,Mistral"] > grid.csv
    python3 citation_rate.py grid.csv --brand "Example Linen" [--domain example-linen.com] [--json]

questions.txt: one buyer question per line (lines starting with # are skipped).

Grid columns (case-insensitive):
    question, assistant, cited, [rank], [competitors], [sources], [date], [note]
cited        yes / no (also oui / non, 1 / 0, y / n); empty = not tested, skipped
rank         position of the brand in the answer's list, if it is a list
competitors  other brands named in the answer, separated by ; or |
sources      links or domains the answer shows as sources, separated by ; or |
             (if the file itself uses ; between columns, separate lists with |)

Output: citation rate overall and per assistant, with a 95 % Wilson
interval; average rank when cited; share of brand mentions against the
competitors; competitors and source domains seen most often.
No percentage is shown for a group under 10 answers (counts only), and the
whole result is marked "small sample" under 30 answers. Answers change by
assistant, account, country and day: a manual test is a snapshot.
Offline only.
"""
import argparse
import csv
import io
import json
import math
import re
import sys
import unicodedata
from collections import Counter

DEFAULT_ASSISTANTS = ["ChatGPT", "Claude", "Gemini", "Perplexity", "Mistral Le Chat"]
YES = {"yes", "y", "oui", "o", "1", "true", "x", "cited", "cité", "cite"}
NO = {"no", "n", "non", "0", "false", "not cited", "pas cité", "pas cite"}
MIN_FOR_PERCENT = 10
SMALL_SAMPLE = 30
COLUMNS = ["date", "question", "assistant", "cited", "rank", "competitors", "sources", "note"]


def norm(name):
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def domain_of(src):
    s = (src or "").strip().lower()
    s = re.sub(r"^[a-z]+://", "", s).split("/")[0].split("?")[0].split(":")[0]
    return s[4:] if s.startswith("www.") else s


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - m) / d), min(1.0, (c + m) / d))


def template(questions, assistants):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for q in questions:
        for a in assistants:
            w.writerow(["", q, a, "", "", "", "", ""])
    return out.getvalue()


def split_list(v):
    return [x.strip() for x in re.split(r"[;|]", v or "") if x.strip()]


def load(text):
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        raise ValueError("empty file")
    dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t")
    rows, skipped = [], 0
    for i, raw in enumerate(csv.DictReader(lines, dialect=dialect), 2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        for col in ("question", "assistant"):
            if col not in row:
                raise ValueError(f"line {i}: column '{col}' missing")
        if "cited" not in row:
            raise ValueError(f"line {i}: column 'cited' missing")
        c = row["cited"].lower()
        if c == "":
            skipped += 1
            continue
        if c in YES:
            cited = True
        elif c in NO:
            cited = False
        else:
            raise ValueError(f"line {i}: cited must be yes or no, not '{row['cited']}'")
        rank = None
        if row.get("rank"):
            try:
                rank = int(float(row["rank"].replace(",", ".")))
            except ValueError:
                raise ValueError(f"line {i}: rank must be a number, not '{row['rank']}'") from None
            if rank < 1:
                raise ValueError(f"line {i}: rank must be 1 or more")
        rows.append({
            "question": row["question"],
            "assistant": row["assistant"] or "unknown",
            "cited": cited,
            "rank": rank if cited else None,
            "competitors": split_list(row.get("competitors", "")),
            "sources": split_list(row.get("sources", "")),
        })
    return rows, skipped


def rate(k, n):
    lo, hi = wilson(k, n)
    return {
        "answers": n, "cited": k,
        "rate": round(k / n, 4) if n >= MIN_FOR_PERCENT else None,
        "interval_95": [round(lo, 4), round(hi, 4)] if n >= MIN_FOR_PERCENT else None,
    }


def analyse(rows, brand, domain=None):
    b = norm(brand)
    out = {"brand": brand, "overall": rate(sum(r["cited"] for r in rows), len(rows)), "assistants": {}}
    for a in sorted({r["assistant"] for r in rows}):
        sub = [r for r in rows if r["assistant"] == a]
        res = rate(sum(r["cited"] for r in sub), len(sub))
        ranks = [r["rank"] for r in sub if r["rank"] is not None]
        res["average_rank"] = round(sum(ranks) / len(ranks), 2) if ranks else None
        out["assistants"][a] = res
    comp = Counter()
    label = {}
    for r in rows:
        seen = set()  # one count per brand and per answer
        for name in r["competitors"]:
            key = norm(name)
            if not key or key == b or key in seen:
                continue  # the brand typed in the competitors column is not a competitor
            seen.add(key)
            comp[key] += 1
            label.setdefault(key, name)
    brand_mentions = sum(r["cited"] for r in rows)
    total_mentions = brand_mentions + sum(comp.values())
    enough = len(rows) >= MIN_FOR_PERCENT
    out["share_of_mentions"] = round(brand_mentions / total_mentions, 4) if total_mentions and enough else None
    out["brand_mentions"] = brand_mentions
    out["competitor_mentions"] = sum(comp.values())
    out["competitors"] = [(label[k], n) for k, n in comp.most_common()]
    out["ahead_of_brand"] = [(label[k], n) for k, n in comp.most_common() if n > brand_mentions]
    src = Counter(d for r in rows for d in {domain_of(s) for s in r["sources"]} if d)
    out["sources"] = src.most_common()
    if domain:
        d = domain_of(domain)
        out["answers_citing_domain"] = sum(1 for r in rows if any(domain_of(s) == d or domain_of(s).endswith("." + d) for s in r["sources"]))
    out["small_sample"] = len(rows) < SMALL_SAMPLE
    return out


def _fmt(res):
    if res["rate"] is None:
        return f"{res['cited']} of {res['answers']} answers (too few for a percentage)"
    lo, hi = res["interval_95"]
    return f"{res['cited']} of {res['answers']} = {res['rate'] * 100:.0f} % (95 % range {lo * 100:.0f} to {hi * 100:.0f} %)"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="filled grid CSV")
    ap.add_argument("--template", metavar="QUESTIONS", help="print an empty grid for these questions and stop")
    ap.add_argument("--assistants", default=",".join(DEFAULT_ASSISTANTS), help="comma-separated names for --template")
    ap.add_argument("--brand", help="the brand name, as assistants write it")
    ap.add_argument("--domain", help="the store's domain, to count answers that link to it")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args(argv)
    try:
        if args.template:
            qs = [ln.strip() for ln in open(args.template, encoding="utf-8-sig") if ln.strip() and not ln.lstrip().startswith("#")]
            if not qs:
                raise ValueError("no question in the file")
            assistants = [a.strip() for a in args.assistants.split(",") if a.strip()]
            sys.stdout.write(template(qs, assistants))
            return 0
        if not args.file or not args.brand:
            ap.error("give the filled grid and --brand, or --template")
        rows, skipped = load(open(args.file, encoding="utf-8-sig").read())
    except (OSError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    if not rows:
        print("No answer filled in yet (the 'cited' column is empty everywhere).")
        return 0
    r = analyse(rows, args.brand, args.domain)
    r["not_tested"] = skipped
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"Brand: {args.brand}   answers: {len(rows)}   lines not tested yet: {skipped}")
    if r["small_sample"]:
        print(f"SMALL SAMPLE (under {SMALL_SAMPLE} answers): a first look to confirm with more questions and a second run.")
    print(f"\nCited overall: {_fmt(r['overall'])}")
    print("\nBy assistant")
    for a, res in r["assistants"].items():
        rank = f", average rank {res['average_rank']:g}" if res["average_rank"] else ""
        print(f"  {a}: {_fmt(res)}{rank}")
    if r["brand_mentions"] or r["competitor_mentions"]:
        share = "" if r["share_of_mentions"] is None else f"{r['share_of_mentions'] * 100:.0f} % "
        print(f"\nShare of mentions: {share}({r['brand_mentions']} for the brand, {r['competitor_mentions']} for competitors)")
    if r["competitors"]:
        print("\nCompetitors named")
        for name, n in r["competitors"][:15]:
            print(f"  {name}: {n}")
    if r["ahead_of_brand"]:
        print("\nNamed more often than the brand: " + ", ".join(n for n, _ in r["ahead_of_brand"]))
    if r["sources"]:
        print("\nSources shown by the assistants")
        for d, n in r["sources"][:15]:
            print(f"  {d}: {n}")
    if args.domain:
        print(f"\nAnswers that link to {domain_of(args.domain)}: {r['answers_citing_domain']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
