#!/usr/bin/env python3
"""Retail calendar: gift and shopping dates for one country and year.

Usage:
    python3 holidays.py --country FR --year 2027
    python3 holidays.py --country US --year 2027 --lead-days 45 --csv
    python3 holidays.py --list-countries

Offline and deterministic: fixed dates and dates computed from a rule
(n-th weekday of a month, Western Easter and dates that depend on it).
Dates from lunar or other calendars (Lunar New Year, Ramadan, Eid, Diwali,
Hanukkah...) are NOT computed: they are listed with "look up" so nobody
publishes a guessed date.
"""
import argparse
import csv
import datetime as dt
import sys

COUNTRIES = {
    "FR": "France", "BE": "Belgium", "DE": "Germany", "ES": "Spain", "IT": "Italy",
    "GB": "United Kingdom", "US": "United States", "CA": "Canada",
}


def easter(year):
    """Western (Gregorian) Easter Sunday, anonymous Gregorian algorithm."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(year, month, day)


def nth_weekday(year, month, weekday, n):
    """n-th weekday (Monday=0) of a month; n=-1 for the last one."""
    if n > 0:
        first = dt.date(year, month, 1)
        shift = (weekday - first.weekday()) % 7
        return first + dt.timedelta(days=shift + 7 * (n - 1))
    nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - dt.timedelta(days=1)
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


MON, TUE, WED, THU, FRI, SAT, SUN = range(7)


def mothers_day_fr(year):
    """Last Sunday of May, moved to the first Sunday of June when it is Pentecost (French rule)."""
    d = nth_weekday(year, 5, SUN, -1)
    if d == easter(year) + dt.timedelta(days=49):
        d = nth_weekday(year, 6, SUN, 1)
    return d


def events(country, year):
    e = easter(year)
    thanksgiving_us = nth_weekday(year, 11, THU, 4)
    black_friday = thanksgiving_us + dt.timedelta(days=1)
    common = [
        (dt.date(year, 1, 1), "New Year's Day", "fixed"),
        (dt.date(year, 2, 14), "Valentine's Day", "fixed"),
        (e, "Easter Sunday", "computed"),
        (dt.date(year, 10, 31), "Halloween", "fixed"),
        (dt.date(year, 11, 11), "Singles' Day (11.11, online sales event)", "fixed"),
        (black_friday, "Black Friday", "computed: day after the 4th Thursday of November"),
        (black_friday + dt.timedelta(days=3), "Cyber Monday", "computed"),
        (dt.date(year, 12, 24), "Christmas Eve", "fixed"),
        (dt.date(year, 12, 25), "Christmas Day", "fixed"),
        (dt.date(year, 12, 31), "New Year's Eve", "fixed"),
    ]
    specific = {
        "FR": [
            (nth_weekday(year, 3, SUN, 1), "Fête des grands-mères (commercial custom)", "computed: 1st Sunday of March"),
            (mothers_day_fr(year), "Fête des mères", "computed: last Sunday of May, or 1st Sunday of June if Pentecost"),
            (nth_weekday(year, 6, SUN, 3), "Fête des pères", "computed: 3rd Sunday of June"),
            (nth_weekday(year, 10, SUN, 1), "Fête des grands-pères (commercial custom)", "computed: 1st Sunday of October"),
        ],
        "BE": [
            (nth_weekday(year, 5, SUN, 2), "Mother's Day (Antwerp: 15 August)", "computed: 2nd Sunday of May"),
            (nth_weekday(year, 6, SUN, 2), "Father's Day", "computed: 2nd Sunday of June"),
            (dt.date(year, 12, 6), "Saint Nicholas", "fixed"),
        ],
        "DE": [
            (e + dt.timedelta(days=39), "Vatertag (Father's Day, Ascension Day)", "computed: Easter + 39 days"),
            (nth_weekday(year, 5, SUN, 2), "Muttertag (Mother's Day)", "computed: 2nd Sunday of May"),
            (dt.date(year, 12, 6), "Nikolaustag", "fixed"),
        ],
        "ES": [
            (dt.date(year, 1, 6), "Reyes Magos (Three Kings)", "fixed"),
            (dt.date(year, 3, 19), "Día del Padre", "fixed"),
            (nth_weekday(year, 5, SUN, 1), "Día de la Madre", "computed: 1st Sunday of May"),
        ],
        "IT": [
            (dt.date(year, 1, 6), "Epifania / Befana", "fixed"),
            (dt.date(year, 3, 19), "Festa del papà", "fixed"),
            (nth_weekday(year, 5, SUN, 2), "Festa della mamma", "computed: 2nd Sunday of May"),
        ],
        "GB": [
            (e - dt.timedelta(days=21), "Mothering Sunday", "computed: Easter - 21 days"),
            (nth_weekday(year, 6, SUN, 3), "Father's Day", "computed: 3rd Sunday of June"),
            (dt.date(year, 12, 26), "Boxing Day", "fixed"),
        ],
        "US": [
            (nth_weekday(year, 5, SUN, 2), "Mother's Day", "computed: 2nd Sunday of May"),
            (nth_weekday(year, 5, MON, -1), "Memorial Day", "computed: last Monday of May"),
            (nth_weekday(year, 6, SUN, 3), "Father's Day", "computed: 3rd Sunday of June"),
            (dt.date(year, 7, 4), "Independence Day", "fixed"),
            (nth_weekday(year, 9, MON, 1), "Labor Day", "computed: 1st Monday of September"),
            (thanksgiving_us, "Thanksgiving", "computed: 4th Thursday of November"),
        ],
        "CA": [
            (nth_weekday(year, 5, SUN, 2), "Mother's Day", "computed: 2nd Sunday of May"),
            (nth_weekday(year, 6, SUN, 3), "Father's Day", "computed: 3rd Sunday of June"),
            (nth_weekday(year, 10, MON, 2), "Thanksgiving (Canada)", "computed: 2nd Monday of October"),
            (dt.date(year, 12, 26), "Boxing Day", "fixed"),
        ],
    }
    out = common + specific[country]
    out.sort(key=lambda x: x[0])
    return out


LOOK_UP = [
    "Lunar New Year", "Ramadan (start) and Eid al-Fitr", "Eid al-Adha", "Diwali", "Hanukkah",
    "Official sales periods (for example French 'soldes'), which are set by national rules",
    "School holidays and back-to-school dates (by region)",
]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--country", help="country code: " + ", ".join(COUNTRIES))
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    ap.add_argument("--lead-days", type=int, default=30, help="days before each date to start preparing (default 30)")
    ap.add_argument("--csv", action="store_true", help="print CSV")
    ap.add_argument("--list-countries", action="store_true")
    args = ap.parse_args(argv)
    if args.list_countries:
        for code, name in COUNTRIES.items():
            print(f"{code}  {name}")
        return 0
    code = (args.country or "").upper()
    if code not in COUNTRIES:
        print(f"Unknown or missing --country. Use one of: {', '.join(COUNTRIES)}", file=sys.stderr)
        return 2
    if not 1583 <= args.year <= 4099:
        print("--year must be between 1583 and 4099", file=sys.stderr)
        return 2
    rows = [(d, d - dt.timedelta(days=args.lead_days), name, how) for d, name, how in events(code, args.year)]
    if args.csv:
        w = csv.writer(sys.stdout)
        w.writerow(["date", "weekday", "prepare_from", "event", "how_the_date_is_set"])
        for d, p, name, how in rows:
            w.writerow([d.isoformat(), d.strftime("%A"), p.isoformat(), name, how])
    else:
        print(f"{COUNTRIES[code]} {args.year} (prepare {args.lead_days} days before)")
        for d, p, name, how in rows:
            print(f"{d.isoformat()} {d.strftime('%a')}  prepare from {p.isoformat()}  {name}  [{how}]")
    print("\nLook up in an official calendar (not computed here): " + "; ".join(LOOK_UP), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
