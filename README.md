# LinkTrace

LinkTrace compares companies across a 502-constituent S&P 500 snapshot and lets an analyst trace each reported value through **Company → Filing → Fact → Evidence**. Peer, executive, event, and topic paths connect related disclosures. The Home Depot and Lowe’s walkthrough shows how to open a financial statement row, follow a named person to another filing, and turn a follow-up into a cited Markdown report.

## Quick start

The commands below were tested with **Python 3.12.3 on Linux**. The `relate-db` 1.4.0 package ships macOS, Windows, and Linux wheels. Run these commands from the repository root. The Relate store ships built. After installing the dependencies, comparison, graph inspection, evidence, reports, and MCP tools work offline without an API key.

```bash
export PATH="$HOME/.local/bin:$PATH"
python3.12 -m venv .venv
source .venv/bin/activate
export PYTHONPATH="$PWD/src"
python -m pip install -r requirements.txt
unset LINKTRACE_LLM_API_KEY

python -m linktrace graph inspect --summary
python -m linktrace compare --companies "Home Depot" "Lowe's" --years 2023 2025
python -m linktrace evidence E-hd-2025-revenue-2025
python -m unittest discover -s tests -q
```

Run `python -m linktrace graph inspect` to list every company. The comparison results are consolidated USD millions from the original SEC filings. Each clickable value in the web UI resolves to the same evidence the CLI prints.

For a comparison using XBRL evidence, run Walmart against Target. Revenue CAGR from FY2022 through FY2025 is 5.939147% for Walmart and −1.343733% for Target.

```bash
python -m linktrace compare --companies Walmart Target --years 2022 2025
```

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

**Default provider:** OpenAI. **Default model:** `gpt-5.4-mini-2026-03-17`. **Key entry:** environment variable `LINKTRACE_LLM_API_KEY` in the shell that launches LinkTrace. Set it for the current shell without displaying it, then restart the web process from that shell if it was already running.

`LINKTRACE_LLM_BASE_URL` and `LINKTRACE_LLM_MODEL` optionally override the endpoint and model and default to `https://api.openai.com/v1` and `gpt-5.4-mini-2026-03-17` when unset or blank. `LINKTRACE_LLM_API_STYLE=chat` selects OpenAI-compatible Chat Completions. `responses` is the default when the setting is unset, blank, or unknown. Judges can leave all three overrides unset and supply their OpenAI key through `LINKTRACE_LLM_API_KEY` to use the default OpenAI Responses API.

If a Chat Completions endpoint rejects the `json_schema` response format with HTTP 400, LinkTrace retries once with `json_object` and appends the schema to the user message.

Reasoning models need token headroom and low effort, so LinkTrace requests `reasoning_effort="low"` with `max_tokens=4000` on the first Chat attempt, and we recommend avoiding `glm-4-flash` because it wraps JSON in Markdown fences.

For OpenRouter, set `LINKTRACE_LLM_BASE_URL=https://openrouter.ai/api/v1`, `LINKTRACE_LLM_MODEL=baidu/ernie-5.5-flash-preview:free`, and `LINKTRACE_LLM_API_STYLE=responses`.

For zero-cost Chat Completions, use Zhipu GLM as the primary route or Google AI Studio as an alternative. Supply the provider's key through `LINKTRACE_LLM_API_KEY`.

**Zhipu GLM**

```bash
export LINKTRACE_LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4
export LINKTRACE_LLM_MODEL=glm-5.3-flash
export LINKTRACE_LLM_API_STYLE=chat
```

**Google AI Studio**

```bash
export LINKTRACE_LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
export LINKTRACE_LLM_MODEL=gemini-2.5-flash
export LINKTRACE_LLM_API_STYLE=chat
```

```bash
export PATH="$HOME/.local/bin:$PATH"
read -rs -p 'Provider key: ' LINKTRACE_LLM_API_KEY
printf '\n'
export LINKTRACE_LLM_API_KEY
python -m linktrace ask 'Compare Home Depot and Lowe’s on revenue and operating cash flow, FY2023 vs FY2025. Explain the difference using official filings.'
```

The configured model can classify intent and metric requests, and draft by selecting and ordering verified statements. The app resolves companies and periods, computes all values, and checks each statement against its citations before publication. Without a key, drafting reports “needs a key — see README.” The fact table, filing excerpts, graph, and cited report still work. The default model identifier and Structured Outputs support are documented by OpenAI. [Official model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

## Why Relate

The graph encodes who filed a disclosure, which filing contained a fact, which evidence supports it, and which inputs produced a growth calculation. Cypher retrieves those connections as named paths, including Home Depot’s participation in the GMS acquisition and the excerpt that documents it. Across the snapshot, `ABOUT` connects companies to GICS sector topics, `PEER_OF` supports traversal within GICS sub-industries, and `REVISION_OF` connects amended filings to the originals in restatement chains. Relate’s vector index ranks excerpts alongside lexical matching. Only evidence reached by the requested walk enters the app’s ranking or evidence cards. The vectors are local hashed token features.

Relate **v1.4.0** writes a native **directory store** at `data/relate-store/`. This layout persists graph snapshots, relationships, and index metadata, and judges can inspect it directly using the v1.4.0 Relate CLI. Setup of that optional CLI is documented in the verified spike. [Store inspection](data/relate-store/STORE_README.md) · [Relate spike](docs/SPIKE.md)

## Snapshot coverage

Snapshot `sec-sp500-20261202-v2` captures 502 S&P 500 constituents as of 2026-12-02. It covers revenue and operating cash flow for five consecutive fiscal years ending at each company’s latest label. Both metrics have full coverage at 478 companies, partial coverage at 22, and no coverage at 2. Comparisons use issuer fiscal-year labels, so two companies with the same label can have different period end dates. [Coverage and methodology](docs/COVERAGE.md) · [Ingestion manifest](data/seed/INGESTION_MANIFEST.json)

- **Tier 1** uses SEC EDGAR XBRL company facts. Each citation gives the concept, value, period, form, filing date, accession, and EDGAR filing link.
- **Tier 2** preserves the curated Home Depot and Lowe’s filing excerpts, including financial statements, MD&A on operating cash flow, and the Home Depot 2014 Form 8-K that supports the executive connection to Lowe’s. [Source manifest](data/seed/SOURCE_MANIFEST.md)

### Rebuild the data

Run `python -m linktrace ingest --sp500` with a contact User-Agent in `LINKTRACE_EDGAR_UA` to fetch the public source data over the network. Ingest uses `data/edgar-cache/` by default, with `--cache-dir` available for a different location. Add `--offline` to rebuild from a populated cache. The raw cache is excluded from the shipment. Use separate `--store` and `--manifest-out` destinations to keep the shipped snapshot available. [Rebuild commands](docs/COVERAGE.md#rebuild-the-data)

For MCP, have a stdio client launch the activated environment’s Python executable with arguments `-m linktrace mcp --store /absolute/path/to/data/relate-store` and `PYTHONPATH` set to the repository’s absolute `src` path. The adapter exposes company resolution, finance, named traversal, scoped search, and evidence inspection.

## License and tools

Apache-2.0. LinkTrace uses Relate, Python, SQLite, FastAPI, Uvicorn, and the OpenAI Python SDK. Codex assisted with development and verification. IRIS informed the design contracts. [License](LICENSE) · [Disclosure](DISCLOSURE.md)

Run `./scripts/pre-commit --worktree` to scan local files and `./scripts/pre-commit --staged` before the entrant’s first commit. The hook reports filenames containing credential-shaped values.
