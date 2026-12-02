# Neo4j Relate Hackathon — Product Design

## LinkTrace: Connected-Context Research for Listed Companies

| Field | Value |
|---|---|
| **Contest** | Relate by Neo4j Hackathon — theme "Context, Connected" |
| **DevPost** | https://relate.devpost.com/ |
| **Official Rules** | https://relate.devpost.com/rules |
| **Deadline** | **Fri 2026-12-11, 18:00 PST** = Sat 2026-12-12, 02:00 UTC = **Sat 2026-12-12, 10:00 CST** |
| **Judging** | Sat 2026-12-12 – Wed 2026-12-16; winners announced Thu 2026-12-17 |
| **Design date** | 2026-11-28 (13 days to deadline at design time) |
| **Status** | DESIGN ONLY — no code in this document is a submission. Implementation is a separate, new-repo build (see §10). |
| **Sources** | IRIS design doc `~/workspace/user/files/portable-industry-research-agent.md`, audit baseline `0d37c5f3`, 2026-11-28; research note `~/workspace/hackathons/_research/neo4j-relate.md`, researched 2026-11-28 from official DevPost pages (crawled 2026-11-28 08:35 UTC). Where secondary sources conflict with the Official Rules, the Rules control. |

> **Compliance in one line:** this is a **new project, started in the Contest Period (on/after Wed 2026-11-11, 18:00 PST)**, built in a **new public GitHub repo**. It reuses *design experience* from IRIS — not the IRIS repo as-is. Any reused code must be disclosed in the submission and README, and only work done 11 Nov–11 Dec 2026 is judged (Official Rules §3). AI-assisted development, including Codex, is allowed with disclosure (Rules §3); the entrant remains responsible for originality and licence compliance.

---

## 1. Product concept

### 1.1 Name and pitch

**Product name: LinkTrace**

**One-line pitch:** *Ask a business question; get an answer you can trace — company → filing → fact → person → peer — through a persistent graph, not a black-box vector search.*

### 1.2 Target user

A research analyst or corporate-strategy analyst at a small fund, advisory firm, or listed-company strategy team who must **compare two listed companies over two fiscal years and defend every number** to a portfolio manager or client — in hours, not days, and without re-checking the same filing three times.

Secondary user: a business decision-maker who reads the conclusion, clicks one claim, and lands on the exact filing page / snapshot row that supports it.

### 1.3 Real problem

Flat RAG / vector search returns plausible paragraphs, but it loses the connections that make research trustworthy:

- *Who* said it, in *which filing revision*, on *which page*?
- Is this number from the audited filing, a press release, or a secondary summary?
- How are these two companies connected — shared directors, a common supplier, the same event, the same topic?
- When a follow-up asks "and the second company in that ranking?", does the system remember the ranking, or start over?

Analysts today re-do that tracing by hand. LinkTrace makes the trace the product: the graph *is* the memory, the evidence, and the audit trail.

### 1.4 What it is — and what it is not

**It is:** a new, Relate-native, evidence-graph research agent. A small, openly displayable snapshot (2 companies / 2 years) is seeded into a persistent Relate store. The user asks in natural language, the agent traverses the graph + hybrid-retrieves evidence, and every claim carries an evidence ID that resolves to a node, a filing, or a snapshot row.

**It is not:** a port of IRIS. IRIS is a mature, multi-entry workbench (continuous topic monitoring, full-market screening, A-share 2021–2025 snapshots, PDF-coordinate verification, multi-user workspaces). LinkTrace takes IRIS's *proven contracts* — evidence-bound claims, deterministic finance, deep-report jobs, acceptance tests A1/A2/A6/A11 — and rebuilds them **around Relate as the single source of connected context**, in a new repo, with a deliberately tiny scope that judges can run in minutes.

---

## 2. Core loop

The demo loop is one question, end to end, in under 2 minutes of video:

```
1. ASK        User: "Compare Company A and Company B — revenue and
                operating cash flow, FY2023 vs FY2025. Explain the
                difference using their official filings."
2. RESOLVE    resolve_company() — disambiguate names/codes to Company nodes.
              Ambiguity or missing period → structured clarification, not a guess.
3. TRAVERSE   Cypher from each Company node:
                Company -[FILES]-> Filing -[CONTAINS]-> Fact (metric, year)
                Company -[PEER_OF]-> Company
                Filing -[MENTIONS]-> Person / Event / Topic
              + vector hybrid retrieval over filing excerpts, constrained
              to the traversed subgraph (never the whole corpus blindly).
4. ANSWER     Structured facts table (same currency, same scope, units,
              missing values shown as missing — never as 0), plus a
              short conclusion. Every claim: kind = fact / inference /
              open_question, with evidence_ids.
5. INSPECT    Click a claim → evidence card → Filing node → source URL /
              snapshot row / PDF page. Click a Person or Event node →
              "what else connects here?" — traverse to the peer company.
6. FOLLOW-UP  "What about the second company in that ranking?" or
              "Only official filings — what changed in operations?"
              The follow-up inherits the prior ranking, companies, snapshot
              version, and source scope, and says so.
7. DEEP REPORT (optional, async)  "Turn this into a deep report."
              Job: queued → running → completed (or failed / cancelled
              with a reason). Markdown report with claim→evidence map,
              coverage, and gaps. Report is a published version; a draft
              is never presented as final.
```

