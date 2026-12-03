# CODEX_TASK.md — LinkTrace build (Neo4j Relate Hackathon)

Copy-paste task for Codex. Read `PRODUCT_DESIGN.md` (§3 graph model, §5
architecture, §6 MVP, §10 ordered build) and `docs/SPIKE.md` (T0 report —
the Relate API surface in there is verified, use exactly that) before
writing any code. The research note is at
`~/workspace/hackathons/_research/neo4j-relate.md`.

## 0. Context

- Product: **LinkTrace** — ask a business question, get an answer traceable
  company → filing → fact → person → peer through a persistent Relate graph.
- Contest: Relate by Neo4j Hackathon, theme "Context, Connected".
  DevPost: https://relate.devpost.com/ — Rules: https://relate.devpost.com/rules
- Deadline: **Sat 2026-12-12, 10:00 CST** (Fri 2026-12-11, 18:00 PST).
  Freeze the repo ≥ 3 hours before the deadline.
- This repo: `~/workspace/hackathons/neo4j-relate/`. It is a NEW project
  started in the Contest Period. Do NOT submit or copy the IRIS repo as-is.
- Status now: design + T0 spike done (Relate v1.4.0 GO, see `docs/SPIKE.md`).
  No app code exists yet. No LICENSE file exists yet.

## 1. Mandatory rules (violating any of these fails acceptance)

1. **Relate v1.4.0, Python 3.12, directory store.** `pip install relate-db`
   pinned as `relate-db==1.4.0` in `requirements.txt`. Store at
   `data/relate-store/` (directory mode). In-memory is FORBIDDEN. Single-file
   only if directory mode breaks — record the switch in README, never silent.
2. **No invented financial figures.** Demo data comes from REAL public
   filings only. Select the demo company pair yourself against
   `PRODUCT_DESIGN.md` §5.4 (2 companies, same sector, same currency,
   2 fiscal years, annual reports publicly available in English and openly
   displayable). Record every source URL + SHA + capture date in
   `data/seed/SOURCE_MANIFEST.md`. If a figure cannot be traced to a public
   filing, do not include it — show it as missing.
3. **Test fixture only:** the IRIS A1 fixture (Company A revenue 100 → 121,
   million, FY2023 → FY2025; Company B opening value 0) is for automated
   tests only, `snapshot_version: fixture-1`. Demo data and test data are
   NEVER mixed.
4. **Deterministic finance:** YoY needs prior > 0; CAGR only for positive
   start/end and a valid year gap; 0 is a valid value, missing is NOT 0;
   currency/scope mismatch → `not_calculable` with a reason. Every result
   carries inputs, `formula_version`, and `evidence_ids`. Values are decimal
   strings, never floats.
5. **Evidence-bound claims:** every claim is `fact` / `inference` /
   `open_question` with `evidence_ids`. A numeric claim without a matching
   `Fact` node is REJECTED by the publisher (A11) — shown as a gap, never
   published. Unsupported claims are never invented.
6. **No secrets, ever.** No API keys, tokens, or `.env` files in the repo.
   `.env.example` lists variable names with NO values. LLM key entry point:
   env var (freeze the name, e.g. `LINKTRACE_LLM_API_KEY`) and/or a settings
   field in the web UI. Grep before every delivery (§6).
7. **One LLM provider, one model, locked and stated.** Pick ONE provider and
   ONE model for the app's drafting/parsing, verify it exists, and state it
   verbatim in the README with the exact key-entry point. The LLM is used
   ONLY for (a) intent/entity parsing into typed tool calls and (b) drafting
   conclusion text from already-verified facts. It never produces a number.
   Without a key, deterministic finance, traversal, evidence inspection and
   the report skeleton MUST still work (R1) — the UI says "needs a key" plainly.
8. **Do NOT commit.** Leave all files uncommitted — the first commit is made
   by the entrant under their account, dated in the Contest Period. Do not
   run `git commit`, `git push`, or create a GitHub repo/remote.
9. **PATH:** `~/.local/bin` is NOT on PATH in this VM. Use absolute paths
   (`/home/hatch/.local/bin/relate`) or `export PATH="$HOME/.local/bin:$PATH"`
   in every shell command and in every README command.
10. **Record real results only.** Update `BUILD_LOG.md` after every round
    with the exact commands run, real outputs, and the model used. Never
    fabricate a test result, a figure, or a capability.

## 2. Ordered tasks (do not skip ahead)

### T1 — Repo + graph model + seed (exit: §2.1)

- Add Apache-2.0 `LICENSE` (Relate is Apache-2.0; encouraged licence).
- Implement the §3 graph model: nodes Company, Filing (with `REVISION_OF`
  chain), Fact, Evidence, Person, Event, Topic, Metric; relationships
  FILES, CONTAINS, SUPPORTS, PEER_OF, MENTIONS, HOLDS_ROLE, PARTICIPATES_IN,
  ABOUT, REVISION_OF, DERIVED_FROM.
