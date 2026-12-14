#!/usr/bin/env python3
"""Extract and check schema.org JSON-LD from an HTML page or a JSON file.

Usage:
    python3 check_jsonld.py page.html
    python3 check_jsonld.py product.json
    cat page.html | python3 check_jsonld.py -

Offline only. Checks common required (ERROR) and recommended (warning) fields
for Product, Offer, Organization, LocalBusiness, FAQPage and BreadcrumbList.
It is a first pass, not a replacement for Google's Rich Results Test.
Exit code 1 if an error is found.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser

AVAILABILITY = {
    "InStock", "OutOfStock", "PreOrder", "BackOrder", "Discontinued", "InStoreOnly",
    "LimitedAvailability", "OnlineOnly", "SoldOut", "PreSale", "MadeToOrder",
}
LOCAL_TYPES = {"LocalBusiness", "Store", "ClothingStore", "ShoeStore", "JewelryStore", "FurnitureStore",
               "HomeGoodsStore", "ElectronicsStore", "BookStore", "GardenStore", "HardwareStore",
               "PetStore", "SportingGoodsStore", "ToyStore", "Florist", "Bakery", "Restaurant",
               "CafeOrCoffeeShop", "HealthAndBeautyBusiness", "BeautySalon", "HairSalon"}


class _Extractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.blocks, self._in, self._buf = [], False, []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script" and a.get("type", "").lower().strip() == "application/ld+json":
            self._in, self._buf = True, []

    def handle_endtag(self, tag):
        if tag == "script" and self._in:
            self.blocks.append("".join(self._buf))
            self._in = False

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)


def extract_blocks(text):
    if text.lstrip().startswith(("{", "[")):
        return [text]
    p = _Extractor()
    p.feed(text)
    return p.blocks


def _types(node):
    t = node.get("@type")
    if isinstance(t, list):
        return {str(x) for x in t}
    return {str(t)} if t else set()


def _nodes(data):
    """Yield every dict that has an @type, including @graph members and nested ones."""
    if isinstance(data, dict):
        if "@type" in data:
            yield data
        for v in data.values():
            yield from _nodes(v)
    elif isinstance(data, list):
        for v in data:
            yield from _nodes(v)


def _as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def check_offer(o, where, errors, warnings):
    if "price" not in o and "priceSpecification" not in o and "lowPrice" not in o:
        errors.append(f"{where}: Offer has no price.")
    price = o.get("price", o.get("lowPrice"))
    if price is not None and not re.fullmatch(r"\d+(\.\d+)?", str(price)):
        errors.append(f"{where}: price '{price}' must be a number with a dot (no currency sign, no comma).")
    if "priceCurrency" not in o and "priceSpecification" not in o:
        errors.append(f"{where}: Offer has no priceCurrency (ISO 4217 code such as EUR).")
    elif "priceCurrency" in o and not re.fullmatch(r"[A-Z]{3}", str(o["priceCurrency"])):
        errors.append(f"{where}: priceCurrency '{o['priceCurrency']}' is not a 3-letter ISO code.")
    av = o.get("availability")
    if av is None:
        warnings.append(f"{where}: Offer has no availability.")
    else:
        short = str(av).rsplit("/", 1)[-1]
        if short not in AVAILABILITY:
            errors.append(f"{where}: availability '{av}' is not a schema.org ItemAvailability value.")
    if "url" not in o:
        warnings.append(f"{where}: Offer has no url.")


def check_node(node, idx, errors, warnings):
    types = _types(node)
    where = f"#{idx} {'/'.join(sorted(types))}"
    if "Product" in types:
        if not node.get("name"):
            errors.append(f"{where}: Product has no name.")
        if not any(k in node for k in ("offers", "review", "aggregateRating")):
            errors.append(f"{where}: Product needs offers, review or aggregateRating.")
        for k in ("image", "description", "brand"):
            if k not in node:
                warnings.append(f"{where}: Product has no {k}.")
        if not any(k in node for k in ("sku", "gtin", "gtin8", "gtin12", "gtin13", "gtin14", "mpn")):
            warnings.append(f"{where}: Product has no sku, gtin or mpn.")
        for o in _as_list(node.get("offers")):
            if isinstance(o, dict):
                if "AggregateOffer" in _types(o):
                    if "lowPrice" not in o:
                        errors.append(f"{where}: AggregateOffer has no lowPrice.")
                    if "priceCurrency" not in o:
                        errors.append(f"{where}: AggregateOffer has no priceCurrency.")
                else:
                    check_offer(o, where, errors, warnings)
        ar = node.get("aggregateRating")
        if isinstance(ar, dict):
            if "ratingValue" not in ar or not any(k in ar for k in ("reviewCount", "ratingCount")):
                errors.append(f"{where}: aggregateRating needs ratingValue and reviewCount or ratingCount.")
            warnings.append(f"{where}: aggregateRating present; make sure these reviews are real and visible on the page.")
    if "Organization" in types or "OnlineStore" in types:
        for k in ("name", "url"):
            if not node.get(k):
                errors.append(f"{where}: Organization has no {k}.")
        if "logo" not in node:
            warnings.append(f"{where}: Organization has no logo.")
    if types & LOCAL_TYPES:
        if not node.get("name"):
            errors.append(f"{where}: no name.")
        if "address" not in node:
            errors.append(f"{where}: no address.")
        for k in ("telephone", "openingHoursSpecification", "geo", "url"):
            if k not in node and not (k == "openingHoursSpecification" and "openingHours" in node):
                warnings.append(f"{where}: no {k}.")
    if "FAQPage" in types:
        qs = _as_list(node.get("mainEntity"))
        if not qs:
            errors.append(f"{where}: FAQPage has no mainEntity questions.")
        for n, q in enumerate(qs, 1):
            if not isinstance(q, dict) or "Question" not in _types(q):
                errors.append(f"{where}: item {n} is not a Question.")
                continue
            if not q.get("name"):
                errors.append(f"{where}: question {n} has no name (the question text).")
            ans = q.get("acceptedAnswer")
            if not isinstance(ans, dict) or not ans.get("text"):
                errors.append(f"{where}: question {n} has no acceptedAnswer.text.")
    if "BreadcrumbList" in types:
        items = _as_list(node.get("itemListElement"))
        if not items:
            errors.append(f"{where}: BreadcrumbList has no itemListElement.")
        for n, it in enumerate(items, 1):
            if not isinstance(it, dict) or "position" not in it or not (it.get("name") or isinstance(it.get("item"), dict)):
                errors.append(f"{where}: breadcrumb item {n} needs position and name.")


def check_text(text):
    errors, warnings, found = [], [], []
    blocks = extract_blocks(text)
    if not blocks:
        return ["No JSON-LD block found."], [], []
    for b, block in enumerate(blocks, 1):
        try:
            data = json.loads(block)
        except ValueError as e:
            errors.append(f"Block {b}: invalid JSON ({e.msg} at line {e.lineno}).")
            continue
        roots = _as_list(data)
        for r in roots:
            if isinstance(r, dict) and "@context" not in r and "@graph" not in r:
                warnings.append(f"Block {b}: no @context (expected https://schema.org).")
        for node in _nodes(data):
            found.append("/".join(sorted(_types(node))))
            check_node(node, len(found), errors, warnings)
    return errors, warnings, found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="HTML or JSON file, or - for standard input")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8", errors="replace").read()
    errors, warnings, found = check_text(text)
    print("Types found: " + (", ".join(found) if found else "none"))
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"warning {w}")
    if not errors and not warnings:
        print("No problem found by this check.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
