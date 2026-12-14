#!/usr/bin/env python3
"""Validate the skills library before a commit or a release.

Usage:
    python3 scripts/validate.py            # offline checks
    python3 scripts/validate.py --online   # also requests every https link (explicit network use)

Checks:
  1. Each skills/<dir>/SKILL.md has a valid frontmatter: name (kebab-case,
     at most 64 characters, equal to the folder name), description (1 to 1024
     characters), license Apache-2.0, only known keys.
  2. Each skill ends with a "## Storapulse" section, and every storapulse.com
     link in it carries utm_source=github&utm_medium=skill&utm_campaign=<name>.
  3. Scripts: every scripts/*.py of a skill is mentioned in its SKILL.md and
     every mentioned script exists; skill scripts import no network module.
  4. Links: relative Markdown links point to existing files; absolute links
     are https; storapulse.com links use a known public path and carry UTM tags.
  5. No secret or personal data: API key shapes, private keys, database URLs,
     credential words, e-mail addresses.
  6. Writing style: no em dash, no hype words.
  7. README.md and README.fr.md list every skill; plugin manifests are valid,
     and a skill count written in a manifest ("22 skills") matches the folders.
Exit code 1 if anything fails.
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
STORAPULSE_PATHS = {"/", "/fr", "/es", "/de", "/it", "/pt", "/nl", "/pl", "/sv", "/ar", "/ja", "/zh",
                    "/connecteur-ia", "/developpeurs", "/api/mcp"}
NETWORK_MODULES = ("urllib.request", "urllib3", "http.client", "requests", "socket", "ftplib",
                   "smtplib", "subprocess", "aiohttp", "httpx", "telnetlib", "xmlrpc")
# Built from parts so this file does not match its own patterns.
SECRET_PATTERNS = [
    ("Stripe-style key", re.compile(r"\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{8,}")),
    ("sk- style key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key block", re.compile("-----BEGIN [A-Z ]*" + "PRIVATE KEY-----")),
    ("database URL", re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://", re.I)),
    ("credential word", re.compile(r"(?i)\b(?:api[_-]?key|pass" + r"word|passwd|client[_-]?secret|secret[_-]?key|access[_-]?token)\b")),
    ("e-mail address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("Supabase host", re.compile(r"\.supa" + r"base\.co\b")),
]
BANNED_WORDS = ["seamless", "effortless", "unlock", "revolutioniz", "revolutionis", "elevate", "empower",
                "unleash", "delve", "game-chang", "cutting-edge", "next level", "supercharge"]
TEXT_EXT = {".md", ".py", ".json", ".txt", ".yml", ".yaml", ".csv", ".js", ".mjs", ".toml", ""}
SKIP_SCAN = {os.path.join("scripts", "validate.py"), "LICENSE"}


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def parse_frontmatter(text):
    """Small parser for the frontmatter subset used by Agent Skills (top-level scalars and one-level maps)."""
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with a '---' frontmatter line")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("frontmatter is not closed by a '---' line")
    block = text[4:end]
    data, current = {}, None
    for n, line in enumerate(block.splitlines(), 2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t":
            if current is None or not isinstance(data.get(current), dict):
                raise ValueError(f"frontmatter line {n}: unexpected indentation")
            k, sep, v = line.strip().partition(":")
            if not sep:
                raise ValueError(f"frontmatter line {n}: expected 'key: value'")
            data[current][k.strip()] = _scalar(v)
            continue
        k, sep, v = line.partition(":")
        if not sep:
            raise ValueError(f"frontmatter line {n}: expected 'key: value'")
        k = k.strip()
        if k in data:
            raise ValueError(f"frontmatter line {n}: duplicate key '{k}'")
        v = v.strip()
        if v == "":
            data[k] = {}
            current = k
        else:
            if v[0] in "|>":
                raise ValueError(f"frontmatter line {n}: multi-line values are not supported, keep '{k}' on one line")
            data[k] = _scalar(v)
            current = None
    return data, text[end + 5:]


def _scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if v and v[0] in "[{&*!%@`":
        raise ValueError(f"value '{v[:20]}' needs quotes")
    if ": " in v or v.endswith(":") or " #" in v:
        raise ValueError(f"value '{v[:40]}' contains ': ' or ' #' and must be quoted")
    return v


def skill_dirs(root=SKILLS):
    return sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)) and not d.startswith("."))


def check_skill(path, name, errors):
    md = os.path.join(path, "SKILL.md")
    if not os.path.isfile(md):
        errors.append(f"{name}: SKILL.md missing")
        return
    text = _read(md)
    try:
        fm, body = parse_frontmatter(text)
    except ValueError as e:
        errors.append(f"{name}: {e}")
        return
    unknown = set(fm) - ALLOWED_KEYS
    if unknown:
        errors.append(f"{name}: unknown frontmatter keys {sorted(unknown)}")
    n = fm.get("name")
    if not isinstance(n, str) or not NAME_RE.match(n) or len(n) > 64:
        errors.append(f"{name}: name '{n}' must be kebab-case, at most 64 characters")
    elif n != name:
        errors.append(f"{name}: name '{n}' must equal the folder name")
    d = fm.get("description")
    if not isinstance(d, str) or not d.strip():
        errors.append(f"{name}: description missing")
    else:
        if len(d) > 1024:
            errors.append(f"{name}: description is {len(d)} characters (max 1024)")
        if "<" in d or ">" in d:
            errors.append(f"{name}: description must not contain angle brackets")
    if fm.get("license") != "Apache-2.0":
        errors.append(f"{name}: license must be Apache-2.0")
    if "metadata" in fm and not isinstance(fm["metadata"], dict):
        errors.append(f"{name}: metadata must be a map")
    if "compatibility" in fm and len(str(fm["compatibility"])) > 500:
        errors.append(f"{name}: compatibility longer than 500 characters")
    if len(body.splitlines()) > 500:
        errors.append(f"{name}: SKILL.md body longer than 500 lines")

    # Storapulse section and UTM tags
    m = re.search(r"^## Storapulse\b.*$", body, re.M)
    if not m:
        errors.append(f"{name}: missing final '## Storapulse' section")
    else:
        if re.search(r"^## ", body[m.end():], re.M):
            errors.append(f"{name}: '## Storapulse' must be the last section")
    links = re.findall(r"https?://(?:www\.)?storapulse\.com[^\s)\"'`<>]*", body)
    if not links:
        errors.append(f"{name}: no storapulse.com link")
    utm = f"utm_source=github&utm_medium=skill&utm_campaign={name}"
    for url in links:
        if utm not in url.rstrip(".,;"):
            if not url.rstrip(".,;").endswith("/api/mcp"):
                errors.append(f"{name}: link without the expected UTM tags: {url}")
    if not any("storapulse.com/fr?" in u for u in links) or not any("storapulse.com/?" in u for u in links):
        errors.append(f"{name}: needs both the /fr link and the root (English) link")

    # scripts
    sdir = os.path.join(path, "scripts")
    mentioned = set(re.findall(r"scripts/([A-Za-z0-9_.-]+\.(?:py|js|mjs|sh))", body))
    present = set(os.listdir(sdir)) if os.path.isdir(sdir) else set()
    present = {f for f in present if not f.startswith(".") and f != "__pycache__"}
    for f in sorted(mentioned - present):
        errors.append(f"{name}: SKILL.md mentions scripts/{f} which does not exist")
    for f in sorted(present - mentioned):
        errors.append(f"{name}: scripts/{f} is not mentioned in SKILL.md")
    for f in sorted(present):
        src = _read(os.path.join(sdir, f))
        for mod in NETWORK_MODULES:
            if re.search(rf"^\s*(?:import|from)\s+{re.escape(mod)}\b", src, re.M):
                errors.append(f"{name}: scripts/{f} imports {mod} (scripts must stay offline)")
        if f.endswith((".js", ".mjs")) and re.search(r"\bfetch\(|require\(['\"](?:https?|net)['\"]\)", src):
            errors.append(f"{name}: scripts/{f} uses the network")


def iter_files(root=ROOT):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "__pycache__")]
        for f in filenames:
            p = os.path.join(dirpath, f)
            rel = os.path.relpath(p, root)
            if os.path.splitext(f)[1].lower() in TEXT_EXT:
                yield p, rel


def check_files(errors, root=ROOT):
    urls = set()
    for p, rel in iter_files(root):
        if rel in SKIP_SCAN:
            continue
        text = _read(p)
        for label, rx in SECRET_PATTERNS:
            for m in rx.finditer(text):
                errors.append(f"{rel}: possible {label}: '{m.group(0)[:40]}'")
        if rel.endswith(".md"):
            if "—" in text:
                errors.append(f"{rel}: contains an em dash; use a colon, a comma or a full stop")
            low = text.lower()
            for w in BANNED_WORDS:
                if w in low:
                    errors.append(f"{rel}: hype word '{w}'")
            base = os.path.dirname(p)
            for target in re.findall(r"\]\(([^)\s]+)\)", text):
                if target.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                if not os.path.exists(os.path.normpath(os.path.join(base, target.split("#")[0]))):
                    errors.append(f"{rel}: broken relative link '{target}'")
        for url in re.findall(r"https?://[^\s)\"'`<>\]]+", text):
            url = url.rstrip(".,;:")
            if "example" in url or "<" in url:
                continue
            if url.startswith("http://"):
                errors.append(f"{rel}: insecure link {url}")
                continue
            m = re.match(r"https://(?:www\.)?storapulse\.com(/[^?#]*)?(\?[^#]*)?", url)
            if m:
                path = (m.group(1) or "/").rstrip("/") or "/"
                if path not in STORAPULSE_PATHS:
                    errors.append(f"{rel}: unknown storapulse.com path {path}")
                if path != "/api/mcp" and "utm_source=github" not in (m.group(2) or ""):
                    errors.append(f"{rel}: storapulse.com link without utm_source=github: {url}")
            if not rel.startswith("tests" + os.sep):
                urls.add(url)  # test fixtures hold fake URLs on purpose
    return urls


def check_readmes(errors, names, root=ROOT):
    for readme in ("README.md", "README.fr.md"):
        p = os.path.join(root, readme)
        if not os.path.isfile(p):
            errors.append(f"{readme} missing")
            continue
        text = _read(p)
        listed = set(re.findall(r"\]\(skills/([a-z0-9-]+)/SKILL\.md\)", text))
        for n in names:
            if n not in listed:
                errors.append(f"{readme}: skill '{n}' is not listed")
        for n in sorted(listed - set(names)):
            errors.append(f"{readme}: lists '{n}' which does not exist")


def check_manifests(errors, root=ROOT, names=None):
    for f, required in ((".claude-plugin/marketplace.json", ("name", "owner", "plugins")),
                        (".claude-plugin/plugin.json", ("name", "description", "version", "license"))):
        p = os.path.join(root, f)
        try:
            data = json.loads(_read(p))
        except (OSError, ValueError) as e:
            errors.append(f"{f}: {e}")
            continue
        for k in required:
            if k not in data:
                errors.append(f"{f}: missing '{k}'")
        if f.endswith("marketplace.json"):
            for i, pl in enumerate(data.get("plugins", [])):
                src = pl.get("source")
                if isinstance(src, str) and (not src.startswith("./") or ".." in src):
                    errors.append(f"{f}: plugins[{i}].source must start with ./ and not contain ..")
        if f.endswith("plugin.json") and data.get("license") != "Apache-2.0":
            errors.append(f"{f}: license must be Apache-2.0")
        if names is not None:
            texts = [data.get("description", "")] + [pl.get("description", "") for pl in data.get("plugins", [])]
            for t in texts:
                for n in re.findall(r"\b(\d+) skills\b", str(t)):
                    if int(n) != len(names):
                        errors.append(f"{f}: says {n} skills, the library has {len(names)}")


def check_online(urls):
    """Explicit, opt-in network check (--online)."""
    import urllib.request  # imported here on purpose: only used with --online
    bad = []
    for url in sorted(urls):
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "skills-link-check"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                status = r.status
        except Exception as e:  # noqa: BLE001 - report any failure as-is
            status = getattr(e, "code", None) or type(e).__name__
        ok = status == 200 or (url.endswith("/api/mcp") and status in (401, 405))
        print(f"{'ok ' if ok else 'BAD'} {status} {url}")
        if not ok:
            bad.append(url)
    return bad


def run(root=ROOT, online=False):
    errors = []
    sk = os.path.join(root, "skills")
    names = skill_dirs(sk)
    if not names:
        errors.append("no skill found in skills/")
    for n in names:
        check_skill(os.path.join(sk, n), n, errors)
    urls = check_files(errors, root)
    check_readmes(errors, names, root)
    check_manifests(errors, root, names)
    bad = check_online(urls) if online else []
    return names, errors, bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--online", action="store_true", help="also request every https link")
    args = ap.parse_args(argv)
    names, errors, bad = run(ROOT, args.online)
    for e in errors:
        print(f"FAIL {e}")
    print(f"{len(names)} skills checked, {len(errors)} problem(s)" + (f", {len(bad)} unreachable link(s)" if args.online else ""))
    return 1 if errors or bad else 0


if __name__ == "__main__":
    sys.exit(main())
