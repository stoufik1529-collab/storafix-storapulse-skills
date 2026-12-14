"""Tests of the calculation and checking scripts (standard library only)."""
import datetime as dt
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(skill, script):
    path = os.path.join(ROOT, "skills", skill, "scripts", script)
    spec = importlib.util.spec_from_file_location(f"{skill}_{script[:-3]}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(skill, script, *args, stdin=None):
    path = os.path.join(ROOT, "skills", skill, "scripts", script)
    return subprocess.run([sys.executable, "-I", path, *args], input=stdin, capture_output=True, text=True, timeout=60)


def tmp(content, suffix=".csv"):
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False, encoding="utf-8")
    f.write(content)
    f.close()
    return f.name


class RobotsTest(unittest.TestCase):
    m = load("ai-visibility-check", "check_robots.py")

    def allowed(self, text, agent, path):
        rules, _ = self.m.rules_for(self.m.parse(text), agent)
        return self.m.is_allowed(rules, path)[0]

    def test_specific_group_overrides_star(self):
        txt = "User-agent: *\nDisallow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n"
        self.assertFalse(self.allowed(txt, "GPTBot", "/products/x"))
        self.assertTrue(self.allowed(txt, "OAI-SearchBot", "/products/x"))

    def test_longest_match_and_allow_wins_tie(self):
        txt = "User-agent: *\nDisallow: /products/\nAllow: /products/public\n"
        self.assertTrue(self.allowed(txt, "Googlebot", "/products/public/1"))
        self.assertFalse(self.allowed(txt, "Googlebot", "/products/private"))
        tie = "User-agent: *\nDisallow: /a\nAllow: /a\n"
        self.assertTrue(self.allowed(tie, "Googlebot", "/a"))

    def test_wildcards_and_end_anchor(self):
        txt = "User-agent: *\nDisallow: /*?sort=\nDisallow: /*.pdf$\n"
        self.assertFalse(self.allowed(txt, "Bingbot", "/collections/all?sort=price"))
        self.assertFalse(self.allowed(txt, "Bingbot", "/files/a.pdf"))
        self.assertTrue(self.allowed(txt, "Bingbot", "/files/a.pdf?x=1"))

    def test_empty_disallow_and_case_insensitive_agent(self):
        txt = "user-agent: gptbot\ndisallow:\n"
        self.assertTrue(self.allowed(txt, "GPTBot", "/"))
        txt2 = "User-agent: gptbot\nDisallow: /\n"
        self.assertFalse(self.allowed(txt2, "GPTBot", "/"))
        self.assertTrue(self.allowed(txt2, "ClaudeBot", "/"))

    def test_multiple_agents_in_one_group(self):
        txt = "User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n"
        self.assertFalse(self.allowed(txt, "GPTBot", "/x"))
        self.assertFalse(self.allowed(txt, "ClaudeBot", "/x"))
        self.assertTrue(self.allowed(txt, "Googlebot", "/x"))

    def test_robots_txt_always_allowed(self):
        self.assertTrue(self.allowed("User-agent: *\nDisallow: /\n", "Googlebot", "/robots.txt"))

    def test_cli_exit_code(self):
        path = tmp("User-agent: *\nDisallow: /\n", ".txt")
        r = run_cli("ai-visibility-check", "check_robots.py", path)
        self.assertEqual(r.returncode, 1)
        self.assertIn("BLOCKED", r.stdout)
        ok = run_cli("ai-visibility-check", "check_robots.py", "-", stdin="User-agent: *\nAllow: /\n")
        self.assertEqual(ok.returncode, 0)


class PageTest(unittest.TestCase):
    m = load("ai-visibility-check", "check_page.py")

    def test_good_page(self):
        html = ('<html lang="en"><head><title>Linen dress | Example</title>'
                '<meta name="description" content="Midi dress in washed linen, made in Portugal, sizes 34 to 48, free returns within 30 days.">'
                '<link rel="canonical" href="https://example.com/p/dress">'
                '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Product","name":"Dress"}</script>'
                '</head><body><h1>Linen dress</h1></body></html>')
        r = self.m.analyse(html)
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["jsonld_types"], ["Product"])

    def test_problems(self):
        html = '<html><head><meta name="robots" content="noindex, follow"></head><body><h1>a</h1><h1>b</h1></body></html>'
        levels = {i["message"].split(" ")[0]: i["level"] for i in self.m.analyse(html)["issues"]}
        msgs = " ".join(i["message"] for i in self.m.analyse(html)["issues"])
        self.assertIn("noindex", msgs)
        self.assertIn("No <title>", msgs)
        self.assertIn("2 H1", msgs)
        self.assertTrue(levels)

    def test_invalid_jsonld(self):
        html = '<html lang="fr"><head><title>t</title><script type="application/ld+json">{bad</script></head></html>'
        msgs = " ".join(i["message"] for i in self.m.analyse(html)["issues"])
        self.assertIn("not valid JSON", msgs)