- Idempotent seed importer (`python -m linktrace seed --store data/relate-store`):
  re-running changes nothing; prints coverage (companies, years, metrics,
  missing cells). Seed the persistent directory store and commit it in the
  repo with `data/relate-store/STORE_README.md` (mode, Relate version, how
  to inspect).
- `data/seed/`: `SOURCE_MANIFEST.md` (every source URL, SHA, capture date,
  licence/public-display basis, coverage gaps), `companies.json`,
  `facts.csv` (2 companies × 2 years × metrics), `excerpts/` (public filing
  excerpts for hybrid retrieval, with sources).
- `python -m linktrace graph inspect` prints node/relationship counts by
  type and lists the 2 companies.
- Exit: seed twice → same counts; inspect lists both companies; manifest complete.

### T2 — Deterministic finance + traversal (exit: A1, A2, G1, G2 pass)

- `resolve_company`, `query_company_financials` (YoY/CAGR per §5.4/IRIS §5),
  `traverse_graph` (named paths: Company→Filing→Fact, Company→Peer→Company,
  via Person/Event/Topic), subgraph-scoped hybrid retrieval
  (`search_evidence` constrained to the traversed subgraph; excerpts resolve
  to `Evidence` nodes). Use the verified vector API from `docs/SPIKE.md`
  (vector index + `db.index.vector.queryNodes`, brute-force cosine as
  fallback check).
- Budgets: 60 s per turn, max 4 tool rounds, max 3 logical searches, max 5
  reads per search.
- Exit: tests A1 + A2 + G1 + G2 pass (§5).

### T3 — Research chat: CLI + web UI (exit: canonical question end-to-end)

- CLI: `linktrace ask`, `linktrace compare`. Web UI: one page — question
  box, facts table, conclusion, evidence cards, graph view with the Cypher
  query that produced it, job status.
- Every answer shows its Cypher query (re-runnable against the committed
  store). Every claim has kind + evidence IDs. Follow-up inherits ranking,
  companies, snapshot version and says so ("the second one" resolves to the
  2nd company in the original ranking). Ambiguity/missing period →
  structured clarification, never a guess.
- Publisher (§1.5) rejects unsupported numeric claims.
- Exit: canonical question (PRODUCT_DESIGN.md §2.1) end-to-end in CLI and
  web; follow-up resolves "the second one"; no-key path works (R1).

### T4 — Deep-report job (exit: A6, A11 pass)

- Job state machine `queued → running → completed | failed | cancelled`
  (in-process async + SQLite job store under `data/`). Submit a follow-up as
  a report; progress visible; cancel works; a failed job explains why.
- Markdown report with claim→evidence map, coverage, gaps. A report is a
  published version; a draft is never presented as final. Report re-openable
  after the process restarts.
- Exit: A6 + A11 pass (§5).

### T5 — MCP adapter (thin; cut first if the deadline tightens)

- Thin MCP server over the same toolset (`resolve_company`,
  `query_company_financials`, `traverse_graph`, `search_evidence`,
  `read_evidence`). No second implementation.
- Exit: an MCP client can call `resolve_company` +
  `query_company_financials` + `traverse_graph` against the committed store.

### T6 — Reproducibility + polish (exit: clean-clone run passes)

