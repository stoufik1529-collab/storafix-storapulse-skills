#!/usr/bin/env python3
"""Check which search and AI crawlers a robots.txt file allows.

Usage:
    python3 check_robots.py robots.txt [--path /some/path] [--agent Name]
    cat robots.txt | python3 check_robots.py - --path /products/

Offline only: reads a local file or standard input, never the network.
Matching follows RFC 9309: the group whose user-agent equals the crawler
token (case-insensitive) applies, otherwise the "*" group; the longest
matching rule wins, and "allow" wins a tie. "*" and "$" are supported.
"""
import argparse
import re
import sys

# (token, who runs it, what it is used for)
AGENTS = [
    ("Googlebot", "Google", "Google Search crawling"),
    ("Bingbot", "Microsoft", "Bing Search crawling (also feeds Copilot answers)"),
    ("OAI-SearchBot", "OpenAI", "ChatGPT search results"),
    ("ChatGPT-User", "OpenAI", "pages opened when a ChatGPT user asks"),
    ("GPTBot", "OpenAI", "model training"),
    ("Claude-SearchBot", "Anthropic", "Claude search results"),
    ("Claude-User", "Anthropic", "pages opened when a Claude user asks"),
    ("ClaudeBot", "Anthropic", "model training"),
    ("PerplexityBot", "Perplexity", "Perplexity search results"),
    ("Perplexity-User", "Perplexity", "pages opened when a Perplexity user asks"),
    ("Google-Extended", "Google", "control token: use of content for Gemini training and grounding, not a crawler"),
    ("Applebot", "Apple", "Siri and Spotlight search"),
    ("Applebot-Extended", "Apple", "control token: use of content for Apple AI training, not a crawler"),
    ("Meta-ExternalAgent", "Meta", "model training and AI products"),
    ("MistralAI-User", "Mistral AI", "pages opened when a Le Chat user asks"),
    ("CCBot", "Common Crawl", "open web archive often used for training"),
    ("Amazonbot", "Amazon", "Alexa and Amazon services"),
    ("Bytespider", "ByteDance", "crawling for ByteDance products"),
]


def parse(text):
    """Return a list of groups: {"agents": [lowercase tokens], "rules": [(kind, path)]}."""
    groups = []
    current = None
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            if current is None or not last_was_agent:
                current = {"agents": [], "rules": []}
                groups.append(current)
            current["agents"].append(value.lower())
            last_was_agent = True
        elif key in ("allow", "disallow"):
            last_was_agent = False
            if current is None:
                continue
            current["rules"].append((key, value))
        else:
            # sitemap, crawl-delay and unknown lines do not end a group
            last_was_agent = False
    return groups


def rules_for(groups, agent):
    token = agent.lower()
    exact = [g for g in groups if token in g["agents"]]
    chosen = exact or [g for g in groups if "*" in g["agents"]]
    rules = []
    for g in chosen:
        rules.extend(g["rules"])
    return rules, bool(exact)


def _pattern_to_regex(pattern):
    anchored = pattern.endswith("$")
    if anchored:
        pattern = pattern[:-1]
    body = "".join(".*" if ch == "*" else re.escape(ch) for ch in pattern)
    return re.compile("^" + body + ("$" if anchored else ""))


def is_allowed(rules, path):
    if path == "/robots.txt":
        return True, None
    best = None  # (length, kind, pattern)
    for kind, pattern in rules:
        if pattern == "":
            continue  # "Disallow:" with no value blocks nothing
        if _pattern_to_regex(pattern).match(path):
            length = len(pattern)
            if best is None or length > best[0] or (length == best[0] and kind == "allow"):
                best = (length, kind, pattern)
    if best is None:
        return True, None
    return best[1] == "allow", f"{best[1]}: {best[2]}"


def report(text, path, agents):
    groups = parse(text)
    rows = []
    for token, owner, use in agents:
        rules, specific = rules_for(groups, token)
        allowed, rule = is_allowed(rules, path)
        rows.append({
            "agent": token, "owner": owner, "use": use, "allowed": allowed,
            "rule": rule or "no matching rule", "group": token if specific else "*",
        })
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="robots.txt file, or - for standard input")
    ap.add_argument("--path", default="/", help="URL path to test (default: /)")
    ap.add_argument("--agent", action="append", help="test only this user-agent token (repeatable)")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8", errors="replace").read()
    agents = AGENTS
    if args.agent:
        known = {a[0].lower(): a for a in AGENTS}
        agents = [known.get(a.lower(), (a, "?", "custom agent")) for a in args.agent]
    path = args.path if args.path.startswith("/") else "/" + args.path
    rows = report(text, path, agents)
    print(f"Path tested: {path}")
    width = max(len(r["agent"]) for r in rows)
    for r in rows:
        status = "allowed" if r["allowed"] else "BLOCKED"
        print(f"{r['agent']:<{width}}  {status:<8} group {r['group']:<{width}}  ({r['rule']})  {r['owner']}: {r['use']}")
    blocked_search = [r["agent"] for r in rows if not r["allowed"] and r["agent"] in
                      ("Googlebot", "Bingbot", "OAI-SearchBot", "Claude-SearchBot", "PerplexityBot")]
    if blocked_search:
        print("\nWarning: search crawlers blocked on this path: " + ", ".join(blocked_search))
    print("\nNote: robots.txt is a request, not a lock. Blocking a training bot does not remove pages from search results.")
    return 1 if blocked_search else 0


if __name__ == "__main__":
    sys.exit(main())
