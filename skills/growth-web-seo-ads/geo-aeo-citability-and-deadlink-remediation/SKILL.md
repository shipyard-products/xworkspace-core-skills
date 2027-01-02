---
name: geo-aeo-citability-and-deadlink-remediation
description: >-
  Actionable remediation playbook for 404/AI-4xx deadlink cleanup, multi-repo SEO/GEO/AEO PR regression review,
  diagnosing the "Branded 100/100 vs Unbranded Buyer 0/3" AI search GEO paradox, Answer-Capsule copywriting,
  off-site entity consensus building, and 4-wave (Wave 0–3) verification using edge and analytics funnels.
  Use when cleaning high-volume 404s, reviewing green-CI SEO/GEO/AEO PRs, improving AI citability scores,
  or fixing zero unbranded mentions in Perplexity / ChatGPT Search.
---

# GEO / AEO Citability & Deadlink Remediation Playbook

Companion to `geo-seo-audit` (10-step audit methodology) and `multi-domain-seo-geo-ai-bot-governance` (domain boundaries & WAF policy). Use this playbook to move from audit findings to verified, regression-free execution.

---

## 1. Four-Bucket 404 & AI 4xx Remediation (+ Artifact Noise Reduction)

Classify every edge 404 / AI Crawl Control 4xx spike into 4 buckets before touching code:

| Bucket | Typical Symptoms | Root Cause | Fix Location & Pattern |
| :--- | :--- | :--- | :--- |
| **1. Template Double-Prefix** | `/docs/docs/icons/logo.svg`, `/ebooks/ebooks/icons/logo.svg` | Static site generator prepends `baseURL` path twice | Fix partial asset URL joining + add generic 301 normalization for `/{section}/{section}/*` in the edge Worker (do not hardcode only `logo.svg`). |
| **2. Next.js RSC Prefetch Mismatch** | `.../__next._tree.txt`, `/index.txt` returning `404` | Static-exported Pages routes hit SSR Worker instead of static Pages origin | Route `/__next.*.txt` and `/index.txt` for exported static paths to the static Pages origin in your frontend router and gateway config. |
| **3. Content / Manifest / Redirect Deadlinks** | Raw `.md`/`.py` links, `file://` URIs, `/download -> <cdn>/matrix.json` 404, `301 -> 404` redirect targets, CJK punctuation glued to URL (`?product=plugins，...`) | Stale release manifests, unstripped source paths, multi-hop redirects (`/_print`), markdown punctuation collisions | Strip/fix broken source links in the content repository; verify `redirects-map.json` has zero `301 -> 404` targets and flatten `/_print` to single-hop; guard download catalogs against rendering unverified object-storage manifest links; fix dead repository URLs in company metadata config. |
| **4. External Probe Noise** | `/.env`, `/.git/config`, `/docs/.env`, `/docs/.git/config`, `/xmlrpc.php` | Automated vulnerability scanners | Block at WAF with `contains "/.env"` and `contains "/.git"` (never only `starts_with`), keeping origin load near zero. |

### Deployment Artifact Noise Reduction Checklist
- **Content source repository**: Exclude `internal/` (`archive/`, `ops/`, `social/`, `skills/`) and raw `.py`/draft scripts via sync allowlists so source files never leak into public bundles.
- **Static content service**: Retire or `noindex, nofollow` + `Disallow` `/docs/_print/`; remove dead duplicate template copies (e.g., overridden `head-end.html`); mark high-noise tag archives (`/blogs/tags/*`) `noindex` to stop inflating crawler PVs; verify heavy vendored readers (e.g., `pdf.js`) stay excluded from search indexing.
- **Portal / web app**: Audit unused manifest leftovers under `public/_build/` and large orphaned embeds before bundling.

---

## 2. Multi-Repo SEO/GEO/AEO Pre-Merge Review Checklist (10 Gates)

Green CI alone does **not** guarantee zero regressions. Before merging PRs across portal, edge router, content service, knowledge base, and GitOps repositories, verify all 10 gates:

