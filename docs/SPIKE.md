# T0 Spike Report — Relate v1.4.0 (Day 1)

Date: 2026-11-28 (spike run ~17:25 CST). Only real commands and results are
recorded here. Do not add a result that was not run.

## Verdict: GO — Python + directory store

Relate works end-to-end in this VM: CLI + Python library, directory store,
Cypher, vector index + top-k search, close → reopen round-trip identical,
CLI read-only inspection of a Python-written store. No feature work was
blocked by Relate. **Pin: `relate-db==1.4.0`, CLI Relate v1.4.0.**

## Environment

- VM: Linux amd64, Python 3.12.3, pip 24.0, Node v24.22.1, git 2.43.0.
  No Rust/cargo — the Rust library path is not available here; Python is the
  only viable library path in this VM.
- Codex (for the build): `/home/hatch/.local/bin/codex`, codex-cli 0.172.0,
  `codex login status` = "Logged in using ChatGPT". Model for the build:
  `-m gpt-6.2-sol -c model_reasoning_effort="high"`. NEVER use
  `/opt/hatch-image/bin/codex` (0.164.0-alpha.9 — its model catalog has no
  gpt-6.2 models).

## Install (verified)

```bash
# CLI — official installer, verifies release signature + SHA-256 before installing
curl -sSfL https://relatedb.ai/install.sh | bash
# → "Installing relate v1.4.0 (linux/amd64) to /home/hatch/.local/bin"
# → "Good \"relate-release\" signature ... ED25519 key SHA256:BfnIA0YD0h+ldihdq8V1k/xFY91lm8mRCuVS21+3kzA"
# → "relate-linux-amd64: OK" / "Installed relate v1.4.0 at /home/hatch/.local/bin/relate"

relate --version
# → Relate v1.4.0 / License: Apache 2.0 (binary)

# Python library
python3 -m venv /tmp/spike-relate-venv
/tmp/spike-relate-venv/bin/pip install relate-db
/tmp/spike-relate-venv/bin/python -c "import relate; print(relate.__version__)"
# → 1.4.0

# Agent skill (for Codex)
relate skill install --agent codex
# → installed relate skill into /home/hatch/.codex/skills/relate
```

Sources: https://relatedb.ai/docs/get-started/install (crawled 2026-11-28),
https://github.com/relatedb/relate. Release at spike time: **v1.4.0**.

## Spike script

`/tmp/spike-relate/spike.py` (kept outside the repo; the repo spike report is
this file). It writes Company/Filing/Fact/Evidence nodes + FILES/CONTAINS/
PEER_OF relationships + a 4-dim embedding on Evidence, creates a vector
index, runs traversal + vector queries, closes, reopens, re-runs.

## Results (all 10 checks PASSED, 125 ms)

| # | Check | Result |
|---|-------|--------|
| S1 | Nodes written (directory store) | `{'Company': 2, 'Evidence': 2, 'Fact': 2, 'Filing': 2}` |
| S1 | Relationships written | `{'CONTAINS': 4, 'FILES': 2, 'PEER_OF': 1}` |
| S2 | `db.index.vector.queryNodes` top-2 | `[('E-A-1', 0.9969), ('E-B-1', 0.5552)]` — correct nearest first |
| S2 | Brute-force `vector.similarity.cosine` | `[('E-A-1', 0.9969)]` — agrees with the index |
| S3 | Traversal `Company-[FILES]->Filing-[CONTAINS]->Fact` (both companies) | `[('COMP-A', 'FIL-A-2025', 'revenue', '121'), ('COMP-B', 'FIL-B-2025', 'revenue', '90')]` |
| S3 | `PEER_OF` traversal | `['COMP-B']` |
| S4 | Counts identical after reopen | identical |
| S4 | Traversal identical after reopen | identical |
| S4 | Peer identical after reopen | identical |
| S4 | Vector results identical after reopen | identical |

CLI judge-inspection path (same store, read-only, no Python):