- Freeze README commands via a CLEAN-CLONE run: fresh directory, no keys,
  follow README exactly — deterministic facts, traversal, evidence
  inspection work; then with a key, full chat works. Fix the README (not the
  judge's environment) when a command fails.
- R1 test. `.env.example`, key-hygiene check (a grep that fails if a
  key-shaped value is staged). `requirements.txt` pinned (incl.
  `relate-db==1.4.0`). `pyproject.toml` if needed.
- Exit: clean-clone run passes; README commands are copy-pasteable.

### T7 — Submission pack (exit: checklist §7 all ticked with evidence)

- `docs/VIDEO_SCRIPT.md` (≤ 2-min script per PRODUCT_DESIGN.md §10.4),
  screenshots, DevPost draft (complete `SUBMISSION_DRAFT.md` from the real
  build), AI/tools statement, `DISCLOSURE.md` completed with REAL facts
  (AI use incl. Codex + model, reused code/libraries with licences, what
  was built in the Contest Period — do NOT leave it blank).
- Final re-check of https://relate.devpost.com/rules.
- Exit: submission checklist (§7) all ticked with evidence.

## 3. Repo structure (implement as specified)

```
linktrace/  (this repo — ~/workspace/hackathons/neo4j-relate/)
├── README.md                  # How/why Relate, mode + rationale, commands, key entry, coverage
├── DISCLOSURE.md              # Completed with real facts (see T7)
├── LICENSE                    # Apache-2.0
├── .env.example               # LLM key variable name, no value
├── requirements.txt           # Runtime dependencies. Run tests with python -m unittest discover -s tests -q
├── pyproject.toml
├── CODEX_TASK.md              # this file
├── BUILD_LOG.md               # real commands/results per round
├── data/
│   ├── relate-store/          # Persistent Relate directory store (committed)
│   │   └── STORE_README.md
│   └── seed/
│       ├── SOURCE_MANIFEST.md
│       ├── companies.json
│       ├── facts.csv
│       └── excerpts/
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
│   ├── test_finance_a1.py
│   ├── test_screening_a2.py
│   ├── test_recovery_a6.py
│   ├── test_publisher_a11.py
│   ├── test_graph_g1_g2.py
│   └── test_repro_r1.py
└── docs/
    ├── SPIKE.md               # T0 report (already written — do not overwrite)
    └── VIDEO_SCRIPT.md
```

## 4. Acceptance tests (all must pass before T7)

| ID | Check |
|----|-------|
| A1 | Fixture: Company A revenue 100 (FY2023) → 121 (FY2025), million, same currency/scope. Company B opening value 0. → A: 2-year CAGR = **10%**, all inputs cited. B: CAGR **not computable**, reason shown. |
| A2 | 3 companies, 2 meet the same cross-period condition, 1 missing a year. Page 1, 1 per page, then full list. → Missing year listed separately. Total hits **2**. Stable sort; paged results merge without duplication. Follow-up "the second one" resolves to the 2nd company in the original ranking. |
| A6 | Publish/confirm with a stale `run_id` / old snapshot version → **rejected**. Interrupt seeding mid-run, then re-run → resume from last checkpoint; already-accepted content not duplicated. |
| A11 | Writer outputs (a) an inaccessible evidence ID, (b) an out-of-scope assertion, (c) a half-finished report. → **No publication** of the unsupported assertion; evidence gap shown; half-finished file **not downloadable**; published Markdown independently readable. |
| G1 | Canonical question; inspect the answer's Cypher + path. → Path contains `Company -[FILES]-> Filing -[CONTAINS]-> Fact` for **both** companies and a `PEER_OF` edge between them. Re-running the shown Cypher against the committed store returns the same nodes. |
| G2 | Click a Person node shared by both companies' filings. → Traversal lists both companies and the filings that mention that person. No company shown that the graph does not connect. |
| R1 | Fresh clone, no keys, follow README exactly. → Deterministic facts, traversal, evidence inspection work with **no LLM key**. Chat drafting degrades gracefully ("needs a key — see README") instead of failing or inventing text. With a judge-supplied key, full chat works. |

Test command (documented in README and BUILD_LOG.md): `python -m unittest discover -s tests -q`.

## 5. Verification (run after every round; record real output in BUILD_LOG.md)

```bash
cd ~/workspace/hackathons/neo4j-relate
python -m unittest discover -s tests -q
python -m linktrace seed --store data/relate-store && python -m linktrace seed --store data/relate-store
python -m linktrace graph inspect
python -m linktrace compare --companies "<A>" "<B>" --years 2023 2025
# close → reopen: run graph inspect twice, in separate processes; counts must match
# secrets grep (must return nothing):
grep -R -iE "api[_-]?key|sk-[A-Za-z0-9]|ghp_|gho_|AKIA[0-9A-Z]{16}" --exclude-dir=.git --exclude-dir=data/relate-store --exclude-dir=.venv . || true
grep -R "openai\|anthropic\|api.openai" src/ tests/ requirements.txt | grep -v "llm.py" || true
```

## 6. Submission checklist (tick only with evidence)

- [ ] Public GitHub repo, tagged `relate` (required; `relate-neo4j-hackathon` recommended), Apache-2.0 licence. Repo stays public + tagged through judging (12–16 Dec) and announcement (17 Dec). (Repo creation/push is the ENTRANT's step — do not do it; leave files uncommitted.)
- [ ] README answers: how Relate is used and why; mode (**directory**) + rationale; what the graph models; prerequisites, install steps, commands to a first result; path to the persistent store (`data/relate-store/`).
- [ ] Persistent Relate store in the repo (`data/relate-store/` + `STORE_README.md`), inspectable without running the app.
- [ ] Working code with Relate actually running — clone, run, see the graph without asking the entrant anything. No-key deterministic path works (R1).
- [ ] Demo video ≤ 2 minutes (or working demo link), accessible without login/payment; shows key-dependent features working.
- [ ] Screenshots — facts table, graph view, evidence card.
- [ ] DevPost submission: title + description — what it does, why useful, use case, **what connects to what**.
- [ ] Statement of Product capabilities, third-party tools, and AI tools used — including Codex (what it was used for) and the LLM provider/model. In DevPost submission AND `DISCLOSURE.md` / README.
- [ ] Disclosure of reused code / design lineage — IRIS design experience reused; any reused code listed by file/origin; only Contest-Period work presented as judged work.
- [ ] LLM keys: README states provider, model, exact key-entry point. No real keys committed or shared.
- [ ] Branding: Relate / Neo4j name/logo/mascot only to identify the Product, per brand guidelines; logo/mascot not modified; no suggestion of endorsement.
- [ ] No disallowed content; no other people's personal data; no confidential/employer data. Public sources only.
- [ ] Submitted on DevPost on/before Fri 2026-12-11, 18:00 PST (Sat 2026-12-12, 10:00 CST). (Formal submission is the ENTRANT's step — do not submit.)
