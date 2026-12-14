#!/usr/bin/env python3
"""Score a GEO (Generative Engine Optimization) audit, criterion by criterion.

Usage:
    python3 geo_score.py --template > audit.csv     # the default criteria, status left empty
    python3 geo_score.py audit.csv [--json]

CSV columns (case-insensitive):
    family, criterion, status, [blocking], [effort], [note]

family   one of: crawler_access, llms_txt, structured_data, citable_content,
         entity, third_party, freshness
status   pass | partial | fail | unknown | na  (also yes/no, oui/non/partiel/inconnu)
         empty = not checked yet (counted as unknown)
blocking yes if a failure stops the store from being read at all
effort   low | medium | high (or 1, 2, 3); default medium

Method (also written in SKILL.md):
  - pass = 1, partial = 0.5, fail = 0. unknown and na are left out.
  - Family score = average of its checked criteria x 100.
  - Overall score = weighted average of the family scores that have at least
    one checked criterion. Weights: crawler_access 20, llms_txt 5,
    structured_data 15, citable_content 20, entity 15, third_party 15,
    freshness 10 (total 100). The weights are this skill's choice, not a
    standard: say so in the report.
  - Coverage = checked criteria / criteria that apply (na excluded).
    Under 70 % the score is marked incomplete.
  - Gain of a fix = overall score if that criterion passed, minus the current
    score. Action plan order: blocking failures first, then gain / effort.

Offline only. Exit code 1 if a blocking criterion fails, 2 on a bad file.
"""
import argparse
import csv
import io
import json
import sys

FAMILIES = {
    "crawler_access": (20, "Crawler access (search and AI)"),
    "llms_txt": (5, "llms.txt"),
    "structured_data": (15, "Structured data"),
    "citable_content": (20, "Citable content"),
    "entity": (15, "Brand entity"),
    "third_party": (15, "Third-party sources"),
    "freshness": (10, "Freshness"),
}
STATUS = {
    "pass": 1.0, "ok": 1.0, "yes": 1.0, "oui": 1.0,
    "partial": 0.5, "partiel": 0.5, "partielle": 0.5,
    "fail": 0.0, "no": 0.0, "non": 0.0,
    "unknown": None, "inconnu": None, "": None, "?": None,
    "na": "na", "n/a": "na", "not applicable": "na", "sans objet": "na",
}
EFFORT = {"low": 1, "faible": 1, "1": 1, "medium": 2, "moyen": 2, "2": 2, "high": 3, "fort": 3, "eleve": 3, "élevé": 3, "3": 3}
YES = {"yes", "oui", "y", "1", "true", "x"}
COVERAGE_MIN = 0.7

# family, criterion, blocking, effort
TEMPLATE = [
    ("crawler_access", "robots.txt lets Googlebot and Bingbot read key pages", "yes", "low"),
    ("crawler_access", "robots.txt lets AI search crawlers (OAI-SearchBot, PerplexityBot, Claude-SearchBot) read key pages, unless the merchant chose otherwise", "no", "low"),
    ("crawler_access", "No noindex on pages that should be found", "yes", "low"),
    ("crawler_access", "Price, availability, delivery and returns are in the HTML text, not only in images or scripts", "no", "medium"),
    ("crawler_access", "sitemap.xml exists and is declared in robots.txt", "no", "low"),
    ("llms_txt", "/llms.txt exists and follows the format", "no", "low"),
    ("llms_txt", "Facts in llms.txt match the site (prices, policies, contact)", "no", "low"),
    ("structured_data", "Product pages carry Product + Offer JSON-LD (price, currency, availability)", "no", "medium"),
    ("structured_data", "Organization JSON-LD with name, url, logo and sameAs", "no", "low"),
    ("structured_data", "BreadcrumbList on product and category pages", "no", "low"),
    ("structured_data", "Markup matches the visible page (no invented rating, price or review)", "no", "low"),
    ("citable_content", "Key pages open with a direct answer in the first lines", "no", "medium"),
    ("citable_content", "Figures are precise and their source is given", "no", "medium"),
    ("citable_content", "Real buyer questions are answered on the page (FAQ)", "no", "medium"),
    ("citable_content", "At least one honest buying guide or comparison page", "no", "high"),
    ("citable_content", "Shipping, returns and guarantee written in plain text", "no", "low"),
    ("entity", "Same brand name and one-line description everywhere", "no", "low"),
    ("entity", "About page: who runs the store, where, since when, how to contact", "no", "low"),
    ("entity", "Official profiles linked from the site and back to the site", "no", "low"),
    ("third_party", "Reviews on an independent review platform", "no", "high"),
    ("third_party", "Listed in relevant directories, marketplaces or comparison sites", "no", "medium"),
    ("third_party", "Real mentions in press, blogs or forums of the niche", "no", "high"),
    ("third_party", "Wikidata or Wikipedia entry (mark na unless the brand meets their notability rules)", "no", "medium"),
    ("freshness", "Key pages show a last-updated date (and dateModified in markup)", "no", "low"),
    ("freshness", "Prices, stock and policies were checked recently", "no", "low"),
    ("freshness", "sitemap.xml lastmod dates reflect real changes", "no", "low"),
]


