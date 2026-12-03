# BUILD_LOG.md — LinkTrace (Neo4j Relate Hackathon)

Only real commands and results are recorded here. Do not add a result that
was not run.

## 2026-11-28 — T0 spike (coordinator, before Codex)

- Time: 2026-11-28 ~17:25 CST.
- Relate CLI: installed via official `install.sh` (signature verified) →
  **Relate v1.4.0** at `/home/hatch/.local/bin/relate`.
- Relate Python: `pip install relate-db` in a venv → **relate-db 1.4.0**,
  `import relate` works, Python 3.12.3.
- Skill: `relate skill install --agent codex` → `/home/hatch/.codex/skills/relate`.
- Spike script `/tmp/spike-relate/spike.py`: **ALL 10 CHECKS PASSED** (125 ms)
  — directory store write, vector index + `queryNodes` top-k, brute-force
  cosine agreement, Company→Filing→Fact traversal for both companies,
  PEER_OF traversal, close → reopen identical counts/traversal/vector.
- CLI judge path: `relate --database <store> --read-only --mode envelope`
  returns identical rows; `relate info` shows native directory, 8 nodes,
  7 rels, 1 vector index; store 28K.
- Full report: `docs/SPIKE.md`. Verdict: **GO — Python + directory store**,
  pin `relate-db==1.4.0`.
- Codex for the build: `/home/hatch/.local/bin/codex` (0.172.0), login
  "Logged in using ChatGPT", model `-m gpt-6.2-sol`
  `-c model_reasoning_effort="high"`, stdin always closed (`</dev/null`).

## 2026-11-28 — Portfolio plan update (round-based)

- Source: `~/workspace/hackathons/_shared/SCHEDULE.md` (revised 2026-11-28),
  template `~/workspace/hackathons/_shared/JUDGE_REVIEW.md`.
- Rounds: R0 spike (done, GO — see above) → R1 MVP (Codex run in progress,
  session proc_413d4ba13af3, ~4 min in at 17:29 CST) → **R2 judge simulation**
  → R3 depth/polish only where it moves a judging criterion → R4 submission
  readiness. MVP is phase 1, not the finish line.
- **R2 (queued, runs only after R1 MVP is verified):** score LinkTrace
  against the official Neo4j criteria (Relate/context 30, Functionality 25,
  Usefulness 20, Documentation 15, Creativity 10) using the
  `_shared/JUDGE_REVIEW.md` template — pass/fail gates first (meaningful
  Relate use, persistent inspectable store, repo tagged `relate`, unaided
  setup, no committed keys, AI use disclosed), then per-criterion scores with
  file/line evidence for every gap. Run ONE Codex fix round (same binary,
  `gpt-6.2-sol` high) on the highest-leverage gaps, then re-score. Record
  BOTH scores in this BUILD_LOG.md.
- Parallel tracks: Atlassian and Cognizant builds have started in parallel
  on the same shared Plus account. Rate-limit rule: if a Codex run hits a
  rate limit, PAUSE and report the exact error — never retry in a loop, never
  pay extra, never switch model. Deadline order decides who gets the next
  round (Google Dec 1 → Neo4j Dec 12 → Atlassian Dec 23 → Cognizant Jan 12).
- Target submission-ready for LinkTrace: Fri 2026-12-05 (per revised
  schedule); hard deadline Sat 2026-12-12 10:00 CST, freeze repo ≥3h before.

## 2026-11-28 — T1 seed and directory persistence

- Development tool was Codex (GPT-6). The coordinator records the planned CLI model as `gpt-6.2-sol`; the active API turn does not expose its exact variant.
- `relate --version` returned Relate v1.4.0. `python3 --version` returned Python 3.12.3.
- SEC EDGAR browser-search reads verified three public filings. Shell `curl -fLsS --max-time 20 -A 'LinkTrace public filing research (software evaluation)' https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm -o /tmp/linktrace-wmt.html` failed to connect to the managed proxy. Original-file bytes are unavailable. The seed manifest records hashes of the packaged evidence captures.
- `.venv/bin/pip install --retries 0 --timeout 6 relate-db==1.4.0 fastapi uvicorn openai pytest mcp playwright` failed at package discovery. The cached official Relate wheel installed via `.venv/bin/pip install --no-index --find-links /tmp/linktrace-wheelhouse -r requirements.txt` when the requirements contained only Relate.
- The engine rejected a directory containing only the store README as ambiguous legacy storage and rejected `BEGIN` as a Cypher statement. Initialized Relate before placing the README in the directory and verified the installed connection's DB-API transaction methods.
- With `PATH="$PWD/.venv/bin:$HOME/.local/bin:$PATH" PYTHONPATH="$PWD/src"`, ran `python -m linktrace seed --store data/relate-store` twice and `python -m linktrace graph inspect` before and after. Both output comparisons were identical. Coverage was two companies, FY2023 and FY2025, two metrics and zero missing cells. The inspector listed Lowe’s and The Home Depot. `relate info --database data/relate-store` reported native directory, Parquet format 5, 31 nodes, 43 relationships and one vector index.
- `python -m unittest discover -s tests -q` found zero tests in this round. The comparison command was pending T2. Broad secret-name scan returned only PRODUCT_DESIGN.md and CODEX_TASK.md. Provider scan returned zero matches.

## 2026-11-28 — T2 finance, traversal and retrieval

- Codex (GPT-6, active variant unavailable). With `PATH="$PWD/.venv/bin:$HOME/.local/bin:$PATH" PYTHONPATH="$PWD/src"`, `python -m unittest discover -s tests -q` ran 5 tests in 0.094 s, OK (A1, A2, G1, G2).
- `python -m linktrace seed --store data/relate-store` twice and `python -m linktrace graph inspect` in two separate processes produced identical outputs. Four derived CAGR Facts added eight DERIVED_FROM edges and eight additional SUPPORTS edges.
- `python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2023 2025` returned Home Depot revenue CAGR 3.860152% and cash-flow CAGR −12.189661%, and Lowe’s revenue CAGR −0.05269% and cash-flow CAGR 10.081498%. The inputs are in the comparison output.
- Relate vector query and brute-force cosine agreed for the shared-person evidence scope. Broad secret-name scan found two design docs that mention credentials. Provider scan was empty. A loopback socket bind failed with `[Errno 1] Operation not permitted`.

