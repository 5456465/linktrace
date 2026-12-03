# FIX ROUND R2 — LinkTrace judge-simulation fixes

Context: R1 MVP is built and independently verified (15/15 tests pass,
all 8 demo figures verified against SEC EDGAR). An independent judge
simulation scored LinkTrace **76/100** (Relate 24/30, Functionality 20/25,
Usefulness 12/20, Documentation 12/15, Creativity 8/10). Fix the gaps
below, in order. Do NOT redesign the app. Do NOT touch the deterministic
finance logic, the publisher gate, or the no-key paths. Do NOT commit.
Record real results in `BUILD_LOG.md` under "R2 fix round".

Working rules (read files with your file-read tool; NEVER `cat` large files
in exec — a giant exec dump can crash this CLI; keep every exec output
small: quote exit codes and short summaries only, redirect long output to
files and read the head/tail).

## F1 — Manifest fiscal-date error (highest trust leverage)

`data/seed/SOURCE_MANIFEST.md:15` says "Home Depot closes FY2023 on
February 4, 2024". That is WRONG. The HD FY2025 10-K says "fiscal year
ended January 28, 2024"; SEC XBRL confirms the FY2023 period
2023-01-30 → 2024-01-28. Fix the sentence to "January 28, 2024".
Grep `src/`, `data/`, `README.md`, `docs/` for any other occurrence of the
wrong date and fix each one. The other three dates in that sentence are
correct — do not change them.

## F2 — Original SEC file SHA-256s (manifest)

`data/seed/SOURCE_MANIFEST.md` currently says original-file SHA-256 values
are unavailable. They are now available — the coordinator downloaded the
three original files fresh on 2026-11-28 and hashed them. DO NOT re-download
(SEC downloads fail from your sandbox); record exactly these
coordinator-verified hashes and update the sentence that claims
unavailability:

- Home Depot FY2025 Form 10-K (`hd-20260201.htm`):
  `22d88ff79fe8a859e8b538cbd6988d0fc06ad8457f81c790c540d1466dbd243f`
- Lowe's FY2025 Form 10-K (`low-20260130.htm`):
  `6f12b49a572beb30b1e51bd52a64dddf726eb31d399f124f80429f934ffa2961`
- Home Depot 2014 Form 8-K (`hd_8kx10102014.htm`):
  `406c7ebba69a7d6a7e0b050b3afdc6620f7da892cd2ae8f65bee3c4025fee5cd`

Add an "Original file SHA-256" column to the manifest table. Also tick the
matching checkbox in `SUBMISSION_DRAFT.md` (the SHA-256 one only).

## F3 — Add FY2024 cells (4 facts, same two filings)

`data/seed/facts.csv` has 8 rows; add the FY2024 comparative figures from
the SAME two FY2025 10-Ks (coordinator-verified against SEC XBRL
companyfacts, 2026-11-28 — do not change these numbers):

- NYSE:HD, 2024, revenue, 159514, million, USD, consolidated, ok
- NYSE:HD, 2024, operating_cash_flow, 19810, million, USD, consolidated, ok
- NYSE:LOW, 2024, revenue, 83674, million, USD, consolidated, ok
- NYSE:LOW, 2024, operating_cash_flow, 9625, million, USD, consolidated, ok

Periods: HD FY2024 2024-01-29 → 2025-02-02; LOW FY2024 2024-02-03 →
2025-01-31. Add matching FY2024 excerpts to
`data/seed/excerpts/hd-2025.json` / `low-2025.json` (same style as the
existing rows, sourced from the comparative statements of the same 10-Ks).
Re-run `seed` (store counts will change from 35 nodes / 59 rels — record
the new counts), update the README "Snapshot coverage" table to 12 cells
("0 of 12 cells"), and update the manifest coverage section (FY2024 now
populated; the narrative-scope note stays honest about what the excerpts
do and do not explain). CAGRs use FY2023/FY2025 endpoints and must not
change. Re-run the full test suite.

## F4 — Densify the thin graph (do not invent anything)

`graph inspect` shows Person 1, Event 1, Topic 1, and ZERO `REVISION_OF`
edges, although the design sells revision chains. Using ONLY the filings
already in scope (the two FY2025 10-Ks + the HD 2014 8-K), add at least one
more Person, one more Event, and one more Topic with real
`MENTIONS` / `PARTICIPATES_IN` / `ABOUT` edges (e.g. acquisition events
named in the HD 10-K defined terms — verify each one in the filing text
before adding it; never invent a person or event). For revisions: seed a
genuine revision pair ONLY if a real amended filing exists in scope;
otherwise remove revision-chain claims from README prominence (keep the
`REVISION_OF` type defined in the model, but do not present it as a
populated feature) and say so in BUILD_LOG.md.

## F5 — Test-runner mismatch (one-line fix)

`CODEX_TASK.md` names pytest in three places (requirements line and the
test commands); the suite is unittest and pytest is not installed. Change
all three to `python -m unittest discover -s tests -q` (the command README
documents). Do not add pytest.

## Verify (record real output in BUILD_LOG.md)

```bash
cd ~/workspace/hackathons/neo4j-relate
export PATH="$PWD/.venv/bin:$HOME/.local/bin:$PATH" PYTHONPATH="$PWD/src"
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python -m linktrace seed --store data/relate-store
.venv/bin/python -m linktrace graph inspect
.venv/bin/python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2023 2025
.venv/bin/python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2024 2025
```

Acceptance: all tests pass; seed twice → identical counts; compare 2023–2025
CAGRs unchanged (HD revenue 3.860152%, HD OCF −12.189661%, LOW revenue
−0.05269%, LOW OCF 10.081498%); the FY2024 rows are present and cited;
the manifest date and hashes are correct; no secrets introduced
(grep before finishing). If any check fails, fix it and re-run — do not
report a pass you did not run.
