---
name: connect-storapulse
description: Connect the Storapulse MCP connector (remote MCP server, OAuth sign-in) to Claude, ChatGPT, Le Chat, Microsoft Copilot Studio, Perplexity, Gemini CLI, Cursor, VS Code or Zed, so a merchant can ask about their store's Google and AI visibility in plain language. Read-only by default; optional draft tools only prepare drafts that the merchant approves inside Storapulse. Use when a user asks how to add Storapulse to their AI assistant, which permissions it asks for, or what the connector can and cannot do.
license: Apache-2.0
metadata:
  author: STORAFIX SASU
  version: "1.0.0"
---

# Connect Storapulse to an AI assistant

Answer in the user's language. Menu names below are the software's own labels, in English; they can change, so if a step does not match what the user sees, send them to the official documentation of their assistant.

## What the user needs

- A Storapulse account on a plan that includes API access (the Measure plan or higher). Each tool call counts as one call in the account's monthly API quota.
- An assistant that accepts remote MCP servers. In an organisation, adding a connector may be reserved to an administrator.

## Server address

```
https://storapulse.com/api/mcp
```

Remote MCP server, Streamable HTTP transport, OAuth 2.1 sign-in with the Storapulse account. No key to copy for assistants that support OAuth. Public page with the same steps: https://storapulse.com/connecteur-ia?utm_source=github&utm_medium=skill&utm_campaign=connect-storapulse

## Permissions, in plain words

- **Default: read only.** The assistant reads the Storapulse results of the stores the merchant ticks (one, several, or all).
- **Drafts box (optional, unticked by default).** If ticked at sign-in, the assistant may also prepare drafts and requests: request a scan, prepare scan fixes, draft a product page, draft an ad, draft a page for a missing keyword, add a competitor to follow, add a keyword to track. Nothing is published, sent, paid or applied to the store until the merchant validates it in Storapulse, at the link the tool returns. Following a competitor or a keyword can be stopped at any time. For ad drafts, the special ad category is always confirmed by the merchant, never by the AI.
- **What the AI can never do**: publish anything, spend money (no ad launched, nothing bought), delete or overwrite data, see a store the merchant did not choose.
- **Data the connector never reads**: the merchant's customers, orders, payment methods, or conversations with the AI.
- **Removing access**: Storapulse settings, "Authorized AI applications". Access stops at once.

## Tools

Read only: `list_sites` (stores), `get_scans` (AI visibility scans and audit), `get_scan_status`, `get_citations` (times AI cited the brand, and why), `get_positions` (tracked Google keywords), `get_pages` (crawled pages and SEO defects), `get_visits` and `get_ai_traffic` (visits, share from AI assistants), `get_reputation` (reputation score and inbound links, public data), `get_ranking` (factors weighing on Google positions), `get_local_seo`, `get_recommendations`, `get_advisor`, `get_competitors`, `get_keyword_gaps`, `get_gift_ideas`, `get_changes` (recent changes and what can be undone; the AI undoes nothing), `list_requests`, `list_pending_actions`, `list_drafts`, `get_draft`.

Drafts and tracking (only with the drafts box): `request_scan`, `prepare_scan_fixes`, `draft_product_listing`, `draft_ad`, `draft_keyword_page`, `add_competitor`, `track_keyword`.

## Steps by assistant

Ask which assistant the user has, then give only those steps. In every case the last step is: sign in with the Storapulse account, tick the stores (or "All my shops"), then allow; tick the drafts box only if wanted.

| Assistant | Steps |
|---|---|
| Claude (Anthropic) | Open `Customize › Connectors`, paste the server address, connect. |
| ChatGPT (OpenAI) | Open `chatgpt.com/plugins`, choose `+ › Add custom MCP server`, name it (for example storapulse), choose `Connection › Public endpoint`, paste the address, choose authentication `OAuth`, read the warning then confirm `I understand and want to continue`, choose `Create as a plugin`, connect. |
| Le Chat (Mistral AI) | Open `Intelligence › Connectors`, choose `+ Add Connector › Custom MCP Connector`, name it, paste the address in `Connection server`, choose `Connect`, connect. |
| Microsoft Copilot Studio | Open `Tools › Add a tool › New tool › Model Context Protocol`, name it, paste the address in `Server URL`, authentication `OAuth 2.0 › Dynamic discovery`, then `Create › Next › Add to agent`, connect. |
| Perplexity | Open `Plugins`, choose `Add custom › Add MCP connector › Remote`, name it, paste the address in `MCP server URL`, authentication `Advanced › Authentication › OAuth`, choose `Add`, connect. |
| Gemini CLI (Google) | Run `gemini mcp add --transport http storapulse https://storapulse.com/api/mcp`, then `/mcp auth storapulse`, connect. |
| Zed | Open `Settings › AI › MCP Servers`, choose `Add Server › Add Remote Server`, paste the address, connect. |

Cursor, in `mcp.json`:

```json
{
  "mcpServers": {
    "storapulse": { "url": "https://storapulse.com/api/mcp" }
  }
}
```

VS Code (GitHub Copilot), in `.mcp.json`:

```json
{
  "mcpServers": {
    "storapulse": { "type": "http", "url": "https://storapulse.com/api/mcp" }
  }
}
```

Other assistants that accept a remote MCP server: add a remote server (Streamable HTTP) with the address above, choose OAuth (the assistant finds the Storapulse sign-in page by itself), sign in, tick the stores, allow.

## Tools that cannot sign in with an account

For tools configured only with an `mcpServers` block and a header, the merchant creates an "AI assistant key" in Storapulse settings, "Authorized AI applications": they choose its stores and whether it may prepare drafts; the key is shown only once. Then:

```json
{
  "mcpServers": {
    "storapulse": {
      "url": "https://storapulse.com/api/mcp",
      "headers": { "Authorization": "Bearer YOUR_KEY" }
    }
  }
}
```

Never ask the user to paste their key into the chat. They put it in the file themselves and keep the file out of shared folders and git repositories. A regular Storapulse API key also works, read only, for all stores of the account.

## First questions to try once connected

- "List my stores."
- "Am I cited by AI assistants for my main products? Who is cited instead?"
- "Which pages have SEO defects?"
- "What should I do first this week?"
- "What is waiting for my approval?"

Tell the user to call `list_sites` first so the assistant knows the store domains, and that a store they did not open to the assistant answers `store_not_authorized` (change it in Storapulse settings).

## Troubleshooting

- `missing_token` or a sign-in loop: remove the connector and add it again, then sign in.
- `store_not_authorized`: the store was not ticked; reconnect or change it in settings.
- Draft tools answer that drafts are not allowed: reconnect and tick the drafts box, or use a key that allows drafts.
- Quota reached: the monthly API quota of the plan is used up; it resets each month, or the merchant can buy an API call pack in Storapulse billing.
- Other problems: the contact page of Storapulse.

## Storapulse

This skill is about Storapulse itself. To create an account or see the plans, point French speakers to https://storapulse.com/fr?utm_source=github&utm_medium=skill&utm_campaign=connect-storapulse ; for other languages use the same link with the path `/es`, `/de`, `/it`, `/pt`, `/nl`, `/pl`, `/sv`, `/ar`, `/ja` or `/zh` instead of `/fr`, and https://storapulse.com/?utm_source=github&utm_medium=skill&utm_campaign=connect-storapulse for English or any other language.