## 2026-11-28 — T3 research chat and web interface

- Codex (GPT-6, active variant unavailable). App provider/model verified in official documentation: OpenAI `gpt-5.4-mini-2026-03-17`, Structured Outputs via the Responses API.
- `python -m linktrace ask "Compare Home Depot and Lowe’s on revenue and operating cash flow, FY2023 vs FY2025. Explain the difference using official filings." --json > /tmp/linktrace-canonical.json` answered for both companies and reported drafting needs a key.
- `python -m linktrace ask "For the second one, what changed in operations? Use official filings only." --context /tmp/linktrace-canonical.json --json > /tmp/linktrace-follow.json` selected Lowe’s and cited E-low-2025-cash-drivers. `python -m linktrace graph replay /tmp/linktrace-canonical.json` returned the graph.
- `python -m unittest discover -s tests -q` ran 8 tests in 0.267 s, OK. It exercised the same web controller used by the HTTP endpoints, canonical question, follow-up context, evidence inspection, clarification, and a mocked model proposal.
- Two seeds and two separate inspector runs returned identical outputs. `python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2023 2025` completed. `node --check src/linktrace/web/app.js` exited 0.
- `python -m linktrace serve` failed with `No module named 'uvicorn'`. The cloud desktop tools and runtime helpers were absent. Launching installed Chromium through Playwright failed with `Hatch WebGL domain policy is required for browser startup`. A browser and live web transport remain unverified.
- Broad grep returned design docs, key-entry metadata, and the key-status UI. Provider scan outside llm.py returned the dependency line `openai==2.30.0` only.

## 2026-11-28 — T4 report jobs and recovery

- Codex (GPT-6, active variant unavailable). `python -m unittest discover -s tests -q` ran 11 tests in 0.336 s, OK. Tests exercised stale run and snapshot rejection, seed checkpoint/resume, running cancellation, failed partial output, and Markdown reopening.
- `python -m linktrace seed --store data/relate-store` twice and `python -m linktrace graph inspect` twice in separate processes produced identical outputs.
- `python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2023 2025 --json > /tmp/linktrace-t4-compare` followed by `python -m linktrace ask "For the second one, what changed in operations? Use official filings only." --context /tmp/linktrace-t4-compare --json > /tmp/linktrace-t4-follow` succeeded. Separate subprocesses ran `python -m linktrace report submit --run-id <follow-up run ID> --snapshot sec-hd-low-20261128-v1 --queue-only`, `python -m linktrace report work`, `python -m linktrace report show <returned job ID>`, and `python -m linktrace report status <returned job ID>`. The recorded output was `queued`, `completed`, `# LinkTrace research report`.
- `python -m compileall -q src` and `node --check src/linktrace/web/app.js` exited 0. Broad credential-name scan and provider scan retained the same documented benign matches.

## 2026-11-28 — T5 MCP stdio adapter

- Codex (GPT-6, active variant unavailable). Verified the MCP 2025-11-25 stdio, lifecycle and tools specifications. `python -m unittest discover -s tests -q` ran 12 tests in 0.764 s, OK.
- The test launched `python -m linktrace mcp` as a separate process, negotiated the protocol, listed five tools, and invoked all five. It resolved NYSE:LOW, read Lowe’s reported revenue (86377, 86286), confirmed PEER_OF, checked company-scoped search results, and reopened the cited Home Depot FY2025 net-sales row.
- `python -m linktrace seed --store data/relate-store` twice and `python -m linktrace graph inspect` twice produced identical outputs. `python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2023 2025` completed. Broad credential-name and provider scans had the same documented benign matches.

## 2026-11-28 — T6 reproducibility and key hygiene

- Codex (GPT-6, active variant unavailable). The first copied-store test failed with a read-only storage error. Relate v1.4.0 reported that the store was missing if the root/WAL lock markers were removed and that the WAL was missing if its current segment was removed. A copy with both markers and the current WAL opened read-only without the transient writer files. Updated `.gitignore` and the store README accordingly.
- Archived the prospective repository files using `git ls-files -z --cached --others --exclude-standard | tar -cf - --null -T - | tar --no-same-owner -xf - -C "$LINKTRACE_CLEAN_DIR"`. The first extraction without `--no-same-owner` exited 2 due to ownership mapping. The repository has no commits, so this used a fresh file copy.
- In `/tmp/linktrace-clean.FjyrrJ`, extracted the first two Bash blocks from README into `run-readme-core.sh` and ran `PIP_NO_INDEX=1 PIP_FIND_LINKS=/tmp/linktrace-wheelhouse bash run-readme-core.sh`. A fresh Python 3.12.3 virtual environment installed Relate v1.4.0 from the local wheel. The README walked the store, replayed Cypher, selected Lowe’s for the follow-up, reported “Drafting needs a key — see README”, and reopened a completed report in another process. The suite at that point ran 14 cases with one ASGI test skipped.
- `python -m pip install --retries 0 --timeout 8 -r requirements.txt` in the same fresh copy failed to obtain `fastapi==0.135.1`, even though the pinned release exists on PyPI. A subsequent `python -m linktrace serve` reported `No module named 'uvicorn'`.
- `python -m unittest discover -s tests -q` next ran 15 cases in 1.635 s, with 14 passed and one ASGI test skipped. The additional test used the SDK adapter with a stub SDK transport and verified the locked model, strict schemas and publication. No live judge key was configured.
- `./scripts/pre-commit --worktree` and `./scripts/pre-commit --staged` exited 0. A stray credential-shaped test string in a disposable Git index caused the hook to exit 1 and print only the filename. No staged files or commits were created in the project.

## 2026-11-28 — T7 submission draft and final verification

