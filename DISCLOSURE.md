# LinkTrace disclosure

## Project lineage and contest-period work

The November 28, 2026 build reused the design experience recorded in the HMT IRIS product and technical design, audit baseline `0d37c5f3`. The reused ideas were evidence-bound claims, deterministic growth, ranking continuity, report recovery, and the A1, A2, A6, and A11 acceptance scenarios. LinkTrace has a new implementation and a new Relate graph. It contains no IRIS production code or production data. Tests alone use synthetic finance cases modeled on the disclosed A1 fixture.

Contest-period work includes the Relate spike, filing selection and capture, directory graph, vector and lexical retrieval, finance and publishing logic, CLI, web interface, persistent report jobs, MCP adapter, tests, and documentation. The filing data comes from SEC EDGAR. Only public financial facts, official professional roles, and original paraphrases of disclosures are displayed. [Data provenance and display basis](data/seed/SOURCE_MANIFEST.md)

## Data provenance

For snapshot `sec-sp500-20261202-v2`, the constituent list was retrieved on 2026-12-02 from Wikipedia’s “List of S&P 500 companies” via the MediaWiki API wikitext endpoint and cross-checked against SEC `company_tickers_exchange.json`. The cross-check covered 502 unique symbols and 499 unique CIKs, including three dual-class pairs. It found zero CIK mismatches and two exchange mismatches. LinkTrace uses the Wikipedia NYSE listing for GM and HLT, which the SEC file lists as NASDAQ. Index membership changes over time. The manifest records SHA-256 hashes for both inputs, with prefixes `981e7cc9` for Wikipedia and `65ceceee` for the SEC file. [Ingestion manifest](data/seed/INGESTION_MANIFEST.json)

Tier 1 financial values come from SEC EDGAR’s XBRL company-facts API. The ingestion manifest records SHA-256 for each of the 500 fetched payloads, covering the 499 constituent CIKs and one predecessor. ExxonMobil retains successor CIK 2115436 in the company node and uses predecessor CIK 34088 for facts and filing URLs because the successor has no Form 10-K history. The raw `data/edgar-cache/` is git-ignored and excluded from the shipment. Tier 2 preserves the curated Home Depot and Lowe’s excerpts and their original filing and capture hashes. [CIK override](data/seed/CIK_OVERRIDES.json) · [Source manifest](data/seed/SOURCE_MANIFEST.md)

## Product and third-party tools

| Tool | Use | License |
| --- | --- | --- |
| Relate v1.4.0 | Embedded native directory store, Cypher, vector indexing and search, independent CLI inspection | [Apache-2.0](https://github.com/relatedb/relate) |
| Python 3.12 | Runtime, decimal arithmetic, standard library, and unittest | [PSF license](https://docs.python.org/3.12/license.html) |
| SQLite | Job state and atomic report publication through Python | [Public domain](https://sqlite.org/copyright.html) |
| FastAPI 0.135.1 | Web API and static UI serving | [MIT](https://github.com/fastapi/fastapi/blob/master/LICENSE) |
| Uvicorn 0.41.0 | Local ASGI server | [BSD-3-Clause](https://github.com/Kludex/uvicorn/blob/main/LICENSE.md) |
| OpenAI Python SDK 2.30.0 | Responses + Chat Completions adapter | [Apache-2.0](https://github.com/openai/openai-python/blob/main/LICENSE) |

The dependencies are installed from upstream. The MCP server implements the [public stdio protocol](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) over the same research tools. LinkTrace is released under [Apache-2.0](LICENSE).

## AI use

OpenAI Codex, from the GPT-6 model family, assisted with public-source research, application and test implementation, local verification, and documentation in this workspace. The coordinator’s spike notes record a planned Codex CLI selection of `gpt-6.2-sol`. The exact model variant behind this API turn is unavailable in its session metadata. [Build record](BUILD_LOG.md)

The app uses one model, **OpenAI `gpt-5.4-mini-2026-03-17`**, with a judge-supplied key set through `LINKTRACE_LLM_API_KEY`. It classifies research requests and assembles conclusions from verified statements. Relate and Python supply all financial inputs and calculations. The publisher checks the cited evidence before returning a conclusion. The adapter was exercised with a stub SDK in this workspace. A live provider run is pending. [Model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