1. **Full Restricted-Crawler Block (Case-Insensitive)**: Every restricted crawler UA (e.g., all 6 Anthropic UAs: `ClaudeBot`, `Claude-SearchBot`, `Claude-User`, `Claude-Agent`, `Claude-Web`, `anthropic-ai`) is blocked via **one** `lower(http.user_agent)` WAF rule (excluding `/robots.txt`).
2. **Allowlisted Bots Free of Conflicts**: No `# BEGIN Cloudflare Managed content` blocking `Perplexity-User`, `ChatGPT-User`, `Google-Agent`, `Google-NotebookLM`, or flipping `ai-train=no` → `ai-train=yes`.
3. **Slash Contract Parity**: Slashless SSR routes (e.g., `/download`, `/account-deletion`) keep their exact contract (`200`); under `trailingSlash: true`, static-export links to slashless SSR routes use plain `<a>`; `/llms.txt`, `sitemap.xml`, and layout `ItemList` match exact canonical URLs with zero `308`s.
4. **`/mcp` Preserved**: No catch-all `308` redirect on `/mcp`; `POST /mcp` reaches the actual MCP server cleanly.
5. **No Same-URL Bilingual `hreflang`**: Every `hreflang="en"` points to a distinct, live `200 OK` English route; omit alternate links on single-language pages.
6. **Raw-HTML Commercial Completeness**: Pricing and product pages pre-render real plans & pricing from static fallback catalogs when client state starts empty (never `"loading..."` shells).
7. **Visible Schema Parity**: `FAQPage` and `Offer` JSON-LD match visible DOM elements (e.g., `<details>` FAQ blocks). Child pages defining `openGraph` preserve `og:image` / `twitter:image`.
8. **Hugo Single-Graph & `keepQuotes: true`**: All content `hugo.yaml` configs set `minify.tdewolff.html.keepQuotes: true`; exactly one JSON-LD graph per page (no duplicate `schema.html` + `head-end.html`); no double `<h1>` in chapter pages; `Chapter.isPartOf` points to parent `Book`.
9. **Zero Dead Redirects or Source Leaks**: `redirects-map.json` verified `0` targets returning `404`; single-hop `/_print` redirect; no `file://` URIs, broken relative `./README.md`, or CJK punctuation attached to URLs in `llms.txt`.
10. **WAF Quota & Probe Matching**: Edge Free-plan rule count stays within the quota (e.g., 5 rules); probe block uses `contains "/.env"` / `contains "/.git"`.

---

## 3. Breaking the "Branded 100/100 vs Unbranded Buyer 0/3" GEO Paradox

### Diagnose the 3-Stage RAG Funnel Split
- **Branded Query (`100/100`)**: Navigational lookup hits homepage SSR + `/llms.txt` + `Organization` JSON-LD directly; single-source authority suffices.
- **Unbranded Buyer Query (`0/3`)**:
  1. *Stage 1 (Candidate Recall)*: Pulls Top-K candidates from Bing/Google + internal index.
  2. *Stage 2 (Multi-Source Consensus & Prior)*: Cross-encoder reranks heavily on Domain Rating (DR), third-party consensus (Reddit, GitHub, HN, G2, AlternativeTo, comparison lists), and entity salience.
  3. *Stage 3 (Citability Extraction)*: Prefers Answer-First declarative prose, verifiable numbers/prices/tables, and language-matched SSR HTML (English queries pull English SSR).

### 3-Part Fix for Unbranded Recall
1. **Escape Giant-Incumbent Category Collisions**:
   - Check if broad marketing labels (e.g., `"AI Collaboration Workspace"`, Schema `applicationCategory: "BusinessApplication"`) route the site into DR 90+ incumbent moats.
   - Reposition to a defensible, specific open-source/developer wedge (e.g., `"Open-Source Multi-Agent AI Workspace (Desktop + Self-Hosted Cloud)"`, `applicationCategory: "DeveloperApplication"`), surfacing concrete differentiators (license, client platforms, runtime/plugin counts, minimum VPS spec, zero-trust networking).
2. **Add a 45–60 Word Declarative Answer-Capsule Under H1**:
   - Replace vague slogans or question-form CTAs at the top of `/` and `/products/*` with a self-contained factual definition covering: *what it is, who it is for, licensing/self-hosting model, key measurable specs, and how it differs from closed suites*.
   - Back any percentage claim with a verifiable methodology note or source link; otherwise remove it.