class LlmsTxtTest(unittest.TestCase):
    m = load("llms-txt", "check_llms_txt.py")
    GOOD = ("# Example Store\n\n> Linen clothing made in Portugal, shipped in the EU.\n\n"
            "## Products\n\n- [Dresses](https://example.com/collections/dresses): linen dresses\n\n"
            "## Optional\n\n- [Blog](https://example.com/blogs/news)\n")

    def test_good(self):
        errors, warnings, info = self.m.check(self.GOOD, "example.com")
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(info["links"], 2)

    def test_missing_h1_and_relative_link(self):
        errors, _, _ = self.m.check("Intro\n\n## Products\n\n- [A](/a): x\n")
        self.assertTrue(any("H1" in e for e in errors))
        self.assertTrue(any("absolute URL" in e for e in errors))

    def test_bad_list_item_and_other_domain(self):
        text = self.GOOD + "\n## More\n\n- just text\n- [Broken](https://example.com/x\n- [Etsy](https://www.etsy.com/shop/x)\n"
        errors, warnings, _ = self.m.check(text, "example.com")
        self.assertTrue(any("broken link item" in e for e in errors))
        self.assertTrue(any("without a link" in w for w in warnings))
        self.assertTrue(any("another site" in w for w in warnings))
        self.assertTrue(any("Optional" in w for w in warnings))

    def test_cli(self):
        r = run_cli("llms-txt", "check_llms_txt.py", tmp(self.GOOD, ".txt"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Format looks right", r.stdout)


class JsonLdTest(unittest.TestCase):
    m = load("structured-data", "check_jsonld.py")

    def test_good_product(self):
        js = ('{"@context":"https://schema.org","@type":"Product","name":"Dress","image":"https://e.x/i.jpg",'
              '"description":"d","sku":"S1","brand":{"@type":"Brand","name":"B"},'
              '"offers":{"@type":"Offer","url":"https://e.x/p","price":"89.00","priceCurrency":"EUR",'
              '"availability":"https://schema.org/InStock"}}')
        errors, warnings, found = self.m.check_text(js)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertIn("Product", found)

    def test_bad_offer(self):
        js = '{"@context":"https://schema.org","@type":"Product","name":"D","offers":{"@type":"Offer","price":"89,00","priceCurrency":"euro","availability":"Available"}}'
        errors, _, _ = self.m.check_text(js)
        text = " ".join(errors)
        self.assertIn("price '89,00'", text)
        self.assertIn("priceCurrency", text)
        self.assertIn("availability", text)

    def test_faq_and_graph_in_html(self):
        html = ('<script type="application/ld+json">{"@context":"https://schema.org","@graph":['
                '{"@type":"FAQPage","mainEntity":[{"@type":"Question","name":"Q?"}]},'
                '{"@type":"Organization","name":"X","url":"https://e.x"}]}</script>')
        errors, warnings, found = self.m.check_text(html)
        self.assertTrue(any("acceptedAnswer" in e for e in errors))
        self.assertTrue(any("logo" in w for w in warnings))
        self.assertIn("Organization", found)

    def test_invalid_and_missing(self):
        self.assertEqual(self.m.check_text("<html></html>")[0], ["No JSON-LD block found."])
        errors, _, _ = self.m.check_text('<script type="application/ld+json">{oops}</script>')
        self.assertTrue(errors[0].startswith("Block 1: invalid JSON"))

    def test_local_business(self):
        js = '{"@context":"https://schema.org","@type":"Store","name":"S"}'
        errors, warnings, _ = self.m.check_text(js)
        self.assertTrue(any("no address" in e for e in errors))
        self.assertTrue(any("telephone" in w for w in warnings))


class HolidaysTest(unittest.TestCase):
    m = load("holiday-calendar", "holidays.py")

    def test_easter(self):
        for y, d in ((2024, (3, 31)), (2025, (4, 20)), (2026, (4, 5)), (2027, (3, 28)), (2019, (4, 21))):
            self.assertEqual(self.m.easter(y), dt.date(y, *d))

    def test_french_mothers_day_pentecost_rule(self):
        self.assertEqual(self.m.mothers_day_fr(2020), dt.date(2020, 6, 7))
        self.assertEqual(self.m.mothers_day_fr(2024), dt.date(2024, 5, 26))
        self.assertEqual(self.m.mothers_day_fr(2026), dt.date(2026, 5, 31))

    def test_rules(self):
        def find(country, year, label):
            return next(d for d, n, _ in self.m.events(country, year) if n.startswith(label))
        self.assertEqual(find("US", 2025, "Black Friday"), dt.date(2025, 11, 28))
        self.assertEqual(find("US", 2026, "Black Friday"), dt.date(2026, 11, 27))
        self.assertEqual(find("US", 2026, "Cyber Monday"), dt.date(2026, 11, 30))
        self.assertEqual(find("US", 2026, "Mother's Day"), dt.date(2026, 5, 10))
        self.assertEqual(find("US", 2026, "Thanksgiving"), dt.date(2026, 11, 26))
        self.assertEqual(find("GB", 2026, "Mothering Sunday"), dt.date(2026, 3, 15))
        self.assertEqual(find("DE", 2026, "Vatertag"), dt.date(2026, 5, 14))
        self.assertEqual(find("FR", 2026, "Fête des pères"), dt.date(2026, 6, 21))
        self.assertEqual(find("ES", 2026, "Día de la Madre"), dt.date(2026, 5, 3))
        self.assertEqual(find("CA", 2026, "Thanksgiving"), dt.date(2026, 10, 12))
        self.assertEqual(find("US", 2026, "Memorial Day"), dt.date(2026, 5, 25))

    def test_sorted_and_cli(self):
        evs = self.m.events("IT", 2027)
        self.assertEqual([e[0] for e in evs], sorted(e[0] for e in evs))
        r = run_cli("holiday-calendar", "holidays.py", "--country", "fr", "--year", "2027", "--csv", "--lead-days", "45")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2027-05-30,Sunday,2027-04-15,Fête des mères", r.stdout)
        self.assertIn("Look up", r.stderr)
        bad = run_cli("holiday-calendar", "holidays.py", "--country", "XX")
        self.assertEqual(bad.returncode, 2)


class ReorderTest(unittest.TestCase):
    m = load("reorder-point", "reorder.py")

    def rows(self, *lines):
        import csv
        return list(csv.DictReader(lines))

    def test_formula(self):
        rows = self.rows("SKU,on_hand,sold_qty,lead_time_days,pack_size,unit_cost",
                         "A,10,60,7,12,2.5", "B,200,60,7,,", "C,5,0,7,,")
        out = {r["sku"]: r for r in self.m.compute(rows, period_days=30, safety_days=7, review_days=14)}
        a = out["A"]
        self.assertEqual(a["daily_sales"], 2.0)
        self.assertEqual(a["safety_stock"], 14)
        self.assertEqual(a["reorder_point"], 28)
        self.assertEqual(a["suggested_qty"], 48)  # 46 rounded up to cartons of 12
        self.assertEqual(a["order_cost"], 120.0)
        self.assertEqual(a["status"], "order now")
        self.assertEqual(out["B"]["status"], "ok")
        self.assertEqual(out["B"]["suggested_qty"], 0)
        self.assertEqual(out["C"]["status"], "no sales in period")

    def test_on_order_min_order_and_out_of_stock(self):
        rows = self.rows("sku,on_hand,on_order,sold_qty,lead_time_days,min_order", "D,0,0,30,10,100", "E,0,40,30,10,")
        out = {r["sku"]: r for r in self.m.compute(rows, 30, 7, 14)}
        self.assertEqual(out["D"]["status"], "order now (out of stock)")
        self.assertEqual(out["D"]["suggested_qty"], 100)  # 31 needed, supplier minimum 100
        self.assertEqual(out["E"]["status"], "ok")  # 40 on order > reorder point 17

    def test_errors(self):
        with self.assertRaises(ValueError):
            self.m.compute(self.rows("sku,on_hand,sold_qty", "A,1,2"))
        with self.assertRaises(ValueError):
            self.m.compute(self.rows("sku,on_hand,sold_qty,lead_time_days", "A,x,2,3"))
        with self.assertRaises(ValueError):
            self.m.compute(self.rows("sku,on_hand,sold_qty,lead_time_days", "A,-1,2,3"))

    def test_cli_semicolon(self):
        r = run_cli("reorder-point", "reorder.py", tmp("sku;on_hand;sold_qty;lead_time_days\nA;10;60;7\n"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("A,,order now", r.stdout)
        self.assertIn("1 item(s) to reorder", r.stderr)


class LandedCostTest(unittest.TestCase):
    m = load("supplier-compare", "landed_cost.py")

    def test_compute(self):
        import csv
        rows = list(csv.DictReader([
            "supplier,unit_price,quantity,shipping_total,other_fees_total,duty_rate_pct,fx_rate,moq,lead_time_days",
            "A,4.10,500,320,40,4,0.92,300,25", "B,5.20,500,90,0,0,1,600,7"]))
        out = self.m.compute(rows, sale_price=24.0, vat_rate=20)
        self.assertEqual([r["supplier"] for r in out], ["A", "B"])
        self.assertAlmostEqual(out[0]["landed_unit_cost"], 4.6088, places=4)
        self.assertAlmostEqual(out[1]["landed_unit_cost"], 5.38, places=4)
        self.assertIn("below MOQ 600", out[1]["flags"])
        self.assertEqual(out[0]["margin_per_unit"], round(20.0 - 2504.8 * 0.92 / 500, 2))

    def test_errors_and_cli(self):
        import csv
        with self.assertRaises(ValueError):
            self.m.compute(list(csv.DictReader(["supplier,unit_price,quantity", "A,1,0"])))
        r = run_cli("supplier-compare", "landed_cost.py", tmp("supplier;unit_price;quantity\nX;2,5;10\n"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("X,10,2.5,25.0,2.5", r.stdout)


class ConcordanceTest(unittest.TestCase):
    m = load("niche-research", "concordance.py")

    def test_readings(self):
        import csv
        rows = list(csv.DictReader([
            "niche,source,signal,date",
            "linen,google_trends,up,2026-12-01", "linen,google_suggest,up,2026-12-01", "linen,wikipedia,none,2026-12-01",
            "fidget,google_trends,down,2026-12-01", "fidget,google_trends,up,2026-11-01", "fidget,youtube,down,2026-12-01",
            "candles,pinterest,stable,2026-12-01",
        ]))
        out = {r["niche"]: r for r in self.m.tally(rows)}
        self.assertEqual(out["linen"]["reading"], "rising, confirmed by 2 sources")
        self.assertEqual(out["linen"]["sources_checked"], 3)
        self.assertEqual(out["fidget"]["down"], 2)  # the older "up" line is replaced by the newer "down"
        self.assertTrue(out["fidget"]["reading"].startswith("falling"))
        self.assertEqual(out["candles"]["reading"], "only one source: not confirmed")

    def test_bad_signal(self):
        import csv
        with self.assertRaises(ValueError):
            self.m.tally(list(csv.DictReader(["niche,source,signal", "a,b,maybe"])))


class SnapshotTest(unittest.TestCase):
    m = load("competitor-watch", "diff_snapshots.py")

    def test_price_parsing(self):
        self.assertEqual(self.m._price("1.234,56 €"), 1234.56)
        self.assertEqual(self.m._price("$1,234.56"), 1234.56)
        self.assertEqual(self.m._price("12,90"), 12.9)
        self.assertIsNone(self.m._price("free"))

    def test_diff(self):
        before = self.m.load("url,title,price,in_stock\n/a,A,10,yes\n/b,B,20,yes\n/c,C,30,no\n")
        after = self.m.load("url,title,price,in_stock\n/a,A,8,yes\n/b,B,20.1,no\n/d,D,5,yes\n")
        d = self.m.diff(before, after, min_change_pct=1)
        self.assertEqual([k for k, _ in d["new"]], ["/d"])
        self.assertEqual([k for k, _ in d["removed"]], ["/c"])
        self.assertEqual(len(d["prices"]), 1)  # B moved 0.5 %, below the 1 % threshold
        self.assertAlmostEqual(d["prices"][0][4], -20.0)
        self.assertEqual(d["stock"], [("/b", "B", "out of stock")])

    def test_cli(self):
        r = run_cli("competitor-watch", "diff_snapshots.py", tmp("url,title,price\n/a,A,10\n"), tmp("url,title,price\n/a,A,12\n"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("A: 10 -> 12 (+20.0%)", r.stdout)


class NapTest(unittest.TestCase):
    m = load("local-seo", "nap_check.py")

    def test_compare(self):
        import csv
        rows = list(csv.DictReader([
            "source,name,address,phone,website",
            "website,Atelier Example,12 rue des Fleurs 69002 Lyon,04 78 00 00 00,https://example.com",
            "google,Atelier Example,12 r. des Fleurs 69002 Lyon,+33 4 78 00 00 00,example.com/",
            "facebook,Atelier Example Lyon,12 rue des Fleurs,04 78 00 00 01,",
        ]))
        ref, report = self.m.compare(rows, "website", "33")
        self.assertEqual(ref, "website")
        rep = dict(report)
        self.assertEqual(rep["google"], [])
        fields = {f for f, *_ in rep["facebook"]}
        self.assertEqual(fields, {"name", "address", "phone", "website"})

    def test_phone_without_country_code(self):
        self.assertNotEqual(self.m.norm_phone("+33 4 78 00 00 00"), self.m.norm_phone("04 78 00 00 00"))
        self.assertEqual(self.m.norm_phone("0033 4 78 00 00 00", "33"), "0478000000")

    def test_cli(self):
        path = tmp("source,name,phone\nsite,A,01\nmaps,A,02\n")
        r = run_cli("local-seo", "nap_check.py", path)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FIX       maps: phone different", r.stdout)


class RankDiffTest(unittest.TestCase):
    m = load("keyword-tracking", "rank_diff.py")

    def test_compare(self):
        before = self.m.load("keyword,position,url\nlinen dress,12,/a\nlinen shirt,4,/b\nlinen skirt,30,/c\nlinen bag,-,\n")
        after = self.m.load("Top queries,Position,url\nlinen dress,8.4,/a\nlinen shirt,15,/b\nlinen skirt,29,/d\nlinen bag,50,\nnew one,3,\n")
        r = self.m.compare(before, after, top=10, min_move=3)
        self.assertEqual([x[0] for x in r["entered"]], ["linen dress"])
        self.assertEqual([x[0] for x in r["left"]], ["linen shirt"])
        self.assertEqual([x[0] for x in r["gains"]], ["linen dress"])
        self.assertEqual([x[0] for x in r["losses"]], ["linen shirt"])
        self.assertEqual(r["url_changes"], [("linen skirt", "/c", "/d")])
        self.assertEqual(r["new_keywords"], [("new one", 3.0)])

    def test_missing_columns(self):
        with self.assertRaises(ValueError):
            self.m.load("word,pos\na,1\n")


class AiReferrersTest(unittest.TestCase):
    m = load("ai-traffic-check", "ai_referrers.py")

    def test_count(self):
        import csv
        rows = list(csv.DictReader([
            "Session source,Sessions", "google,1000", "chatgpt.com,30", "perplexity.ai,10",
            "www.youtube.com,50", "l.facebook.com,10", "Total,1100",
        ]))
        total, ai, per = self.m.count(rows, self.m.AI_DOMAINS)
        self.assertEqual(total, 1100)  # the export's own "Total" line is skipped
        self.assertEqual(ai, 40)
        self.assertEqual(per, {"ChatGPT": 30, "Perplexity": 10})

    def test_cli_skips_comments_and_extra_domain(self):
        data = "# GA4 export\n# dates\nsource,sessions\nchat.mistral.ai,5\nnewbot.example,5\ngoogle,90\n"
        r = run_cli("ai-traffic-check", "ai_referrers.py", tmp(data), "--extra-domain", "newbot.example=New Bot")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("From AI assistants: 10 (10.00%)", r.stdout)
        self.assertIn("New Bot: 5", r.stdout)

    def test_no_false_positive(self):
        for s in ("youtube.com", "notchatgpt.community", "google / organic", "mychatgpt.com.evil"):
            self.assertIsNone(self.m.classify(s, self.m.AI_DOMAINS), s)
        self.assertEqual(self.m.classify("https://www.perplexity.ai/search", self.m.AI_DOMAINS), "Perplexity")


class GeoScoreTest(unittest.TestCase):
    m = load("geo-audit", "geo_score.py")

    def test_template_covers_every_family(self):
        rows = self.m.load(self.m.template_csv())
        self.assertEqual({r["family"] for r in rows}, set(self.m.FAMILIES))
        self.assertEqual(sum(w for w, _ in self.m.FAMILIES.values()), 100)
        r = self.m.score(rows)
        self.assertIsNone(r["overall"])  # nothing checked yet
        self.assertEqual(r["coverage"], 0)

    def test_method(self):
        csv_text = (
            "family,criterion,status,blocking,effort\n"
            "crawler_access,robots,fail,yes,low\n"
            "crawler_access,noindex,pass,yes,low\n"
            "llms_txt,file,partial,,\n"
            "entity,about,pass,,\n"
            "entity,wikidata,na,,\n"
            "freshness,dates,unknown,,\n"
        )
        r = self.m.score(self.m.load(csv_text))
        self.assertEqual(r["families"]["crawler_access"], 50.0)
        self.assertEqual(r["families"]["llms_txt"], 50.0)
        self.assertEqual(r["families"]["entity"], 100.0)
        self.assertIsNone(r["families"]["freshness"])
        # (20 x 50 + 5 x 50 + 15 x 100) / (20 + 5 + 15)
        self.assertEqual(r["overall"], 68.8)
        self.assertEqual(r["coverage"], 0.8)  # 4 checked of 5 that apply
        self.assertEqual(r["blocking_failures"], ["robots"])
        self.assertEqual(r["actions"][0]["criterion"], "robots")
        self.assertEqual(r["actions"][0]["gain"], 25.0)  # crawler_access 50 -> 100

    def test_order_by_gain_per_effort(self):
        csv_text = (
            "family,criterion,status,effort\n"
            "citable_content,guide,fail,high\n"
            "citable_content,faq,fail,low\n"
            "citable_content,answer,pass,low\n"
        )
        r = self.m.score(self.m.load(csv_text))
        self.assertEqual([a["criterion"] for a in r["actions"]], ["faq", "guide"])
        self.assertFalse(r["incomplete"])

    def test_errors(self):
        for bad in ("family,criterion,status\nmagic,x,pass\n", "family,criterion,status\nentity,x,maybe\n",
                    "family,criterion,status,effort\nentity,x,pass,huge\n", "family,criterion,status\nentity,,pass\n"):
            with self.assertRaises(ValueError):
                self.m.load(bad)

    def test_cli(self):
        r = run_cli("geo-audit", "geo_score.py", "--template")
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.startswith("family,criterion,blocking,effort,status,note"))
        path = tmp("family;criterion;status;blocking\ncrawler_access;robots;fail;oui\nentity;about;partiel;\n")
        r = run_cli("geo-audit", "geo_score.py", path)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("GEO score: 21.4 / 100", r.stdout)  # (20 x 0 + 15 x 50) / 35
        self.assertIn("[fail, +57.1 pts, effort medium] robots", r.stdout)  # 78.57 - 21.43, rounded once
        self.assertIn("BLOCKING", r.stdout)
        bad = run_cli("geo-audit", "geo_score.py", tmp("family,criterion,status\nx,y,pass\n"))
        self.assertEqual(bad.returncode, 2)


class CitabilityTest(unittest.TestCase):
    m = load("geo-content", "citability_check.py")

    def test_good_markdown(self):
        md = ("# Which yoga mat for a hard floor?\n\nA 6 mm rubber mat is the safest choice. It does not slide.\n\n"
              "Last updated: 2026-11-30\n\n## How thick should it be?\n\nBetween 4 and 6 mm, says [a guide](https://www.example.org/g).\n\n"
              "| Mat | Thickness |\n|---|---|\n| Home | 6 mm |\n")
        r = self.m.analyse(md, "md")
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["question_headings"], 2)
        self.assertEqual(r["tables"], 1)
        self.assertEqual(r["first_paragraph_words"], 13)

    def test_weak_html(self):
        long_intro = "Discover our amazing mats, the best choice and number one. " + "word " * 70
        html = (f"<html><body><header><h1>Mats</h1></header><nav><p>Menu 1</p></nav><p>{long_intro}</p>"
                "<p>Left open<p>Weighs 2 kg</body></html>")
        r = self.m.analyse(html, "html")
        levels = {i["message"].split(":")[0]: i["level"] for i in r["issues"]}
        self.assertIn("No question heading", levels)
        self.assertIn("No outbound link", levels)
        self.assertEqual(r["claims_to_check"], ["best", "number one"])
        self.assertGreater(r["first_paragraph_words"], 60)
        self.assertEqual(r["sentences_with_figure"], 1)  # "Menu 1" in <nav> is skipped, "2 kg" is read
        self.assertTrue(any("First paragraph" in i["message"] for i in r["issues"]))

    def test_date_from_markup_and_no_false_claim(self):
        html = ('<html><head><script type="application/ld+json">{"dateModified": "2026-12-01"}</script></head>'
                "<body><h1>Size guide?</h1><p>Taille unique, garantie légale de 2 ans.</p></body></html>")
        r = self.m.analyse(html, "html")
        self.assertTrue(r["update_date"])
        self.assertEqual(r["claims_to_check"], [])

    def test_cli(self):
        r = run_cli("geo-content", "citability_check.py", tmp("# T\n\nShort answer.\n", ".md"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("First paragraph: 2 words", r.stdout)
        r = run_cli("geo-content", "citability_check.py", "-", "--format", "html", stdin="<h1>T</h1>")
        self.assertIn("[high] No paragraph after the main heading", r.stdout)


class CitationRateTest(unittest.TestCase):
    m = load("geo-prompt-test", "citation_rate.py")

    def grid(self, n_yes, n_no, assistant="ChatGPT", competitors=""):
        lines = ["question,assistant,cited,rank,competitors,sources"]
        lines += [f"q{i},{assistant},yes,1,{competitors},https://www.shop.example/p" for i in range(n_yes)]
        lines += [f"r{i},{assistant},no,,{competitors},reddit.com" for i in range(n_no)]
        return "\n".join(lines) + "\n"

    def test_wilson(self):
        lo, hi = self.m.wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=3)
        self.assertAlmostEqual(hi, 0.7634, places=3)
        self.assertEqual(self.m.wilson(0, 0), (0.0, 0.0))

    def test_small_group_has_no_percentage(self):
        rows, skipped = self.m.load(self.grid(2, 3) + "q9,ChatGPT,,,,\n")
        self.assertEqual(skipped, 1)
        r = self.m.analyse(rows, "Shop")
        self.assertEqual(r["overall"]["cited"], 2)
        self.assertIsNone(r["overall"]["rate"])
        self.assertIsNone(r["share_of_mentions"])
        self.assertTrue(r["small_sample"])

    def test_rates_share_and_sources(self):
        rows, _ = self.m.load(self.grid(4, 8, competitors="Brand A; Shop | brand-a"))
        r = self.m.analyse(rows, "Shop", "https://shop.example/")
        self.assertEqual(r["overall"]["rate"], round(4 / 12, 4))
        self.assertEqual(r["competitors"], [("Brand A", 12)])  # "brand-a" is the same name; "Shop" is the brand
        self.assertEqual(r["share_of_mentions"], round(4 / 16, 4))
        self.assertEqual(r["ahead_of_brand"], [("Brand A", 12)])
        self.assertEqual(dict(r["sources"]), {"shop.example": 4, "reddit.com": 8})
        self.assertEqual(r["answers_citing_domain"], 4)
        self.assertEqual(r["assistants"]["ChatGPT"]["average_rank"], 1)

    def test_errors(self):
        for bad in ("question,assistant\nq,a\n", "question,assistant,cited\nq,a,maybe\n",
                    "question,assistant,cited,rank\nq,a,yes,first\n", "question,assistant,cited,rank\nq,a,yes,0\n"):
            with self.assertRaises(ValueError):
                self.m.load(bad)

    def test_cli(self):
        q = tmp("# comment\nWhere to buy linen?\nLinen or cotton?\n", ".txt")
        r = run_cli("geo-prompt-test", "citation_rate.py", "--template", q, "--assistants", "ChatGPT, Gemini")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(r.stdout.strip().splitlines()), 1 + 2 * 2)
        self.assertIn(",Linen or cotton?,Gemini,", r.stdout)
        r = run_cli("geo-prompt-test", "citation_rate.py", tmp(self.grid(5, 5)), "--brand", "Shop")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("5 of 10 = 50 % (95 % range 24 to 76 %)", r.stdout)
        self.assertIn("SMALL SAMPLE", r.stdout)
        r = run_cli("geo-prompt-test", "citation_rate.py", tmp(self.grid(1, 1)))
        self.assertEqual(r.returncode, 2)  # --brand is required


class OnPageTest(unittest.TestCase):
    m = load("seo-onpage", "onpage_check.py")
    GOOD = (
        '<!doctype html><html lang="fr"><head><title>Robe midi en lin lavé, fabriquée au Portugal | Shop</title>'
        '<meta name="description" content="Robe midi en lin lavé, tailles 34 à 46, livrée en 2 à 4 jours en France, retours gratuits sous 30 jours.">'
        '<meta name="viewport" content="width=device-width"><link rel="canonical" href="https://shop.example/p/robe">'
        '<link rel="alternate" hreflang="fr" href="https://shop.example/p/robe">'
        '<link rel="alternate" hreflang="x-default" href="https://shop.example/en/p/robe">'
        '<meta property="og:title" content="Robe"><meta property="og:image" content="https://shop.example/a.jpg">'
        '<script src="/app.js" defer></script></head><body><h1>Robe midi en lin</h1><h2>Tailles</h2>'
        '<img src="a.jpg" alt="Robe vue de face" width="800" height="1000">'
        '<a href="/collections/robes">Toutes les robes</a><a href="https://other.example/">Source</a></body></html>'
    )

    def test_good_page(self):
        r = self.m.analyse(self.GOOD, "https://shop.example/p/robe")
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["links"], {"internal": 1, "external": 1})

    def test_problems(self):
        html = ('<html><head><title>Robe</title><meta name="robots" content="noindex">'
                '<link rel="canonical" href="/p/other"><link rel="alternate" hreflang="english" href="/en/robe">'
                '<script src="/x.js"></script></head><body><h1>A</h1><h4>B</h4>'
                '<img src="x.jpg" loading="lazy"><a href="/a"></a><a href="/b" rel="nofollow">Click here</a>'
                '<a href="/c"><img src="z.jpg" alt="Robe" width="1" height="1"></a></body></html>')
        r = self.m.analyse(html, "https://shop.example/p/robe")
        text = " ".join(i["message"] for i in r["issues"])
        for expected in ("noindex", "Canonical points to another URL", "hreflang codes not valid: english",
                         "must be absolute", "does not include this page", "without an alt attribute",
                         "H1 -> H4", "lazy-loaded", "1 link(s) with no text", "click here", "marked nofollow",
                         "without async or defer", "No meta viewport", "No meta description"):
            self.assertIn(expected, text)
        self.assertEqual([i["level"] for i in r["issues"] if "noindex" in i["message"]], ["high"])
        self.assertNotIn("No internal link", text)  # an image link with alt text counts

    def test_without_url_and_cli(self):
        r = self.m.analyse(self.GOOD)
        self.assertEqual(r["links"], {"total": 2})
        out = run_cli("seo-onpage", "onpage_check.py", tmp(self.GOOD, ".html"), "--url", "https://shop.example/p/robe")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("No problem found by this check.", out.stdout)
        bad = run_cli("seo-onpage", "onpage_check.py", tmp(self.GOOD, ".html"), "--url", "shop.example")
        self.assertEqual(bad.returncode, 2)


class AllScriptsHelpTest(unittest.TestCase):
    def test_help_runs(self):
        for skill in sorted(os.listdir(os.path.join(ROOT, "skills"))):
            sdir = os.path.join(ROOT, "skills", skill, "scripts")
            if not os.path.isdir(sdir):
                continue
            for f in sorted(os.listdir(sdir)):
                if f.endswith(".py"):
                    r = run_cli(skill, f, "--help")
                    self.assertEqual(r.returncode, 0, f"{skill}/{f}: {r.stderr}")
                    self.assertIn("usage", r.stdout.lower())


if __name__ == "__main__":
    unittest.main()