def template_csv():
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["family", "criterion", "blocking", "effort", "status", "note"])
    for fam, crit, blocking, effort in TEMPLATE:
        w.writerow([fam, crit, blocking, effort, "", ""])
    return out.getvalue()


def load(text):
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        raise ValueError("empty file")
    dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t")
    rows = []
    for i, raw in enumerate(csv.DictReader(lines, dialect=dialect), 2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        fam = row.get("family", "").lower()
        if fam not in FAMILIES:
            raise ValueError(f"line {i}: unknown family '{fam}' (expected one of: {', '.join(FAMILIES)})")
        if not row.get("criterion"):
            raise ValueError(f"line {i}: criterion is empty")
        st = row.get("status", "").lower()
        if st not in STATUS:
            raise ValueError(f"line {i}: unknown status '{row.get('status')}' (use pass, partial, fail, unknown or na)")
        eff = row.get("effort", "").lower() or "medium"
        if eff not in EFFORT:
            raise ValueError(f"line {i}: unknown effort '{row.get('effort')}' (use low, medium or high)")
        rows.append({
            "family": fam,
            "criterion": row["criterion"],
            "value": STATUS[st],
            "blocking": row.get("blocking", "").lower() in YES,
            "effort": EFFORT[eff],
            "note": row.get("note", ""),
        })
    return rows


def family_scores(rows):
    out = {}
    for fam in FAMILIES:
        vals = [r["value"] for r in rows if r["family"] == fam and isinstance(r["value"], float)]
        out[fam] = 100 * sum(vals) / len(vals) if vals else None
    return out


def overall(fam_scores):
    """Weighted average of the checked families, not rounded."""
    known = [(FAMILIES[f][0], s) for f, s in fam_scores.items() if s is not None]
    if not known:
        return None
    return sum(w * s for w, s in known) / sum(w for w, _ in known)


def score(rows):
    fams = family_scores(rows)
    total = overall(fams)
    applicable = [r for r in rows if r["value"] != "na"]
    checked = [r for r in applicable if isinstance(r["value"], float)]
    coverage = len(checked) / len(applicable) if applicable else 0.0
    actions = []
    for idx, r in enumerate(rows):
        if isinstance(r["value"], float) and r["value"] < 1:
            fixed = [dict(x) for x in rows]
            fixed[idx]["value"] = 1.0
            gain = round(overall(family_scores(fixed)) - total, 1)  # from unrounded scores
            actions.append({**r, "gain": gain})
    actions.sort(key=lambda a: (not (a["blocking"] and a["value"] == 0), -(a["gain"] / a["effort"]), a["effort"]))
    return {
        "overall": None if total is None else round(total, 1),
        "families": {f: None if v is None else round(v, 1) for f, v in fams.items()},
        "coverage": round(coverage, 3),
        "incomplete": coverage < COVERAGE_MIN,
        "unknown": [r["criterion"] for r in rows if r["value"] is None],
        "blocking_failures": [r["criterion"] for r in rows if r["blocking"] and r["value"] == 0.0],
        "actions": actions,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="audit CSV, or - for standard input")
    ap.add_argument("--template", action="store_true", help="print the default criteria as CSV and stop")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args(argv)
    if args.template:
        sys.stdout.write(template_csv())
        return 0
    if not args.file:
        ap.error("give an audit CSV, or --template")
    try:
        text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8-sig").read()
        rows = load(text)
    except (OSError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    r = score(rows)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 1 if r["blocking_failures"] else 0
    if r["overall"] is None:
        print("No criterion checked yet: fill the status column.")
        return 0
    flag = "  (INCOMPLETE: under 70 % of criteria checked)" if r["incomplete"] else ""
    print(f"GEO score: {r['overall']:g} / 100   coverage {r['coverage'] * 100:.0f} %{flag}")
    print("Weights are this skill's own choice, not an industry standard.\n")
    for fam, (w, label) in FAMILIES.items():
        s = r["families"][fam]
        print(f"  {label:<32} weight {w:>2}   " + ("not checked" if s is None else f"{s:g} / 100"))
    if r["blocking_failures"]:
        print("\nBLOCKING")
        for c in r["blocking_failures"]:
            print(f"  {c}")
    print(f"\nAction plan ({len(r['actions'])})")
    names = {1: "low", 2: "medium", 3: "high"}
    for n, a in enumerate(r["actions"], 1):
        tag = "BLOCKING " if a["blocking"] and a["value"] == 0 else ""
        state = "fail" if a["value"] == 0 else "partial"
        print(f"  {n}. {tag}[{state}, +{a['gain']:g} pts, effort {names[a['effort']]}] {a['criterion']}")
    if r["unknown"]:
        print(f"\nNot checked ({len(r['unknown'])})")
        for c in r["unknown"]:
            print(f"  {c}")
    return 1 if r["blocking_failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