3. **English Route Parity + Comparison Guides + Bing/IndexNow**:
   - Ship real English SSR routes (`/en/products/*`, `/en/prices/`, `/en/download`) before turning on bidirectional `hreflang`.
   - Publish objective comparison/decision pages with methodology & verification date:
     - *Brand vs Incumbent* (explicitly state when to choose the incumbent vs your open-source alternative);
     - *Open-Source Category Matrix* (8-dimension factual table vs peer projects);
     - *Reproducible Deployment Guide* (exact commands + real measured specs, never fabricated benchmarks).
   - Submit all sitemaps to **Bing Webmaster Tools** and wire **IndexNow** into CI deploys (Perplexity and ChatGPT Search depend heavily on Bing's index).

---

## 4. Off-Site Entity Consensus & DR Ramp Checklist

When web search for the brand returns only owned domains, prioritize high-authority external co-occurrence:

1. **GitHub Authority Consolidation (Zero-Cost Week 1)**: Point `homepage` of all core product and plugin repos to the canonical brand product page (e.g., `https://example.com/products/product-a/`), not secondary subdomains. Add factual comparison tables and accurate Topics to READMEs.
2. **Awesome Lists PRs**: Submit qualifying PRs to relevant curated lists (`awesome-selfhosted`, `awesome-ai-agents`, `awesome-mcp-clients`, `awesome-llm-apps`).
3. **Engineering-First Community Posts**: Publish concrete architecture trade-offs and reproducible benchmarks (no hype/spam) on **Hacker News (`Show HN`)**, **Reddit** (`r/selfhosted`, `r/LocalLLaMA`, `r/AI_Agents`, `r/opensource`), and **DEV.to / Hashnode**.
4. **Software Directories & Real Reviews**: Create consistent entity profiles (name, logo, one-line category anchor, canonical brand URL) on **Product Hunt**, **AlternativeTo** (linking to real peers/incumbents), **OpenAlternative.co**, **G2 / Capterra / SourceForge / SaaSHub / StackShare**. Invite real users/contributors for authentic reviews only — never fabricate reviews.

---

## 5. Four-Wave Rollout & Honest Measurement Loop

| Wave | Window | Focus | Exit Gate |
| :--- | :--- | :--- | :--- |
| **Wave 0** | D1–D2 | Fix PR blockers, case-insensitive restricted-bot WAF + Managed `robots.txt` off, `/mcp`, slash contracts, top 404s | All PRs green & merged; restricted bots `403`, allowlisted bots `200`; `/llms.txt` 0 redirects; 7d `404` down >75% |
| **Wave 1** | D2–D4 | Raw-HTML `/prices/`, visible `FAQPage`, `og:image`, heading order, CLS `< 0.05`, security headers, Hugo single graph | Raw-HTML scanner shows `/prices/` parity; `0` non-intentional high-severity issues; Rich Results `0` errors |
| **Wave 2** | D5–D14 | Answer-Capsules, `/en/` parity, 3 comparison/guide pages, `Accept: text/markdown`, Bing Webmaster + IndexNow | `AI can quote you` `≥ 75–78/100`; citation bot 7d crawls climb sharply; Bing & Google index key pages |
| **Wave 3** | D15–D30 | GitHub `homepage` consolidation, Awesome PRs, Show HN/Reddit/DEV.to, directories + real reviews | `≥ 10` third-party indexed pages; DR climbs toward `18–22` (90d `30+`); unbranded niche mention rate `≥ 3/10` |

### 4-Tier Traffic Funnel (Mandatory Reporting Format)
Always compare edge and analytics layers side-by-side with explicit date windows:
1. **Edge PV / Visits** (includes bots, scripts, crawlers — never claim as pure human traffic)
2. **Analytics JS Views** (share of edge PV that executed JavaScript)
3. **Identifiable Browsers** (exclude `Browser = (not set)` headless scripts)
4. **Engaged Sessions** (real human engagement, engagement rate by channel such as social referral / organic search, avg engagement time)