**Why this loop wins on the criteria:** the loop *is* the Relate story. The traversal is visible (the Cypher query and the path are shown), the provenance is clickable, and the follow-up proves the graph is persistent memory — not a one-shot prompt.

### 2.1 The canonical demo question

Use one question throughout the demo, README, and video (adapted from IRIS §10.1):

> "Compare two companies over two fiscal years on revenue and operating cash flow, open one verified number in its original filing, then ask a follow-up limited to official sources about the operating change. Submit the follow-up as a deep report and reopen the completed report."

If live retrieval fails during the demo, the product must show the failure reason and keep the previously verified facts — never invent a replacement answer.

---

## 3. Graph model

### 3.1 Node types

| Node | Key properties | What is stored |
|---|---|---|
| `Company` | `company_id` (market + security_code), `name`, `aliases[]`, `market`, `currency`, `sector` / `industry` | Identity only. One node per listed company. Aliases are stored, not guessed at query time. |
| `Filing` | `filing_id` (source + announcement_id), `company_id`, `fiscal_period`, `revision_of` (null or prior filing_id), `title`, `source_url`, `sha256`, `pdf_pages`, `captured_at` | Filing identity + revision chain. The file itself is *not* embedded in the graph; the node points to the evidence blob / URL. Revision and original are separate nodes. |
| `Fact` | `fact_id`, `company_id`, `fiscal_period`, `metric_id`, `value_decimal` (string), `unit`, `currency`, `scope` (e.g. consolidated), `status` (`ok` / `missing` / `invalid`), `snapshot_version`, `formula_version`, `evidence_ids[]` | One deterministic financial fact per row. `0` is a valid value; `missing` is not `0`. Values are decimal strings, never floats. |
| `Evidence` | `evidence_id`, `kind` (`filing` / `financial_row` / `web_capture` / `derived_fact`), `title`, `canonical_url`, `content_hash`, `excerpt`, `locator`, `captured_at`, `publication` (declared date, when known) | The citable unit. `locator` is `document` / `page` (physical PDF page, 1-based) / `exact` (page + normalised box) — with a documented downgrade rule: if a coordinate's hash is stale, fall back to the page or document level and say why. |
| `Person` | `person_id`, `name`, `role` (e.g. director, CFO, founder) | People named in filings / events. No personal data beyond what the public filing itself publishes. |
| `Event` | `event_id`, `title`, `declared_date`, `kind` (earnings, M&A, leadership change, supply disruption, …) | Dated business events, with the declaring source. |
| `Topic` | `topic_id`, `label`, `aliases[]` | Industry topics (e.g. "battery supply", "cloud capex"). Topics link filings, events, and companies. |
| `Metric` | `metric_id`, `label`, `unit`, `formula_version`, `source_field` | The metric dictionary: what a metric means, its unit, and how it is computed. Same metric, same formula, for both companies. |

### 3.2 Relationship types

| Relationship | From → To | Meaning / use |
|---|---|---|
| `FILES` | `Company → Filing` | The company filed this disclosure. Traversal root for "show me the filings". |
| `CONTAINS` | `Filing → Fact` / `Filing → Evidence` | The filing contains this fact / excerpt. Provenance in one hop. |
| `SUPPORTS` | `Evidence → Fact` / `Evidence → Claim` | This evidence supports this fact / claim. The claim→evidence map is a real graph walk. |
| `PEER_OF` | `Company → Company` | Same sector / comparable peer group. Symmetric; stored once, queried both ways. The comparison is a graph query, not a hard-coded pair. |
| `MENTIONS` | `Filing / Event → Person` | A person is named in this filing / event. |
| `HOLDS_ROLE` | `Person → Company` | Director / executive role, with period. Enables "shared director?" traversal. |
| `PARTICIPATES_IN` | `Company / Person → Event` | Who was involved in the event. |
| `ABOUT` | `Filing / Event / Evidence → Topic` | Topic linkage for follow-ups ("more on this topic"). |
| `REVISION_OF` | `Filing → Filing` | Revision chain. Reading a revision never silently returns the original's page numbers. |
| `DERIVED_FROM` | `Fact → Fact` | A derived fact (e.g. CAGR) links to *all* its inputs. A derived number without inputs is not publishable. |

### 3.3 What is stored — and where

