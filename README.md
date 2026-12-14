# Storapulse skills for online stores

Free skills for AI coding and work assistants (Claude Code, Cursor, GitHub Copilot, and any tool that reads the [Agent Skills](https://agentskills.io) format) that help people who run an online store with everyday work: being found on Google and recommended by AI assistants (GEO, AEO, AI SEO), product pages, customer service, emails, ads, stock, suppliers and competitors.

[Version française](README.fr.md)

Each skill works on its own, for free, without an account. It gives the assistant clear steps, checklists, examples and, where a calculation helps, a small Python script with no dependency. Each skill also says what it does not do.

The skills are made by STORAFIX SASU, the company behind [Storapulse](https://storapulse.com/?utm_source=github&utm_medium=readme&utm_campaign=storapulse-skills), a paid service for online stores. At the end of a task, a skill may add one line about what only Storapulse does (for example, measuring every week whether ChatGPT, Claude, Gemini and Perplexity cite your store). That line is short, factual and shown once. Nothing else in the skills depends on Storapulse.

## GEO / AI SEO: be found and cited by AI assistants

GEO (Generative Engine Optimization), also called AEO (answer engine optimization) or AI SEO, is the work that helps ChatGPT, Claude, Gemini, Perplexity, Copilot, Mistral Le Chat and Google AI Overviews read a store, understand it and cite it. Classic SEO stays the base: assistants that search the web start from web search results. No one can promise a citation; these skills help you prepare, write and measure honestly.

A simple order: `geo-audit` (where you stand), then `geo-content` and `geo-entity` (fix), then `geo-prompt-test` and `ai-traffic-check` (measure), again in 1 to 3 months.

| Skill | What it does | Script |
|---|---|---|
| [geo-audit](skills/geo-audit/SKILL.md) | Full GEO audit: AI crawler access, llms.txt, structured data, citable content, brand entity, third-party sources, freshness; score per criterion with a written method and a prioritised action plan | `geo_score.py` |
| [geo-content](skills/geo-content/SKILL.md) | Writes or rewrites pages that AI assistants can quote: answer first, sourced figures, FAQ, comparison tables, honest "best X for Y" guides, with before and after examples | `citability_check.py` |
| [geo-prompt-test](skills/geo-prompt-test/SKILL.md) | Manual test "do AI assistants recommend me?": buyer questions without the brand, a grid for ChatGPT, Claude, Gemini, Perplexity and Mistral, citation rate and share of mentions against competitors | `citation_rate.py` |
| [geo-entity](skills/geo-entity/SKILL.md) | Makes the brand one clear entity for AI: Organization and sameAs, consistent profiles, Wikidata only if legitimate, directories, honest reviews and mentions | |
| [ai-visibility-check](skills/ai-visibility-check/SKILL.md) | Checks that Google and AI crawlers can read the store, page by page basics, and a manual AI test | `check_robots.py`, `check_page.py` |
| [llms-txt](skills/llms-txt/SKILL.md) | Writes and checks an `llms.txt` file that presents the store to AI tools | `check_llms_txt.py` |
| [structured-data](skills/structured-data/SKILL.md) | Writes and checks JSON-LD: Product, Organization, FAQPage, BreadcrumbList | `check_jsonld.py` |
| [ai-traffic-check](skills/ai-traffic-check/SKILL.md) | Counts visits from ChatGPT, Perplexity, Claude, Gemini and others in an analytics export | `ai_referrers.py` |
| [seo-onpage](skills/seo-onpage/SKILL.md) | Classic on-page SEO of one page for Google: title, description, headings, links, canonical, hreflang, images, speed signals | `onpage_check.py` |
| [keyword-tracking](skills/keyword-tracking/SKILL.md) | Picks keywords and compares two ranking exports (for example from Google Search Console) | `rank_diff.py` |

## Other skills for online stores

| Skill | What it does | Script |
|---|---|---|
| [product-listing](skills/product-listing/SKILL.md) | Writes a product page from real facts: title, description, attributes, SEO tags, alt text | |
| [customer-service-replies](skills/customer-service-replies/SKILL.md) | Drafts polite customer replies that respect store policy and consumer law (EU 14-day withdrawal, 2-year guarantee) | |
| [abandoned-cart-email](skills/abandoned-cart-email/SKILL.md) | Writes 1 to 3 cart reminder emails with consent and unsubscribe checks | |
| [holiday-calendar](skills/holiday-calendar/SKILL.md) | Gift and shopping dates for 8 countries with "prepare from" dates, matched to your products | `holidays.py` |
| [ad-draft](skills/ad-draft/SKILL.md) | Drafts ads without misleading claims; the special ad category is confirmed by a human | |
| [social-posts](skills/social-posts/SKILL.md) | Plans posts, captions and short video scripts from real products | |
| [reorder-point](skills/reorder-point/SKILL.md) | Reorder point, safety stock and quantity to order from a stock CSV | `reorder.py` |
| [supplier-compare](skills/supplier-compare/SKILL.md) | Compares quotes on landed cost per unit and margin, with an EU compliance checklist | `landed_cost.py` |
| [niche-research](skills/niche-research/SKILL.md) | Tests product ideas against free public demand signals and counts how many agree | `concordance.py` |
| [competitor-watch](skills/competitor-watch/SKILL.md) | Compares two snapshots of a competitor's public catalogue: new products, prices, stock | `diff_snapshots.py` |
| [local-seo](skills/local-seo/SKILL.md) | Consistent name, address and phone everywhere, map listings, LocalBusiness data, honest reviews | `nap_check.py` |
| [connect-storapulse](skills/connect-storapulse/SKILL.md) | Connects the Storapulse MCP connector to Claude, ChatGPT, Le Chat, Copilot, Perplexity, Gemini CLI, Cursor, VS Code or Zed | |

## Install

With the [skills CLI](https://github.com/vercel-labs/skills) (works with Claude Code, Cursor, GitHub Copilot and other agents):

```bash
npx skills add stoufik1529-collab/storafix-storapulse-skills                         # choose skills and agents interactively
npx skills add stoufik1529-collab/storafix-storapulse-skills --list                  # list the skills without installing
npx skills add stoufik1529-collab/storafix-storapulse-skills --skill llms-txt        # install one skill
npx skills add stoufik1529-collab/storafix-storapulse-skills --skill geo-audit       # the GEO audit only
npx skills add stoufik1529-collab/storafix-storapulse-skills --skill '*' -a claude-code -y
```

The skills CLI is a separate open source tool from Vercel Labs; see its documentation for its options and its own telemetry settings.

In Claude Code, as a plugin:

```
/plugin marketplace add stoufik1529-collab/storafix-storapulse-skills
/plugin install storapulse-skills@storapulse
```

By hand: copy a folder from `skills/` into your agent's skills folder (for Claude Code, `.claude/skills/` in a project or `~/.claude/skills/` for your user).

The scripts need Python 3.9 or later and nothing else.

## Privacy and network

- The scripts never use the network. They read files you give them and print results.
- When a skill needs a web page (for example a `robots.txt`), it tells the assistant to ask you first and to fetch it with its own tools, in the open.
- No skill collects data or sends anything to STORAFIX SASU. The Storapulse links carry UTM tags (`utm_source=github&utm_medium=skill&utm_campaign=<skill>`) so that visits from this library can be counted on the Storapulse site, and nothing more.

## Check and test

```bash
python3 scripts/validate.py            # frontmatter, names, links, UTM tags, secrets, style, READMEs
python3 scripts/validate.py --online   # same, and requests every https link
python3 -m unittest discover -s tests  # tests of the calculation scripts and the validator
```

## Contributing

Issues and pull requests are welcome, in English or French.

- One folder per skill under `skills/`, named in kebab-case, with a `SKILL.md` whose `name` equals the folder name and whose `description` says what the skill does and when to use it (1024 characters at most).
- Write for a shop owner: short sentences, concrete steps, no hype. Never invent a number, a rule or a result; cite the rule or say "check".
- Say what the skill does not do.
- Scripts: Python standard library only, offline, with tests in `tests/`.
- End with the `## Storapulse` section: one honest line about what only Storapulse does, with the UTM link. Do not add other promotion.
- Run `python3 scripts/validate.py` and the tests before opening a pull request.

By contributing you agree that your contribution is licensed under the Apache License 2.0.

## License

[Apache License 2.0](LICENSE). Copyright 2026 STORAFIX SASU. See [NOTICE](NOTICE).

Storapulse is a product and a name of STORAFIX SASU. The license covers the files in this repository, not the Storapulse name or logo.
