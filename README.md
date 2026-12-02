# LinkTrace

LinkTrace compares two listed companies and lets an analyst trace each reported value through **Company → Filing → Fact → Evidence**. Peer, executive, event, and topic paths connect related disclosures. Open a number to see its source row, follow a named person to another filing, and turn a follow-up into a cited Markdown report.

## Quick start

Use Python **3.12** on Linux and run these commands from the repository root. The no-key comparison, graph inspection, evidence, reports, and MCP tools need only the embedded Relate package.

```bash
export PATH="$HOME/.local/bin:$PATH"
python3.12 -m venv .venv
source .venv/bin/activate
export PYTHONPATH="$PWD/src"
python -m pip install 'relate-db==1.4.0'
unset LINKTRACE_LLM_API_KEY

python -m linktrace seed --store data/relate-store
python -m linktrace graph inspect
python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2023 2025
python -m linktrace evidence E-hd-2025-revenue-2025
python -m unittest discover -s tests -q
```

The first results are consolidated USD millions from the original SEC filings. Each clickable value in the web UI resolves to the same evidence the CLI prints.

## Research walkthrough

Run the canonical question, replay its Cypher, open the executive connection, then ask about the second company in the original revenue CAGR ranking. Run in the same activated shell as above.

```bash
export PATH="$HOME/.local/bin:$PATH"
LINKTRACE_DEMO_DIR="$(mktemp -d)"
python -m linktrace ask --json 'Compare Home Depot and Lowe’s on revenue and operating cash flow, FY2023 vs FY2025. Explain the difference using official filings.' > "$LINKTRACE_DEMO_DIR/comparison.json"
python -m linktrace graph replay "$LINKTRACE_DEMO_DIR/comparison.json"
python -m linktrace graph focus person person-marvin-ellison
python -m linktrace ask --json --context "$LINKTRACE_DEMO_DIR/comparison.json" 'For the second one, what changed in operations? Use official filings only.' > "$LINKTRACE_DEMO_DIR/follow-up.json"
python -c 'import json,sys; a=json.load(open(sys.argv[1])); print(a["selected_companies"], a["draft"]["message"])' "$LINKTRACE_DEMO_DIR/follow-up.json"
read -r LINKTRACE_RUN_ID LINKTRACE_SNAPSHOT < <(python -c 'import json,sys; a=json.load(open(sys.argv[1])); print(a["run_id"], a["snapshot_version"])' "$LINKTRACE_DEMO_DIR/follow-up.json")
python -m linktrace report submit --run-id "$LINKTRACE_RUN_ID" --snapshot "$LINKTRACE_SNAPSHOT" > "$LINKTRACE_DEMO_DIR/job.json"
LINKTRACE_JOB_ID="$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$LINKTRACE_DEMO_DIR/job.json")"
python -m linktrace report status "$LINKTRACE_JOB_ID"
python -m linktrace report show "$LINKTRACE_JOB_ID"
```

The follow-up selects Lowe’s and inherits the original companies, ranking, fiscal years, source scope, and snapshot version. SQLite stores reports in `data/relate-store-jobs.sqlite3`. Published Markdown is readable in a separate process. The web UI shows queued, running, completed, failed, and cancelled states. In the CLI, `report submit --queue-only` queues work for `report work` or the web worker.

## Web interface and model

```bash
export PATH="$HOME/.local/bin:$PATH"
python -m pip install -r requirements.txt
python -m linktrace serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). The canonical question is prefilled. Run it, select a value to inspect its filing, then open **Marvin R. Ellison** in the graph. The **Cypher and parameters** panel contains the exact statement and bindings for the visible paths.

**Provider:** OpenAI. **Locked model:** `gpt-5.4-mini-2026-03-17`. **Key entry:** environment variable `LINKTRACE_LLM_API_KEY` in the shell that launches LinkTrace. Set it for the current shell without displaying it, then restart the web process from that shell if it was already running.

```bash
export PATH="$HOME/.local/bin:$PATH"
read -rs -p 'OpenAI key: ' LINKTRACE_LLM_API_KEY
printf '\n'
export LINKTRACE_LLM_API_KEY
python -m linktrace ask 'Compare Home Depot and Lowe’s on revenue and operating cash flow, FY2023 vs FY2025. Explain the difference using official filings.'
```

The Responses API can classify intent and metric requests, and draft by selecting and ordering verified statements. The app resolves companies and periods, computes all values, and checks each statement against its citations before publication. Without a key, drafting reports “needs a key — see README.” The fact table, filing excerpts, graph, and cited report still work. The model identifier and Structured Outputs support are documented by the provider. [Official model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

## Why Relate

The graph encodes who filed a disclosure, which filing contained a fact, which evidence supports it, and which inputs produced a growth calculation. Cypher retrieves those connections as named paths, including Home Depot’s participation in the GMS acquisition and the excerpt that documents it. Relate’s vector index ranks excerpts alongside lexical matching. Only evidence reached by the requested walk enters the app’s ranking or evidence cards. The vectors are local hashed token features.

Relate **v1.4.0** writes a native **directory store** at `data/relate-store/`. This layout persists graph snapshots, relationships, and index metadata, and judges can inspect it directly using the v1.4.0 Relate CLI. Setup of that optional CLI is documented in the verified spike. [Store inspection](data/relate-store/STORE_README.md) · [Relate spike](docs/SPIKE.md)

## Snapshot coverage

| Companies | Fiscal years | Metrics | Captured | Missing |
| --- | --- | --- | --- | --- |
| Home Depot (NYSE: HD), Lowe’s (NYSE: LOW) | FY2023 through FY2025 | Revenue and operating cash flow | 2026-11-28 UTC | 0 of 12 cells |

The consolidated statements in the FY2025 Forms 10-K supply all three periods. Revenue uses reported consolidated net sales. The source commentary explains FY2025 against FY2024, and the answer labels that scope. The older Home Depot 8-K supports the executive connection to Lowe’s. The manifest gives original filing URLs, SHA-256 hashes for originals and local captures, display basis, fiscal cutoffs, and evidence gaps. [Source manifest](data/seed/SOURCE_MANIFEST.md)

For MCP, have a stdio client launch the activated environment’s Python executable with arguments `-m linktrace mcp --store /absolute/path/to/data/relate-store` and `PYTHONPATH` set to the repository’s absolute `src` path. The adapter exposes company resolution, finance, named traversal, scoped search, and evidence inspection.

## License and tools

Apache-2.0. LinkTrace uses Relate, Python, SQLite, FastAPI, Uvicorn, and the OpenAI Python SDK. Codex assisted with development and verification. IRIS informed the design contracts. [License](LICENSE) · [Disclosure](DISCLOSURE.md)

Run `./scripts/pre-commit --worktree` to scan local files and `./scripts/pre-commit --staged` before the entrant’s first commit. The hook reports filenames containing credential-shaped values.
