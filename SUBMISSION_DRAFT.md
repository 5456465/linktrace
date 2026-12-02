# LinkTrace — Devpost submission draft

**Proposed title:** LinkTrace · Filing-backed company research

**Short description:** Compare listed companies and open the SEC filing behind each number. LinkTrace connects financial facts, filing evidence, peer companies, and the people who link them.

## What it does

LinkTrace helps research and corporate strategy analysts defend a comparison to a client or portfolio manager. The demo compares Home Depot and Lowe’s on consolidated revenue and operating cash flow for FY2023 and FY2025. Open a value to see the financial statement it came from. Ask about the second company to retain the original ranking, snapshot and official-source scope. Publish the follow-up as Markdown with citations and coverage gaps.

## What connects to what

Relate links each company to the filings it submitted, each filing to its reported facts and excerpts, and each derived growth rate to its source inputs. A peer edge joins Home Depot and Lowe’s. The filings that mention Marvin Ellison connect his former Home Depot role to his disclosed role at Lowe’s. The app shows the Cypher and parameters for a replayable graph walk. Embedded Relate v1.4.0 persists this graph and its excerpt vector index at `data/relate-store/`. The [README](README.md) explains independent inspection and the no-key path.

## Product capabilities, third-party tools, and AI

LinkTrace uses Relate’s Python embedding, persistent directory storage, Cypher, vector index, hybrid retrieval, and CLI inspection. Python computes financial values with decimals. FastAPI and Uvicorn serve the web UI. SQLite persists report jobs. A thin MCP stdio adapter exposes the same research tools.

OpenAI Codex from the GPT-6 family assisted with source research, implementation, testing, and documentation. The app uses the OpenAI Python SDK with only **`gpt-5.4-mini-2026-03-17`** for typed intent parsing and conclusion assembly. Enter a judge-supplied key via **`LINKTRACE_LLM_API_KEY`**. Deterministic research, evidence inspection, and cited reporting work without the key.

LinkTrace is a new contest-period project. IRIS contributed design contracts and fixture scenarios. All application code was implemented for LinkTrace. The packaged demo comes from public filings. [Full disclosure and licenses](DISCLOSURE.md) · [Source manifest](data/seed/SOURCE_MANIFEST.md)

## Submission checklist

Official Rules §§3–4 were rechecked on November 28, 2026. The deadline is **December 11, 2026 at 18:00 PST**, or **December 12 at 10:00 China Standard Time**. The requested three-hour freeze is **December 11 at 15:00 PST**. [Official Devpost rules](https://relate.devpost.com/rules)

- [ ] Public GitHub repository with the `relate` topic through the winner announcement. The entrant owns repository creation, the first commit and publication. [Apache-2.0 license](LICENSE)
- [x] README describes Relate’s role, the directory store, setup and first result. [README](README.md)
- [x] Packaged Relate directory store is independently readable. A fresh copy opened with v1.4.0. [Store inspection instructions](data/relate-store/STORE_README.md) · [Build log](BUILD_LOG.md)
- [x] No-key CLI research, evidence, replay, and reports verified on a fresh copy. [Build log](BUILD_LOG.md)
- [x] Full install and browser run verified in a clean environment (2026-12-01): fresh copy + fresh venv, `pip install -r requirements.txt` succeeds (FastAPI/Uvicorn now installable), README quick start passes, 15/15 tests pass, web UI serves and re-captured screenshots are byte-identical to `docs/screenshots/`. Credential scan (`scripts/pre-commit --worktree`) clean; first commit would add 61 files (re-counted 2026-12-02, tests 15/15 re-run the same day). See `FIRST_COMMIT_RUNBOOK.md`.
- [ ] Live keyed flow verified with the entrant's key (`LINKTRACE_LLM_API_KEY`). The drafted conclusion has not yet run against the real model; the video needs this run first.
- [ ] Public demo video of at most two minutes or a working public demo link, showing the keyed flow. [Video script](docs/VIDEO_SCRIPT.md)
- [x] Screenshots of the populated facts table, graph view, and evidence card — captured 2026-11-28 via `scripts/capture_demo.py` (Playwright Chromium) into `docs/screenshots/` (`facts.png`, `evidence.png`, `graph.png`); verified by reading all three. Facts table CAGRs now render at 2dp (3.86%, -12.19%, -0.05%, 10.08%).
- [x] Devpost title, use case, benefits, and graph connections drafted above.
- [x] Product, third-party tools, Codex use, app model, and IRIS lineage disclosed. [Disclosure](DISCLOSURE.md)
- [x] Exact key entry point documented. Credential-shape checks passed. [README](README.md) · [Build log](BUILD_LOG.md)
- [x] Relate and Neo4j names identify the Product. The visuals use original LinkTrace branding.
- [x] Demo content uses public financial reports and public professional roles. [Source manifest](data/seed/SOURCE_MANIFEST.md)
- [x] SHA-256 of original SEC filing bytes and local evidence captures. [Source manifest](data/seed/SOURCE_MANIFEST.md)
- [ ] Entrant submits on Devpost before the official deadline.