```bash
relate --database /tmp/spike-relate/store --read-only --mode envelope \
  "MATCH (c:Company)-[:FILES]->(f:Filing)-[:CONTAINS]->(fact:Fact) \
   RETURN c.company_id AS company, fact.value_decimal AS revenue ORDER BY company"
# → {"columns":["company","revenue"],"rows":[{"company":"COMP-A","revenue":"121"},
#    {"company":"COMP-B","revenue":"90"}]} — exit 0
relate info --database /tmp/spike-relate/store
# → layout: native directory / codec: parquet / format version: 5
# → nodes (at checkpoint): 8 / relationships: 7 / indexes: 1
# → evidence_embeddings: :Evidence(embedding)
```

Store size: 28K for 8 nodes + 7 rels + 1 vector index. Store dir contents:
`.cypherlite.lock`, `.cypherlite.writer`, `.relate`, `manifest.json`, `nodes`,
`relationships`, `wal`.

## API surface (verified in the spike — use exactly this)

```python
import relate
conn = relate.connect("./data/relate-store")   # directory store; ":memory:" or "./x.rl" also work
cur = conn.execute("CREATE (p:Person {name: $name}) RETURN p", {"name": "Ada"})
cur.data()        # list of dict rows; nodes/rels as plain dicts via row.data()
cur.single()      # single row
cur.consume()     # ResultSummary incl. bookmark
conn.close()
```

- Parameters: `$name` with a dict; a missing `$param` fails the statement.
- Vectors: store as a list property (`embedding: [0.9, 0.1, ...]`);
  `vector.similarity.cosine(a, b)` is rebounded to `[0, 1]` (1.0 = same
  direction, 0.5 = orthogonal). `vector(list, dims, FLOAT32)` constructs a
  first-class vector.
- Vector index:
  ```cypher
  CREATE VECTOR INDEX evidence_embeddings
  FOR (e:Evidence) ON (e.embedding)
  OPTIONS {indexConfig: {`vector.dimensions`: 4,
                         `vector.similarity_function`: 'cosine'}};
  CALL db.index.vector.queryNodes('evidence_embeddings', 2, $q)
  YIELD node, score RETURN node.evidence_id AS evidence, score;
  ```
  The index is exact scan (no ANN); results are deterministic.
- Connections are thread-affine (one thread per connection); one writer
  process per database; `read_only=True` opens are unlimited.
- Values are decimal strings in the app layer (never floats) — enforced by
  the app, not by Relate.

## Gotchas / discrepancies (recorded, not assumed away)

1. `~/.local/bin` is NOT on `PATH` in this VM's shell. Every command must
   use the absolute path (`/home/hatch/.local/bin/relate`,
   `/home/hatch/.local/bin/codex`) or `export PATH="$HOME/.local/bin:$PATH"`
   first. The README's install section must say this.
2. The installed skill's `SKILL.md` says the Python package is "pending its
   first tagged PyPI publish; until then use `make install-python` from a
   source checkout" — **stale**: `pip install relate-db` installed 1.4.0
   from PyPI on 2026-11-28 and works. The installed library + its bundled
   docs win over that line.
3. The CLI prints on stderr: `relate collects anonymous usage metrics;
   disable anytime: relate telemetry off`. Not a blocker; mention in README
   that judges can run `relate telemetry off`.
4. Probe warning (non-fatal, Codex side, not Relate): `Code Mode is
   unavailable because failed to spawn code-mode host ... host executable
   was not found.` — seen on Codex probe runs; record if it recurs.
5. `relate agent-context` lists `serve` (HTTP Query API + MCP surfaces) —
   useful for the T5 MCP adapter and the web UI's read path if needed.

## What the spike did NOT verify (remains for the build)

- LLM provider/model choice for the app (judge-supplied key). The spike
  used no LLM. The build must lock ONE provider/model and verify the key
  entry point + no-key degradation (R1).
- Real demo company filings (selection + SOURCE_MANIFEST.md) — build task T1.
- Clean-clone reproducibility (T6) — must be run by the build, not assumed.

## Go / no-go

**GO.** Python 3.12 + `relate-db==1.4.0` + directory store at
`data/relate-store/`. No fallback needed. Proceed to T1.