- **In Relate (the persistent store, committed to the repo):** the full graph above — nodes, relationships, properties, and vector embeddings for filing excerpts (for hybrid retrieval). Store mode: **directory** (see §5.2 for the rationale; to be confirmed by the Day-1 spike — if the Relate Python library's directory mode is not stable, fall back to **single-file** mode and record the change in the README).
- **Alongside, as files in the repo:** `data/seed/` — the source manifest (`snapshot_version`, data licence / public-source statement, field mapping, coverage), the seed CSV/JSON for the 2-company / 2-year snapshot, and the filing excerpts used for vector search. Seed import is idempotent, versioned, and prints coverage (companies, years, metrics, missing cells).
- **Not in the graph:** raw PDFs (linked by URL + SHA, not copied), API keys, or user chat history beyond the current session's turn/evidence references.

### 3.4 How judges can inspect the graph

This is a scoring requirement, not a nice-to-have (Relate/connected-context, 30 pts, explicitly includes "how easily judges can … explore it"):

1. **Persistent store in the repo** — `data/relate-store/` (directory) is committed. In-memory-only is explicitly forbidden by the contest guidance: "In-memory data disappears when the app stops, so judges can't inspect it."
2. **`relate inspect` / CLI read path** — a single command (to be frozen after the spike, e.g. `python -m linktrace graph inspect` and/or the Relate CLI) that prints node/relationship counts by type and lists the seeded companies.
3. **In-app Graph view** — a minimal page that renders the traversed subgraph for the current question (nodes + labelled edges + the Cypher query that produced it), with click-through to evidence cards.
4. **Cypher visible** — every answer shows the Cypher query (or queries) used, so a judge can re-run it against the committed store and get the same subgraph.
5. **Seed + manifest** — `data/seed/SOURCE_MANIFEST.md` lists every source URL, capture date, licence/public-display basis, and coverage gaps, so a judge can verify a fact without trusting the demo.

---

## 4. Why Relate — not a flat vector store

| Need | Flat vector store | Relate in LinkTrace |
|---|---|---|
| "Show me the filing this number came from" | Similarity rank; source is metadata on a chunk | `Fact -[SUPPORTS]- Evidence -[CONTAINS]- Filing -[FILES]- Company` — provenance is a 3-hop walk, not a metadata lookup |
| "How are A and B connected?" | No answer — similarity is not a relationship | `PEER_OF`, shared `Person`, shared `Topic`, shared `Event` — a traversal with a named path |
| "Second company in that ranking?" | Re-rank from scratch; ranking is not stored | The ranking is derived from `Fact` nodes in the graph; the follow-up re-queries the same snapshot version |
| "Which filing revision is this page from?" | Chunk text has no revision semantics | `REVISION_OF` chain; page numbers are bound to a specific `Filing` node + SHA |
| "What changed between FY2023 and FY2025?" | Two chunks, no time model | `Fact` nodes keyed by `(company, metric, fiscal_period)`; YoY / CAGR are derived facts with `DERIVED_FROM` links to both inputs |
| "Can a judge re-run this?" | Index is rebuilt, non-deterministic | The persistent directory/single-file store is *in the repo*; clone → run → same graph |
| Multi-agent / shared updates | Locking is ad hoc | Relate transactions for multi-agent shared updates (per the product description) — used by the seed importer + deep-report job so they cannot corrupt each other's writes |

**The one-sentence README answer (required by the Rules):** *LinkTrace uses Relate because its core use case is connected context — tracing a claim to its filing, a company to its peers, and a follow-up to its prior ranking — and those are graph traversals, not similarity searches. The vector index is used only inside a traversed subgraph, for hybrid retrieval over excerpts.*

---

## 5. Architecture and tech stack

### 5.1 Decision: Python + Relate (embedded)

- **Language: Python 3.12.** IRIS's proven stack is Python/FastAPI; Codex velocity is highest here; the Relate Python library is a first-class path (per the contest page: "as a library in Rust or Python"). Rust is the fallback only if the Python library proves unusable in the spike.
- **Relate: embedded library, directory store** (see §5.2). No server, no signup, no AuraDB required — this matches Relate's positioning ("no signup, no server to deploy") and makes judge reproduction a `git clone` + `pip install` + `run`, not a deployment.
- **Interfaces (in priority order):**
  1. **CLI** — the primary, judge-proof surface: `linktrace ask`, `linktrace compare`, `linktrace graph inspect`, `linktrace report`. Every UI action has a CLI equivalent, so a judge can reach a first result without a browser.
  2. **Minimal web UI** — one page: question box, facts table, evidence cards, graph view, job status. Single-page, no auth, no multi-tenancy (single-user demo).
  3. **MCP server** — expose the same minimal toolset (`resolve_company`, `query_company_financials`, `traverse_graph`, `search_evidence`, `read_evidence`) over MCP, so the agent can be driven by an MCP client / coding agent. This is a *thin adapter* over the same service layer, not a second implementation. (MCP is one of the explicitly listed "meaningful use" modes in Rules §3.)
- **LLM: one provider, one model, judge-supplied key.** See §8. The LLM is used only for (a) intent/entity parsing into typed tool calls and (b) drafting the conclusion text from already-verified facts. It never invents a number: numbers come from `Fact` nodes; the publisher (§7) rejects any numeric claim without a matching `Fact`.
- **Deep-report job:** in-process async job + persistent job record (state machine `queued → running → completed | failed | cancelled`, adapted from IRIS §6.3, single-user, max 1 concurrent job). No Redis/RQ — overkill for a 13-day demo and a reproducibility risk.

### 5.2 Relate mode — and why

| Mode | Verdict |
|---|---|
| **Directory (chosen)** | Persistent, inspectable, diffable; judges can open the directory and see the store; seed import writes it once and the app reopens it. This is the mode the README will state, with the rationale above. |
| Single-file | Fallback if directory mode is unstable in the spike. Same inspectability story, one file instead of a directory. Record the switch in the README — do not silently change it. |
| In-memory | **Rejected.** The contest guidance is explicit: in-memory data disappears when the app stops and judges cannot inspect it. |

*The exact Relate install command, Python package name, and API surface must be taken from the official quickstart (https://relatedb.ai/docs/get-started/install) and the Relate GitHub repo (https://github.com/relatedb/relate) during the Day-1 spike — not from memory. If the quickstart and the installed library disagree, the installed library + its bundled docs win, and the discrepancy is logged in the README.*

### 5.3 Component map

```
┌─────────────────────────────────────────────────────────────────┐
│  CLI  │  Web UI (1 page)  │  MCP server                         │  entry points
├─────────────────────────────────────────────────────────────────┤
│  Research service — typed tools, budget, evidence publisher     │  app layer
│    resolve_company · query_company_financials · traverse_graph  │
│    search_evidence (hybrid, subgraph-scoped) · read_evidence   │
├─────────────────────────────────────────────────────────────────┤
│  Relate store (directory) — graph + vectors, Cypher + Bolt/HTTP│  Relate
│  Seed importer (idempotent, manifest, coverage report)          │
│  Job store (SQLite file, same data/ dir) — jobs, turns, events  │
├─────────────────────────────────────────────────────────────────┤
│  LLM adapter (1 provider / 1 model, judge key via env)          │  adapters
│  Filing excerpt corpus (seed files, public sources only)        │
└─────────────────────────────────────────────────────────────────┘
```

No PostgreSQL, no Redis, no Docker required to run the demo. `docker` is out of scope for the MVP; a `Dockerfile` is a stretch goal only if the no-Docker path is already green.

### 5.4 Data — small, openly displayable snapshot

- **Scope (frozen): 2 companies, 2 fiscal years, same currency, same sector.** This is the IRIS hackathon scope (§3.2) carried over deliberately: it is the smallest scope that still proves comparison, YoY/CAGR, and peer traversal.
- **Company selection (to be locked on Day 1, not invented here):** two same-sector, same-currency listed companies whose annual reports / filings are publicly available in English (or with an English filing) and openly displayable. Record the selection criteria and the two chosen companies + filing URLs + SHAs in `data/seed/SOURCE_MANIFEST.md` at seed time. Do **not** fabricate financial values in this design doc.
- **Test fixture (separate from demo data):** the IRIS A1 fixture — Company A revenue 100 → 121 (million, FY2023 → FY2025), Company B opening value 0 — is used *only* for automated tests, with `snapshot_version: fixture-1`. Demo data and test data are never mixed.
- **Coverage statement:** the README and the UI must state the actual coverage (2 companies, 2 years, N metrics, which metrics are missing for which company-year) and the capture date. A missing cell is shown as "missing — not in snapshot", never silently omitted or filled.

---

## 6. MVP scope — 13 days

### 6.1 Must deliver (in order)

| # | Capability | Done when |
|---|---|---|
| M1 | **Relate spike + persistent store** | Directory store created, seeded, closed, reopened; node/relationship counts printed; a Cypher query returns the same subgraph twice. |
| M2 | **Seed importer + manifest** | Idempotent import of 2 companies / 2 years; coverage report; manifest with source URLs, SHAs, capture date, licence basis. Re-running import changes nothing. |
| M3 | **Deterministic finance** | `resolve_company` + `query_company_financials` return facts with units, currency, scope, status, evidence IDs; YoY + CAGR computed per IRIS §5 (CAGR only for positive start/end and valid year gap; 0/negative base → "not computable" with reason). |
| M4 | **Traversal + hybrid retrieval** | `traverse_graph` returns a named path (Company→Filing→Fact, Company→Peer→Company, via Person/Event/Topic); `search_evidence` is scoped to the traversed subgraph; excerpts resolve to `Evidence` nodes. |
| M5 | **Research chat (CLI + web)** | One question → facts table + conclusion + evidence cards; every claim has `fact / inference / open_question` + evidence IDs; follow-up inherits ranking/companies/snapshot version and says so; clarification on ambiguity/missing period instead of guessing. |
| M6 | **Evidence inspection** | Click/open an evidence ID → evidence card → filing (URL + page) or snapshot row. Stale-coordinate downgrade works (page → document, with reason). |
| M7 | **Deep-report job** | Submit follow-up as a report; job progresses `queued → running → completed`; Markdown report with claim→evidence map, coverage, gaps; cancel works; a failed job explains why. |
| M8 | **Reproducibility pack** | README with exact commands (verified by a clean-clone run), persistent store committed, `relate` GitHub topic, video ≤ 2 min, AI/tools statement. Clean-clone run by a second person (or a fresh container) passes. |

### 6.2 Out of scope (explicitly)

Full-market screening, continuous topic monitoring / scheduled ingestion, multi-user / multi-tenant workspaces, admin approval flows, PDF-coordinate verification for every number (page-level is enough for the MVP; `exact` boxes only where already verified), DOCX/PDF export (Markdown is the formal product; PDF/DOCX only if already generated and registered), word clouds, download products, browser extension, Docker as a requirement, non-English UI (English UI; filing excerpts keep their original language).

### 6.3 Acceptance criteria (adapted from IRIS §10.2)

| ID | Input / fault injection | Expected |
|---|---|---|
| **A1 — Finance & evidence** | Fixture: Company A revenue 100 (FY2023) → 121 (FY2025), million, same currency/scope. Company B opening value 0. | A: 2-year CAGR = **10%**, all inputs cited. B: CAGR **not computable**, reason shown. No filing → cite the snapshot row (`financial_row` evidence). |
| **A2 — Screening / ranking** | 3 companies, 2 meet the same cross-period condition, 1 missing a year. Page 1, 1 per page, then full list. | Missing year listed separately. Total hits **2**. Fixed snapshot + stable sort; paged results merge without duplication. Follow-up "the second one" resolves to the 2nd company in the original ranking. |
| **A6 — Change & recovery** | Submit a publish/confirm with a stale `run_id` / old snapshot version. Interrupt seeding mid-run, then re-run. | Stale confirmation **rejected**. Resume from the last checkpoint; already-accepted content is not duplicated. |
| **A11 — Claims & export** | Writer outputs (a) an inaccessible evidence ID, (b) an out-of-scope assertion, (c) a half-finished PDF. | **No publication** of the unsupported assertion; evidence gap is shown; half-finished file is **not downloadable**; the published Markdown is independently readable. |
| **G1 — Graph (new)** | Ask the canonical question; inspect the answer's Cypher + path. | The returned path contains `Company -[FILES]-> Filing -[CONTAINS]-> Fact` for *both* companies and a `PEER_OF` edge between them. Re-running the shown Cypher against the committed store returns the same nodes. |
| **G2 — Graph (new)** | Click a Person node shared by both companies' filings. | Traversal lists both companies and the filings that mention that person. No company is shown that the graph does not connect. |
| **R1 — Reproducibility (new)** | Fresh clone, no keys, follow README exactly. | Deterministic facts, traversal, and evidence inspection work with **no LLM key**. Chat drafting degrades gracefully ("needs a key — see README") instead of failing or inventing text. With a judge-supplied key, the full chat works. |

---

## 7. Judging alignment

Official weighting (Rules §5, updated 24 Nov 2026): **Relate & connected context 30 / Functionality & completeness 25 / Usefulness 20 / Documentation & reproducibility 15 / Creativity 10** — 100 total. (The secondary "scored equally" copy conflicts with this; the Rules control.)

| Criterion (pts) | How LinkTrace earns it | Evidence for judges |
|---|---|---|
| **Relate & connected context — 30** | Graph is the product, not a garnish: every answer is a traversal; peer/person/event/topic connections are first-class; Cypher is shown and re-runnable | Persistent store in repo; Graph view; Cypher in every answer; G1/G2 pass |
| **Functionality & completeness — 25** | Full loop works: ask → traverse → answer → inspect → follow-up → deep report; deterministic finance; cancel/failure paths | M1–M7 all green; A1/A2/A6/A11 + G1/G2/R1 in `tests/` |
| **Usefulness — 20** | Real analyst pain (defensible comparison), real user, real data, coverage stated honestly | Demo question is a real workflow; README "Who this is for" + coverage + gaps |
| **Documentation & reproducibility — 15** | Exact commands, clean-clone verified, persistent store, key-entry point stated | README (§8), `REPRODUCIBILITY.md` or README section, video showing the run |
| **Creativity — 10** | "Follow the connections" as the UX: the answer *is* a traceable path; follow-up inherits the graph, not the prompt | Graph view + follow-up demo in the video; not a generic chatbot skin |

**Reproducibility is 45/100 in practice** — the 30-pt Relate criterion explicitly includes "how easily judges can follow the instructions, run it, and explore it", plus the 15-pt documentation criterion. A project judges cannot run scores badly even if the idea is good. That is why M8 is a first-class deliverable, not a last-day chore.

---

## 8. Reproducibility pack (the 45-point plan)

### 8.1 Exact commands — template to be frozen after the spike

Codex must replace every placeholder below with the *verified* command from a clean-clone run, and the README must contain the frozen version. Do not ship unverified commands.

```bash
# 1. Clone (public repo, tagged `relate` — see §10)
git clone https://github.com/<org>/linktrace.git
cd linktrace

# 2. Runtime (to be frozen: Python version + Relate install from the
#    official quickstart https://relatedb.ai/docs/get-started/install)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # includes the Relate Python library
# Relate install step, if separate from pip — VERIFY IN SPIKE, then freeze here.

# 3. Seed / (re)build the persistent store (idempotent; prints coverage)
python -m linktrace seed --store data/relate-store
python -m linktrace graph inspect      # node/relationship counts; lists 2 companies

# 4. First result with NO key (deterministic path — must work)
python -m linktrace compare --companies "<A>" "<B>" --years 2023 2025
python -m linktrace ask "Compare <A> and <B> on revenue, FY2023 vs FY2025."

# 5. Full chat + web UI (needs a key — see §8.2)
#    Terminal A:
python -m linktrace serve              # → http://127.0.0.1:8000
#    Terminal B (optional MCP):
python -m linktrace mcp
```

### 8.2 Judge-supplied LLM keys (Rules §4, updated 27 Nov 2026)

- **Provider / model:** *one* provider and *one* model, locked at the spike and stated verbatim in the README (e.g. "Provider: OpenAI; Model: `<exact model id>`"). Do not list three options and leave the judge guessing.
- **Key entry point:** environment variable (e.g. `LINKTRACE_LLM_API_KEY` — name to be frozen at implementation; also accept a standard provider variable if the SDK uses one) and/or a settings field in the web UI. Documented in README §"LLM key" with the exact variable name and where to put it.
- **Never commit keys.** `.env` is gitignored; the repo contains `.env.example` with the variable name and no value; CI / pre-commit must fail if a key-shaped value is staged. No keys in the video, screenshots, or logs.
- **Graceful degradation (R1):** without a key, deterministic finance, traversal, evidence inspection, and the Markdown report skeleton all work. Only LLM drafting is unavailable, and the UI says so plainly instead of failing or hallucinating.
- **Demo video:** must show the key-dependent features *working* (per Rules §4) — record the chat + deep report with a key in a local run; the video must not expose the key.

### 8.3 Persistent store

- `data/relate-store/` (directory mode) is **committed to the repo**. Include a `STORE_README.md` inside it stating the mode, the Relate version that wrote it, and how to inspect it.
- The seed is reproducible: deleting the store and re-running `seed` must reproduce the same node/relationship counts and the same answers to the canonical question.

---

## 9. Risks and mitigations

| # | Risk | Likelihood / impact | Mitigation |
|---|---|---|---|
| R-1 | **Relate is brand-new / experimental.** Launched at NODES 2026 (Nov 2026); APIs, docs, or the Python library may change or break mid-build. The Rules themselves warn: "Some Product capabilities are experimental and may change or break." | High / High | **Spike first (T0, Day 1).** Install from the quickstart, create a directory store, write 3 nodes + 1 vector, run Cypher, close, reopen, inspect. If the spike fails, stop and re-plan *before* building features. Pin the exact Relate version that passes the spike. Log any API/doc discrepancy in the README. |
| R-2 | **New-project rule — disqualification.** Submitting IRIS as-is, or a lightly renamed copy, breaches Rules §3. | Medium / Critical | New repo, new implementation, new graph model; disclose any reused code/design lineage explicitly; keep a `DISCLOSURE.md` (what was reused, what is new, dates). Only Contest-Period work is presented as judged work. |
| R-3 | **Reproducibility failure (45 pts).** Judges cannot run it; persistent store missing; commands unverified. | Medium / High | M8 is a milestone, not a chore: clean-clone run by a second person/container before submission; R1 test; video shows the run. |
| R-4 | **LLM-key friction.** Judge's key, provider, or model differs; chat fails in judging. | Medium / Medium | One provider/model, exact key-entry point, no-key degradation (R1), and the video proves the keyed path works. |
| R-5 | **Scope creep in 13 days.** Topic monitoring, full-market screening, and PDF-coordinate verification are all tempting — and all fatal to the deadline. | High / Medium | §6.2 out-of-scope list is a hard gate. Any addition needs a written trade-off (what is cut to pay for it). |
| R-6 | **Data licensing / display.** A filing excerpt or figure is not openly displayable. | Low / High | Public-source-only seed; manifest records licence/public-display basis per source; if in doubt, use the snapshot row + a link, not the excerpt. No internal / employer / confidential data. |
| R-7 | **Prize logistics (China-based entrant) unverified.** Hardware shipping to China, taxes/duties, and whether the contest is "permitted" there for prize delivery are *not verified* from the sources read (research note §3). | Unknown / Low for entry | Does not block entering. Do not assume the prize is collectable; confirm separately before committing effort *on prize grounds*. The design's value is the product + learning, not the hardware. |

---

## 10. Codex implementation brief

### 10.1 Ordered tasks

| Order | Task | Exit criteria |
|---|---|---|
| **T0 — Spike (Day 1, time-boxed)** | Read the Relate quickstart (https://relatedb.ai/docs/get-started/install) + GitHub README (https://github.com/relatedb/relate). Install Relate (one-command skill install if applicable + Python library). Minimal end-to-end: create directory store → write Company/Filing/Fact nodes + vector → Cypher query → close → reopen → same result. Record exact version, install command, and API surface. | Spike report in `docs/SPIKE.md`: version, commands, what worked, what changed vs docs, go/no-go for Python + directory mode. **No feature work before T0 passes.** |
| **T1 — Repo + graph model + seed** | New public repo `linktrace`, licence Apache-2.0 (Relate is Apache-2.0; encouraged licence per Rules §4), topic `relate` (add at creation). Implement the §3 graph model, idempotent seed importer, `SOURCE_MANIFEST.md`, coverage report. Lock the 2 companies / 2 years. | `seed` twice → same counts; `graph inspect` lists both companies; manifest complete. |
| **T2 — Deterministic finance + traversal** | `resolve_company`, `query_company_financials` (YoY/CAGR per §5/IRIS §5), `traverse_graph` (named paths), subgraph-scoped hybrid retrieval. Budgets: 60 s per turn, max 4 tool rounds, max 3 logical searches, max 5 reads per search (IRIS §10.1 starting values). | A1 + A2 + G1 + G2 pass as automated tests. |
| **T3 — Research chat** | CLI `ask` / `compare` + web UI (1 page): facts table, conclusion, evidence cards, graph view with Cypher, follow-up inheritance, clarification path. Publisher: reject unsupported numeric claims (A11). | Canonical question end-to-end in CLI and web; every claim has evidence IDs; follow-up resolves "the second one". |
| **T4 — Deep-report job** | Job state machine, progress, cancel, Markdown report with claim→evidence map + coverage + gaps. Report is a published version; drafts are labelled. | A6 + A11 pass; report re-openable after the process restarts. |
| **T5 — MCP adapter** | Thin MCP server over the §5.3 toolset. No second implementation. | MCP client can call `resolve_company` + `query_company_financials` + `traverse_graph` against the committed store. |
| **T6 — Reproducibility + polish** | Freeze README commands via a clean-clone run (fresh directory / container, no keys, then with a key). R1 test. No-key degradation. `.env.example`, key hygiene check. | Second-person clean-clone run passes; README commands are copy-pasteable. |
| **T7 — Submission pack** | Video ≤ 2 min (script in §10.4), screenshots, DevPost draft, AI/tools statement, disclosure. Final checklist (§11) signed off. | Submission checklist all ticked; repo stays public + tagged through judging (12–16 Dec) and announcement (17 Dec). |

### 10.2 Repo structure (proposed)

```
linktrace/
├── README.md                  # How/why Relate, mode + rationale, commands, key entry, coverage
├── DISCLOSURE.md              # Reused code/design lineage + AI-tools statement
├── LICENSE                    # Apache-2.0
├── .env.example               # LLM key variable name, no value
├── requirements.txt           # Pinned: relate, fastapi/uvicorn, llm sdk, tests
├── pyproject.toml
├── data/
│   ├── relate-store/          # Persistent Relate directory store (committed)
│   │   └── STORE_README.md
│   └── seed/
│       ├── SOURCE_MANIFEST.md
│       ├── companies.json
│       ├── facts.csv          # 2 companies × 2 years × metrics
│       └── excerpts/          # Public filing excerpts for hybrid retrieval
├── src/linktrace/
│   ├── __main__.py            # CLI: ask, compare, seed, graph inspect, serve, mcp, report
│   ├── graph.py               # Relate connection, Cypher, store open/close
│   ├── model.py               # Node/relationship definitions (§3)
│   ├── seed.py                # Idempotent importer + coverage report
│   ├── finance.py             # Deterministic finance: YoY, CAGR, screening
│   ├── retrieval.py           # Subgraph-scoped hybrid retrieval
│   ├── research.py            # Chat service: tools, budgets, follow-up inheritance
│   ├── publisher.py           # Claim→evidence validation (A11 gate)
│   ├── jobs.py                # Deep-report job state machine
│   ├── llm.py                 # Single provider/model adapter, key via env
│   ├── mcp_server.py          # Thin MCP adapter over the same tools
│   └── web/                   # Minimal 1-page UI (static + FastAPI)
├── tests/
│   ├── test_finance_a1.py     # A1 fixture
│   ├── test_screening_a2.py   # A2
│   ├── test_recovery_a6.py    # A6
│   ├── test_publisher_a11.py  # A11
│   ├── test_graph_g1_g2.py    # G1/G2
│   └── test_repro_r1.py       # R1 (no-key path)
└── docs/
    ├── SPIKE.md               # T0 report
    └── VIDEO_SCRIPT.md        # ≤ 2-min script
```

### 10.3 What Codex must verify (not assume)

1. The exact Relate install command, package name, version, and Python API — from the quickstart + installed library, recorded in `docs/SPIKE.md`.
2. Directory-store persistence: close → reopen → identical counts and identical answers to the canonical question.
3. That the committed store is inspectable by a fresh clone with no prior state.
4. That every README command works verbatim in a clean environment (and fix the README, not the judge's environment, when it does not).
5. That no API key, token, or personal data is committed (grep + pre-commit check).
6. That the two demo companies' filings are publicly displayable, with URLs + SHAs in the manifest — no invented financial values anywhere in the demo data.
7. That A1/A2/A6/A11 + G1/G2/R1 all pass before T7.

### 10.4 Demo video — ≤ 2 minutes (script outline)

- **0:00–0:15** — The problem: "A number without a trace is a guess." Show a flat search answer vs the LinkTrace graph.
- **0:15–0:50** — The canonical question: ask, traverse (show the graph + Cypher), facts table, click one claim → filing page.
- **0:50–1:20** — Follow-up ("second company", "official sources only") + peer traversal via a shared person/topic.
- **1:20–1:50** — Deep report: submit, progress, reopen the published Markdown report.
- **1:50–2:00** — Reproducibility: clone → seed → `graph inspect` → first result. End card: repo URL + "Relate directory store included".

---

## 11. Submission checklist

Derived from the research note §9 (Official Rules §§3–4; DevPost overview). Tick each item only with evidence (link / file / test run), not from memory.

- [ ] **New public GitHub repo**, created in the Contest Period (≥ 11 Nov 2026), tagged with GitHub topic **`relate`** (required — submissions without it "may be considered incomplete"). Recommended extra tag: `relate-neo4j-hackathon`. Repo stays public + tagged through judging (12–16 Dec) and winner announcement (17 Dec).
- [ ] **Licence:** Apache-2.0 (or MIT) in the repo.
- [ ] **README answers, in its own words:** *how* Relate is used and *why* (connected context, §4); the mode (**directory** — or single-file, if the spike forced the fallback — and why); what the graph models; prerequisites, install steps, and commands to a first result; path to the persistent store (`data/relate-store/`).
- [ ] **Persistent Relate store in the repo** (`data/relate-store/` + `STORE_README.md`), inspectable without running the app.
- [ ] **Working code with Relate actually running** — judges can clone, run, and see the graph without asking the entrant anything. No-key deterministic path works (R1).
- [ ] **Demo video ≤ 2 minutes** (or a working demo link), accessible without login/payment, own work, third-party assets only with permission. Video shows key-dependent features working.
- [ ] **Screenshots** (useful, not required) — facts table, graph view, evidence card.
- [ ] **DevPost submission:** title + description — what it does, why it is useful, the use case, and **what connects to what**.
- [ ] **Statement of Product capabilities, third-party tools, and AI tools used** — including Codex (what it was used for) and the LLM provider/model. In both the DevPost submission and `DISCLOSURE.md` / README.
- [ ] **Disclosure of reused code / design lineage** — IRIS design experience reused; any reused code listed by file/origin; only Contest-Period work presented as judged work.
- [ ] **LLM keys:** README states provider, model, and the exact key-entry point. No real keys committed or shared. Features needing a key are shown working in the video.
- [ ] **Branding:** Relate / Neo4j name/logo/mascot used only to identify the Product, per Neo4j brand guidelines; logo/mascot not modified; no suggestion of Neo4j endorsement.
- [ ] **No disallowed content; no other people's personal data; no confidential/employer data.** Public sources only.
- [ ] **Submitted on DevPost on/before Fri 2026-12-11, 18:00 PST** (Sat 2026-12-12, 10:00 CST). Edits allowed until the deadline.

---

## 12. What this design deliberately leaves open

1. **The two demo companies** — locked on Day 1 by Codex against the public-source criteria in §5.4, not named here, so no financial value is invented in a design doc.
2. **The exact Relate package / install command and the exact LLM provider/model/key variable** — locked by the T0 spike and frozen in the README; this doc gives the decision rule, not a guess.
3. **Whether the MCP server ships in the MVP or as a stretch** — T5 is ordered after the core loop (T3–T4). If the deadline tightens, T5 is cut before M5–M7.
4. **Prize logistics for a China-based entrant** — unverified (research note §3 / risk R-7); tracked separately, not assumed in this design.

---

*End of design. Next step: T0 spike (Relate quickstart → persistent directory store → Cypher round-trip), then T1 repo + seed. Do not start feature work before the spike report exists.*