- Codex (GPT-6, active variant unavailable). Rechecked the [official Devpost rules](https://relate.devpost.com/rules), including §§1, 3, 4, and 8. The deadline remains December 11, 2026 at 18:00 PST. Completed the submission draft, disclosure, 1:55 video script, and screenshot capture helper. Public repository publication and formal submission remain entrant actions.
- `python -m unittest discover -s tests -q` ran 15 cases in 2.439 s. Fourteen passed, including A1, A2, A6, A11, G1, G2, MCP and no-key R1. The ASGI transport case skipped because FastAPI and HTTPX were absent.
- Final `python -m linktrace seed --store data/relate-store` twice and `python -m linktrace graph inspect` twice returned identical pairs. `python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2023 2025` succeeded. `python -m linktrace graph focus event event-ellison-hd-departure` returned the evidence path. `relate info --database data/relate-store` reported 35 nodes, 59 relationships and one vector index, native directory Parquet format 5, checkpoint LSN 6.
- The three capture SHA-256 values matched the manifest. A retry for each original SEC URL using `curl -fLsS --max-time 8 -A 'LinkTrace public filing research (software evaluation)' <original URL> -o <temporary path>` returned exit 7 at the managed proxy. No original-filing hash was recorded.
- Repeated the README run on the final file copy at `/tmp/linktrace-final.4FQdn5` with a newly created virtual environment and `PIP_NO_INDEX=1 PIP_FIND_LINKS=/tmp/linktrace-wheelhouse bash run-readme-core.sh`. Relate v1.4.0 installed, the 15-case suite ran with one skip, and the no-key follow-up and report reopen succeeded. The CLI command `relate --database data/relate-store --read-only --mode jsonl 'MATCH (c:Company) RETURN c.name AS name ORDER BY name LIMIT 2'` listed both companies. `PYTHONPATH=/usr/lib/python3/dist-packages PIP_NO_INDEX=1 python -m pip install --no-build-isolation -e .` built and installed `linktrace-0.1.0`; `linktrace --help` printed its commands.
- `node --check src/linktrace/web/static/app.js`, `python -m compileall -q src scripts tests`, `./scripts/pre-commit --worktree`, and `./scripts/pre-commit --staged` exited 0. The broad scan matched documentation, key-variable metadata, UI wording, and the hook pattern. The provider scan outside llm.py matched the pinned SDK and the stub test only.
- Browser screenshots and a keyed video are pending. The capture helper compiled, but there was no supported browser launch or live web process in this workspace. The Git repository still reports “No commits yet on main.”

## 2026-11-28 — R1 independent verification (coordinator, after Codex exit 0)

Codex run: `/home/hatch/.local/bin/codex exec -m gpt-6.2-sol
-c model_reasoning_effort="high"`, session proc_413d4ba13af3, exit 0,
~25.8 min, 252,156 tokens. All files uncommitted, as required.

- **Tests (re-run by coordinator):** `python -m unittest discover -s tests -q`
  → **15 tests, OK, 0 skipped** (2.9 s). Note: the suite uses unittest, not
  pytest as [CODEX_TASK.md §4](docs/process/CODEX_TASK.md) named — README documents the unittest command.
  The 1 skipped test in Codex's run was the ASGI transport test, skipped
  because fastapi/httpx were absent from the venv; after the coordinator
  installed `requirements.txt` it runs and passes.
- **All 8 figures spot-checked against SEC EDGAR XBRL company facts**
  (`data.sec.gov/api/xbrl/companyfacts/`, downloaded by coordinator curl)
  and the 10-K HTML itself: HD revenue 152,669 / 164,683; HD OCF 21,172 /
  16,325; LOW revenue 86,377 / 86,286; LOW OCF 8,140 / 9,864 (USD millions).
  All 8 match. CAGRs recomputed by hand: HD revenue 3.86%, HD OCF −12.19%,
  LOW revenue −0.05%, LOW OCF 10.08% — all match the app output.
- **CLI walkthrough (README, no key):** `graph inspect` (35 nodes, 59 rels),
  `compare` (facts table + CAGRs + evidence IDs + Gap note + Cypher with
  parameters), `ask` canonical question (status answered), `graph replay`,
  follow-up "second one" → selects Lowe's and inherits ranking/companies/
  snapshot, `report submit/status/show` → completed, published Markdown with
  claim→evidence map, re-openable. All exit 0.
- **Store:** `relate info` → native directory, 35 nodes, 59 rels, 1 vector
  index, Parquet format 5. CLI read-only query of the committed store returns
  identical rows. Seed twice + inspect twice → identical outputs.
- **Vector:** `search_evidence(..., verify_vector=True)` → method `index`,
  index == brute-force cosine: **True**. Hybrid retrieval genuinely works
  (an earlier 0-score reading was the coordinator printing a field the
  result dicts do not carry — not an app defect).
- **Web (verified by coordinator — Codex's sandbox could not):**
  `pip install -r requirements.txt` in the repo venv → exit 0 (fastapi
  0.135.1, uvicorn 0.41.0, openai 2.30.0). `linktrace serve` → HTTP 200 on
  `/` with the canonical question prefilled; `POST /api/ask` → HTTP 200,
  status answered, all 4 series × 2 facts, "Drafting needs a key — see
  README." (The earlier `/api/compare` 404 was the coordinator guessing a
  route that does not exist; real routes are `/api/ask`, `/api/evidence/*`,
  `/api/graph/*`, `/api/reports*`.)
- **MCP:** `test_mcp.py` passes within the 15 (protocol negotiated, 5 tools
  listed and invoked in Codex's T5 run).
- **Secrets:** grep for key-shaped values → no real secrets. Only benign
  matches (variable names, `llm.py` reading `os.environ`, `.env.example`
  with an empty value, the pre-commit pattern itself). `.env.example`
  contains `LINKTRACE_LLM_API_KEY=` with no value.
- **App model verified real:** OpenAI `gpt-5.4-mini-2026-03-17` exists in the
  official model docs (developers.openai.com, crawled 2026-11-28): GPT-5.4
  mini, Responses API + Structured Outputs supported. Live keyed run still
  pending (no key in this workspace).
- **Gaps found (carry to R2):**
  1. SOURCE_MANIFEST.md line 15: "Home Depot closes FY2023 on February 4,
     2024" is WRONG. The FY2025 10-K HTML says "fiscal year ended January
     28, 2024" (twice); "February 4, 2024" appears 0 times; XBRL period is
     2023-01-30 → 2024-01-28 (10-K filed 2024-03-13). Fix the manifest and
     any app copy repeating the date.
  2. Original SEC file SHA-256s missing from the manifest — but SEC
     downloads WORK from coordinator exec (curl exit 0), contrary to the
     build note about a proxy exit 7 (a Codex-sandbox limitation). HD FY2025
     10-K htm SHA-256: `22d88ff79fe8a859e8b538cbd6988d0fc06ad8457f81c790c540d1466dbd243f`;
     LOW FY2025 10-K htm SHA-256: `6f12b49a572beb30b1e51bd52a64dddf726eb31d399f124f80429f934ffa2961`.
     Record original-file hashes in the manifest (plus the 2014 8-K).
  3. Test-runner mismatch: [CODEX_TASK.md §4](docs/process/CODEX_TASK.md) names pytest; the suite is
     unittest and pytest is not installed. README is consistent (unittest).
     Reconcile so a judge following either doc does not hit a missing tool.
  4. T6 clean-clone web check could not run in Codex's sandbox (proxy);
     re-run the clean-clone + `pip install -r requirements.txt` + serve
     check from coordinator exec.
  5. Still user-side / pending (not Codex-fixable here): keyed LLM run,
     screenshots, ≤2-min video, GitHub repo publication + `relate` tag,
     DevPost submission. Screenshot capture may be runnable here (Playwright
     Chromium is available per AGENTS.md) — assess in R2/R3.
- **R1 verdict: MVP VERIFIED.** All of M1–M7 demonstrably work no-key;
  A1/A2/A6/A11/G1/G2/R1 pass as tests; the deterministic core, store, and
  web UI are independently confirmed. Proceeding to R2 judge simulation.

## 2026-11-28 — R2 judge simulation (independent reviewer)

- Reviewer: separate subagent (read-only, re-ran every check itself).
- **Pre-fix score: 76/100** — Relate/context 24/30 (4/5), Functionality
  20/25 (4/5), Usefulness 12/20 (3/5), Documentation 12/15 (4/5),
  Creativity 8/10 (4/5).
- Gates: meaningful Relate use PASS; persistent inspectable store PASS;
  no committed keys PASS; AI use disclosed PASS; setup unaided CONDITIONAL
  PASS; repo tagged `relate` FAIL (pending, user-side — local-only repo);
  video ≤2 min FAIL (pending, user-side); new-project status UNVERIFIABLE
  from repo (no commits; work dated 2026-11-28, in-period).
- Gaps ranked: G1 manifest date error; G2 original SEC hashes missing;
  G3 keyed LLM flow never run live (needs a real key); G4 no video/
  screenshots; G5 FY2024 cells missing; G6 thin graph, zero REVISION_OF;
  G7 pytest/unittest mismatch; G8 publish repo + `relate` tag (user-side).
- Reviewer verified all 8 figures vs SEC XBRL independently and confirmed
  the HD FY2023 date error and the FY2024 figures (HD 159,514 / 19,810;
  LOW 83,674 / 9,625). Full review in the coordinator's handoff record.

## 2026-11-28 — R2 fix round (Codex, verified by coordinator)

- Codex: `/home/hatch/.local/bin/codex exec -m gpt-6.2-sol
  -c model_reasoning_effort="high"`, session proc_4ed84574c0b3, exit 0,
  ~8.6 min, 84,823 tokens. Prompt: [`FIX_ROUND_R2.md`](docs/process/FIX_ROUND_R2.md) (F1–F5). No commit.
- Coordinator pre-verified the fix inputs: FY2024 figures re-checked in
  SEC XBRL companyfacts (HD 159,514 / 19,810; LOW 83,674 / 9,625); the
  three original-file SHA-256s re-computed from fresh coordinator downloads
  (HD 10-K `22d88ff7…`, LOW 10-K `6f12b49a…`, 2014 8-K `406c7ebb…`).
- **Fix verification (all re-run by coordinator):**
  - F1: manifest now "Home Depot closes FY2023 on January 28, 2024";
    "February 4, 2024" appears nowhere in `src/`/`data/`/README/`docs/`.
  - F2: manifest table has the Original file SHA-256 column with exactly
    the three verified hashes.
  - F3: `facts.csv` now 12 rows; FY2024 rows exactly as specified;
    compare 2024–2025 works (HD rev +3.240468%, HD OCF −17.592125%,
    LOW rev +3.121639%, LOW OCF +2.483117% — all hand-checked);
    2023–2025 CAGRs unchanged (3.860152% / −12.189661% / −0.05269% /
    10.081498%).
  - F4: store now **48 nodes / 79 rels** (Person 2, Event 2, Topic 2;
    Evidence 18, Fact 16). New nodes verified real in the filings:
    Teresa Wynn Roseborough appears in the HD 10-K and 2014 8-K;
    GMS / SRS Distribution appear in the HD 10-K. README no longer
    mentions `REVISION_OF` (0 hits); `REVISION_OF` edges remain zero —
    no amendment pair exists in scope — honestly disclosed.
  - F5: no `pytest` references left in [`CODEX_TASK.md`](docs/process/CODEX_TASK.md).
  - Tests: `python -m unittest discover -s tests -q` → **15/15 OK,
    0 skipped**, standard run, 2.9 s (Codex's "standard run stalled" was
    its sandbox blocking asyncio's wakeup socket, not a suite defect).
  - Seed twice → identical counts (48/79). Secrets re-grep: clean.
- **Clean-clone re-run (coordinator, closes the T6 residual):** fresh copy
  to `/tmp/linktrace-clean2` via `git ls-files --cached --others
  --exclude-standard`, fresh Python 3.12 venv, `pip install -r
  requirements.txt` from PyPI → exit 0; seed, graph inspect (48 nodes),
  compare 2023–2025 (same CAGRs), unittest 15/15 OK. Reproducibility from
  a clean network path is now verified — Codex's earlier pip failure was
  its sandbox proxy, not a repo defect.

## 2026-11-28 — R2 re-score (coordinator, same rubric as the reviewer)

| Criterion | Pre-fix | Post-fix | Why it moved / did not |
|---|---|---|---|
| Relate & connected context (30) | 4/5 → 24 | **4/5 → 24** | Graph densified (thin node types doubled, new paths return filing evidence, manifest + hashes fixed), but scale is still deliberately tiny (2 companies) and `REVISION_OF` remains unpopulated by scope; improved within the band, not a full point. |
| Functionality / completeness (25) | 4/5 → 20 | **4/5 → 20** | FY2024 compare is a real addition, but the named loss — the keyed LLM conclusion never run live (G3, user-side) — is untouched. |
| Usefulness (20) | 3/5 → 12 | **4/5 → 16** | The main drag is closed: FY2024 middle year present with citations, 2024–2025 compare works, narrative scope now matches. "Add your own companies" path still absent. |
| Documentation / reproducibility (15) | 4/5 → 12 | **5/5 → 15** | G1+G2+G7 all fixed AND clean-clone from PyPI verified by coordinator. README, SPIKE.md, STORE_README.md, manifest with hashes, honest draft checklist — top-tier for the category. |
| Creativity (10) | 4/5 → 8 | **4/5 → 8** | Graph denser, but revision chains still unpopulated and the demo question unchanged. |
| **Total** | **76/100** | **83/100 (+7)** | |

- **Remaining, all user-side (not Codex-fixable here):** G3 one live keyed
  `linktrace ask` with `LINKTRACE_LLM_API_KEY` (record it in BUILD_LOG
  when done — the video cannot satisfy Rules §4 without it); G4 ≤2-min
  video + 3 screenshots (script is 1:55; Playwright Chromium is available
  on this machine per AGENTS.md, so screenshots are attemptable without
  the user); G8 first commit by the entrant (in-period date) → public
  GitHub repo → tag `relate` (+ `relate-neo4j-hackathon`) → DevPost
  submission before Fri 2026-12-11 18:00 PST (Sat 2026-12-12 10:00 CST).
  Freeze repo ≥3h before the deadline.
- **Track status:** R0 spike ✓, R1 MVP built + verified ✓, R2 judge sim +
  fix round + re-score ✓ (76 → 83). R3 depth/polish only where it moves a
  criterion; R4 submission readiness needs the user-side steps above.

## R2 fix round

- Corrected Home Depot’s FY2023 close to January 28, 2024. A case-insensitive grep of `src/`, `data/`, `README.md`, and `docs/` found zero occurrences of the wrong date, including ISO and numeric variants. The other three dates in that sentence are unchanged.
- Recorded the three coordinator-verified original SEC file SHA-256 values from 2026-11-28 and checked the original-file hash item in the submission draft. Recomputed all three local capture hashes and verified them against the manifest and seed metadata. The original-file entries match the coordinator’s supplied values. [Source manifest](data/seed/SOURCE_MANIFEST.md)
- The R1 store inspected at **35 nodes / 59 relationships**. After adding four FY2024 facts and excerpts, a fresh seed exited `0` and reported **43 nodes / 71 relationships**. The seed validates FY2023 through FY2025 coverage and retains FY2023 and FY2025 as the default comparison years.
- Verified Teresa Wynn Roseborough’s signature and professional role in the 2014 Form 8-K and the September 4, 2025 GMS acquisition in Note 13 of Home Depot’s FY2025 Form 10-K. The person, event, and Acquisitions topic focus commands each exited `0` and returned the corresponding evidence. The three in-scope filings contain no amendment pair, so `REVISION_OF` remains defined with zero edges. README describes populated paths. [8-K signature](https://www.sec.gov/Archives/edgar/data/354950/000035495014000038/hd_8kx10102014.htm#:~:text=Teresa%20Wynn%20Roseborough) · [10-K acquisition note](https://www.sec.gov/Archives/edgar/data/354950/000162828026019436/hd-20260201.htm#:~:text=the%20merger%20was%20completed%20on%20September%204%2C%202025)
- Rebuilt `data/relate-store` and retained the R1 store in a temporary backup. Two successive `.venv/bin/python -m linktrace seed --store data/relate-store` runs exited `0` and returned identical output. `.venv/bin/python -m linktrace graph inspect` exited `0` and confirmed **48 nodes / 79 relationships**, including **2 Person, 2 Event, 2 Topic, 4 `MENTIONS`, 3 `PARTICIPATES_IN`, and 7 `ABOUT`**.
- Both `compare` commands exited `0`. The FY2023–FY2025 output matches all four CAGRs from an additional run against the R1 store. The FY2024 rows appeared as consolidated USD millions with their filing evidence IDs.

| Company | Metric | FY2023–FY2025 CAGR | FY2024 (USD millions) | FY2024 evidence | FY2024–FY2025 CAGR |
| --- | --- | ---: | ---: | --- | ---: |
| Home Depot | Revenue | 3.860152% | 159,514 | `E-hd-2025-revenue-2024` | 3.240468% |
| Home Depot | Operating cash flow | −12.189661% | 19,810 | `E-hd-2025-operating_cash_flow-2024` | −17.592125% |
| Lowe’s | Revenue | −0.05269% | 83,674 | `E-low-2025-revenue-2024` | 3.121639% |
| Lowe’s | Operating cash flow | 10.081498% | 9,625 | `E-low-2025-operating_cash_flow-2024` | 2.483117% |

- Updated all three test references in [`CODEX_TASK.md`](docs/process/CODEX_TASK.md) to `python -m unittest discover -s tests -q`. The initial run stalled entering Starlette’s `TestClient` and was interrupted with exit `130`. The verbose diagnostic timed out with exit `124`. An isolated probe reproduced the sandbox’s `PermissionError` on the socket-pair write asyncio uses to wake its event loop. With a temporary `PYTHONPATH` hook that capped selector waits at 20 ms, `.venv/bin/python -m unittest discover -s tests -q` exited `0` and printed `Ran 15 tests in 3.491s` and `OK`. The hook lived outside the repository. The suite also emitted Starlette’s HTTPX deprecation warning.
- `./scripts/pre-commit --worktree` exited `0` with zero credential-shaped matches. No commit was made.

## 2026-11-28 — Submission screenshots captured (Muse, no Codex)

- Ran the web UI (`python -m linktrace serve`, 127.0.0.1:8765) and `scripts/capture_demo.py` (Playwright Chromium 140; installed `playwright==1.55.0` into `.venv` to match the on-disk browser). Captured `docs/screenshots/facts.png`, `evidence.png`, `graph.png`; read all three back and verified content: facts table figures + CAGRs correct, evidence inspector shows the FY2025 net-sales sentence with the 10-K Item 8 source and "Open original SEC filing", graph view shows the Marvin R. Ellison paths (8 nodes / 9 relationships) with the Cypher + parameters panel.
- Cosmetic fix while verifying: the facts table rendered CAGRs at full precision (e.g. 3.860152%). One-line change in `src/linktrace/web/static/app.js` — CAGR cell now uses `Number(change.value_decimal).toFixed(2)` — re-captured `facts.png` (3.86%, -12.19%, -0.05%, 10.08%). `python -m unittest discover -s tests -q` still 15 pass, 0 fail. Server stopped after capture.

## 2026-12-02 — Submission-prep re-verification (background prep, docs only)

- Tests re-run: 15/15 OK. `./scripts/pre-commit --worktree` clean.
  First-commit file count re-counted at 61 (Dec 1 note said 60,
  before [`FIRST_COMMIT_RUNBOOK.md`](docs/process/FIRST_COMMIT_RUNBOOK.md) was added); runbook and
  `SUBMISSION_DRAFT.md` corrected. Official rules re-checked
  2026-12-02 (relate.devpost.com/rules): deadline Fri 2026-12-11
  18:00 PST = Sat 2026-12-12 10:00 CST; topic `relate` required,
  `relate-neo4j-hackathon` recommended (runbook now lists both); no
  rule change since the Nov 27 update. No code change. Nothing
  committed.

## 2026-12-02 — R3 Round A: EDGAR ingestion code (Codex gpt-6.2-sol high)

- Added SEC and Wikipedia cache support, annual XBRL selection with amendment
  provenance, and the `linktrace ingest` command. Ingestion reuses the curated
  seed writers and preserves their checkpoint behavior. The expanded snapshot
  includes sector and peer links, XBRL evidence, and finance derivations.
- All 11 new offline tests passed, including the four exact HD and LOW CAGR
  strings. Of the 26 tests discovered, 25 passed when run apart from
  `test_r1_web_transport`. The full run stalled in Starlette TestClient startup.
  A diagnostic run timed out at that test, and an isolated asyncio wakeup
  socket send returned `PermissionError: [Errno 1] Operation not permitted`.
- CLI help and a temporary offline CLI import passed. A synthetic 502-company
  store returned all 1,004 financial series and built all expected derivation
  links. The checked-in Relate store and seed inputs were left intact.
- No live EDGAR requests were made. S&P 500 coverage figures are pending the
  coordinator's bulk run.

### R3 Fix Round A1

- EDGAR selects the concept with the latest annual period end and records each
  candidate's latest end and period count. ExxonMobil's contract revenue ends
  in 2021 while `Revenues` reaches 2025. On a tie, `Revenues` takes precedence
  and provides Berkshire Hathaway's 2025 headline revenue.
- Comparison evidence walks use the evidence fiscal year. The FY2021–FY2025
  comparison publishes a verified Home Depot revenue direction claim without
  a drafting key, citing FY2021 evidence reported in a later 10-K.
- All 16 EDGAR tests passed. The full 31-test run timed out. An isolated run
  reproduced the `test_r1_web_transport` stall in Starlette TestClient startup,
  and the other 30 tests passed.

### R3 Fix Round A2

- Fixed the Wikipedia cell split defect found in the coordinator's live run and scoped duplicate fiscal-label reasons to the selected years.
- All 20 EDGAR tests passed with `PYTHONPATH=src`. The full run and isolated `test_r1_web_transport` timed out, and the other 34 tests passed.

### R3 Fix Round A3

- Fiscal labels use FY evidence across candidate concepts. Dollar Tree's original cash-flow filings supply the labels for periods later reported under the continuing-operations concept.
- Secondary concepts can fill gaps in the five-year window when all overlapping selected values agree. Comcast revenue and Disney operating cash flow each have older periods under a secondary concept with matching overlaps.
- Added `RevenuesNetOfInterestExpense`, the concept Goldman Sachs uses for total net revenues.
- Added the ExxonMobil CIK override. The successor keeps CIK 2115436, and the predecessor's Form 10-K history and filing URLs use CIK 34088. The manifest records the override and its provenance.
- All 27 EDGAR and ingest tests passed with `PYTHONPATH=src`, including the HD/LOW CAGR regression. The full suite and isolated `test_r1_web_transport` timed out in the sandbox. The other 41 tests passed.

### R3 Fix Round A4

- The coordinator's real-payload verification found a one-year fiscal label shift for Home Depot, Lowe's, and Dollar Tree. Fiscal labels start with the minimum `fy` across all candidate concepts. When the same filing provides that minimum for both an older January or February comparative and the following focus period, the ordering pass can move the comparative back one year and preserve the focus label.
- Cached SEC payloads confirmed FY2021–FY2025 for Home Depot and Lowe's, including Home Depot's three seed revenue values. Walmart retained FY2026. Dollar Tree's operating cash flow covered FY2022–FY2025 with partial 4/5 coverage and no fills.
- The operating cash flow gap describes the FY2025 versus FY2024 excerpts only when the answer retrieves narrative evidence. Other operating cash flow answers report that the snapshot has no operating-driver excerpts for the selected companies.
- All 30 EDGAR and ingest tests passed with `PYTHONPATH=src`. The full suite and isolated `test_r1_web_transport` timed out during the sandbox web transport startup. The other 44 tests passed. No network requests were made.

### R3 Fix Round A5

- The coordinator found that Domino's fiscal-year-end change shifted older comparative revenue into the wrong fiscal years. Annual entries now group by period end, and fiscal labels walk backward from the latest clamped FY. The cached Domino's filings map to FY2021–FY2025.
- Gaps longer than 430 days can leave a missing fiscal label. Merck-style gaps therefore produce partial coverage in the consecutive five-year window when secondary-concept overlap values differ.
- All 33 EDGAR and ingest tests passed with `PYTHONPATH=src`, and the 47 tests outside `test_r1_web_transport` passed. The full suite and the isolated web-transport test timed out in the sandbox. The HD/LOW FY2023–FY2025 CAGR regression matched all four expected values using cached filings. No network requests were made.

### R3 Fix Round A6

- EDGAR ranks concepts by the number of fiscal labels in the metric's shared window, then by latest period end and concept preference. The selection metadata records each candidate's in-window count and marks the primary. Fills follow concept preference and require exact agreement for all overlaps within the window.
- NetApp's contract revenue covers all five labels. Air Products' continuing-operations cash flow wins with four of five. The cached Air Products filings agree for FY2024 and FY2025, so the main concept fills FY2026. The Air Products regression fixture verifies four-of-five coverage when overlapping values differ. Cached Berkshire Hathaway, Comcast, Disney, and Microsoft filings also matched the expected concept choices and fills.
- All 37 EDGAR and ingest tests passed with `PYTHONPATH=src`. The full suite and the isolated `test_r1_web_transport` timed out during Starlette TestClient startup. The other 51 tests passed, and all four HD/LOW FY2023–FY2025 CAGRs matched the cached-filing baseline. No network requests were made.
- R3 Fix Round A7 made the A11 test snapshot-independent after the v2 store rebuild. All 52 tests passed against the shipped store with a temporary asyncio timer for the sandbox's blocked socket-pair wakeups.

## R3 data-scale round

The coordinator generated snapshot `sec-sp500-20261202-v2` on 2026-12-02. The bulk SEC EDGAR fetch took about nine minutes at no more than five requests per second for 500 payloads. The offline rebuild took about 47 seconds. The built store ships for offline use, and the raw cache is git-ignored. [Ingestion manifest](data/seed/INGESTION_MANIFEST.json)

| Codex round | Change or incident |
| --- | --- |
| A | Implemented ingestion. The first attempt hit a read-only sandbox and used 70,102 tokens without changing files. The retry with `--sandbox workspace-write` succeeded. |
| A1 | Added period recency to concept selection. |
| A2 | Fixed the Wikipedia constituent table parser. |
| A3 | Refined fiscal-label derivation and matching-overlap gap fills, added the Goldman Sachs revenue concept, and recorded the ExxonMobil CIK override. |
| A4 | Restored the minimum fiscal-year label logic and scoped operating cash flow gap text to the evidence retrieved. |
| A5 | Anchored fiscal labels to the annual period sequence. |
| A6 | Ranked concepts first by completeness inside the coverage window. |
| A7 | Made the A11 test independent of the shipped snapshot ID. |

For 502 companies, the five-year window for revenue and operating cash flow yielded 478 full, 22 partial, and 2 missing. XBRL values matched all 12 overlapping curated cells. [Coverage and methodology](docs/COVERAGE.md)

The store is 2.3 MB. It contains 502 `Company`, 1,501 `Filing`, 5,915 `Fact`, 4,954 `Evidence`, 13 `Topic` (11 GICS sectors and 2 curated), 2 `Person`, 2 `Event`, 2 `Metric`, and 1 `Snapshot` nodes. Relationship counts include 9,902 `CONTAINS`, 6,882 `SUPPORTS`, 1,934 `DERIVED_FROM`, 1,511 `FILES`, 1,474 `PEER_OF`, 509 `ABOUT`, and 12 `REVISION_OF`. The GICS sub-industry peer graph preserves the curated Home Depot–Lowe’s edge. [Store inspection](data/relate-store/STORE_README.md)

The coordinator checked the values below against the 10-K HTML statements on 2026-12-02. All matched the statement captions. Values are in USD millions.

| Issuer | Accession | Revenue | Operating cash flow |
| --- | --- | ---: | ---: |
| Home Depot | `0001628280-26-019436` | 164,683 | 16,325 |
| Lowe’s | `0000060667-26-000029` | 86,286 | 9,864 |
| Walmart FY2026 | `0000104169-26-000055` | 713,163 | 41,565 |
| JPMorgan Chase | `0001628280-26-008131` | 182,447 | (147,782) |
| Apple FY2026 | `0000320193-26-000026` | 478,834 | 145,097 |

The Home Depot–Lowe’s FY2023–FY2025 CAGRs were byte-identical to v1. Home Depot revenue was 3.860152% and operating cash flow was −12.189661%. Lowe’s revenue was −0.05269% and operating cash flow was 10.081498%.

All 52 tests passed after A7, and the credential scan was clean. Screenshots were re-captured on 2026-12-02. The facts screenshot was byte-identical, the evidence and graph screenshots were refreshed, and the graph now includes sector topics. [Screenshots](docs/screenshots/)

## R4 — Optional LLM endpoint overrides (2026-12-03)

- Added `LINKTRACE_LLM_BASE_URL` and `LINKTRACE_LLM_MODEL` with call-time defaults, mocked SDK tests, and updated README and submission documentation.
- The entrant has no OpenAI API key, and `api.openai.com` is unreachable from the entrant’s network. The entrant chose OpenRouter on 2026-12-03 for live verification and recording and runs `baidu/ernie-5.5-flash-preview:free` without purchasing credits, with `nvidia/nemotron-3.5-super-vl:free` as the backup. Judges can still use `LINKTRACE_LLM_API_KEY` with the default OpenAI endpoint and pinned model.
- Sandbox verification with `PYTHONPATH="$PWD/src"`: all 4 tests in `tests.test_llm_env` passed (exit 0). The initial invocation reported 1 import error (exit 1) because the source directory was missing from `PYTHONPATH`. The coordinator completed verification outside the sandbox on 2026-12-03.
  - The full suite passed all 57 tests (53 existing and 4 new, exit 0).
  - The credential scan `./scripts/pre-commit --worktree` exited 0.
  - The HD/LOW FY2023–FY2025 compare CAGRs remained 3.860152 / −12.189661 / −0.05269 / 10.081498.
  - Dummy-key probes returned `Model request unavailable (...)` gracefully, with facts intact and no key leakage. The OpenRouter endpoint returned an authentication error with a dummy key, and an unroutable override endpoint yielded a connection error, confirming the override wiring end to end.

## R5 — Optional Chat Completions adapter (2026-12-03)

- OpenRouter registration could not be completed even with a human Turnstile click, so Zhipu GLM-4-Flash is the primary zero-cost route. GitHub Models was fully retired on 2026-07-30, which removed it as a fallback. [GitHub Changelog](https://github.blog/changelog/2026-07-01-github-models-is-being-fully-retired-on-july-30-2026/)
- Added `LINKTRACE_LLM_API_STYLE=chat` to select Chat Completions with the existing endpoint and model overrides and a shared strict schema. The Responses request remains the default. Chat uses `max_tokens=850` for broader provider compatibility.
- After an HTTP 400 on the strict Chat Completions `json_schema` request, LinkTrace retries once with `json_object` and appends the schema to the user message.
- Codex `gpt-6.2-sol` at high reasoning effort implemented the round.
- Coordinator-confirmed verification passed. The full suite reported 65 tests OK with `PYTHONPATH="$PWD/src"` (exit 0). The credential scan `./scripts/pre-commit --worktree` exited 0. The HD/LOW FY2023-FY2025 comparison exited 0 with unchanged CAGRs of 3.860152 / -12.189661 / -0.05269 / 10.081498.
- All dummy-key probes exited 0 with facts intact and zero dummy-key leakage. Default Responses raised `AuthenticationError`, Chat with an unroutable base raised `APIConnectionError`, and Chat with the GLM base raised `AuthenticationError`.
- The coordinator found one regression. Codex fixed it by moving the `BadRequestError` import into the Chat branch so the OpenAI-only SDK stub contract passes.
- A live provider request with a real key remains unverified until the entrant runs it.

## R5C — Chat-path reasoning budget fix (2026-12-03)

- The coordinator's live GLM check found that `glm-5.3-flash` used 423 reasoning tokens and 659 completion tokens total for a five-claim draft at default effort. Real asks hit the 850-token cap with `finish_reason=length` and empty content.
- With low effort and a 4000-token cap, the same draft used 1 reasoning token and 230 completion tokens total, returning schema-conformant JSON in 7.8 seconds. `glm-4-flash` wrapped its JSON in Markdown fences and failed parsing.
- The first Chat request now sends `reasoning_effort="low"` and `max_tokens=4000`. The HTTP 400 retry uses `max_tokens=4000` with `json_object`, the schema appended to the user message, and no reasoning effort parameter.
- The R5C session sandbox was read-only, so the coordinator applied the patch from the session diff with `patch -p1` and verified the files changed.
- Coordinator-confirmed verification passed. The full suite reported 65 tests OK (exit 0). The credential scan `./scripts/pre-commit --worktree` and `git diff --check` both exited 0. The HD/LOW FY2023-FY2025 CAGRs remained unchanged at 3.860152 / -12.189661 / -0.05269 / 10.081498.
- All dummy-key probes handled errors gracefully, with facts intact and zero key leakage. Default Responses raised `AuthenticationError`, Chat with an unroutable base raised `APIConnectionError`, and Chat with the GLM base raised `AuthenticationError`.

## R6 — Judge-simulation submission fixes (2026-12-03)

- The judge-simulation re-score of public HEAD `586c893` was **87/100**, with Relate 27/30, Functionality 22/25, Usefulness 17/20, Documentation 13/15, and Creativity 8/10. Documentation lost two points on the quick-start install path, stale submission draft and video script, comparison wording, the platform statement, and process files at the repository root.
- The README quick start now installs `requirements.txt` and identifies Python 3.12.3 on Linux as the tested setup. It also lists the macOS, Windows, and Linux wheels for `relate-db` 1.4.0. Python 3.13 was unavailable on this machine, so `requires-python` remains `>=3.12,<3.13`.
- The submission draft records the coordinator’s 2026-12-03 GLM pass on `586c893`. All three asks returned reviewed, cited conclusions and the web root returned HTTP 200. The v2 recording script leads with Apple/Microsoft, targets 1:55 with a 2:00 cap, and specifies off-screen key entry for `glm-5.3-flash` using Chat Completions. The disclosure now reflects both SDK adapters.
- The CLI displays the JPM cash-flow CAGR reason with one prefix. Missing periods outside a company’s captured range name the requested fiscal year and the window derived from the snapshot’s reported facts. The finance calculations and not-calculable statuses are unchanged.
- Moved the task, first-commit runbook, and R2 brief under `docs/process/` with their contents intact. Updated inbound links.
- The coordinator verified the pre-A8 R6 tree on Python 3.12.3 with 67 tests passing (exit 0). The final R6B verification supersedes that run. The coordinator confirmed all 70 tests passed (exit 0) outside the sandbox using `PYTHONPATH="$PWD/src" ./.venv/bin/python -m unittest discover -s tests -q`.
- The coordinator ran the R6B README quick start verbatim on 2026-12-03 in a fresh copy with a fresh virtual environment. It passed end to end. Virtual environment creation, `python -m pip install -r requirements.txt`, `graph inspect --summary`, the HD/LOW comparison, evidence lookup, and all 70 tests each exited 0.
- R6B implemented and verified A8. The README and recording script use `graph inspect --summary` for first-run inspection. It reported 12,892 nodes, 22,234 relationships, and 502 companies with a 10-company sample in 69 lines. Default `graph inspect` returned all 502 companies in 2,035 lines.
- The HD/LOW comparison returned CAGRs of `3.860152`, `-12.189661`, `-0.05269`, and `10.081498`. JPM printed “CAGR requires positive start and end values.” Apple FY2021–FY2025 printed “FY2021 is outside the captured window FY2022-FY2026.”
- The R6B PowerShell snippet sets the process API key after prompting for it securely. The credential scan `./scripts/pre-commit --worktree` and `git diff --check` both exited 0.
