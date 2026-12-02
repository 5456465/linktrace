# LinkTrace disclosure

## Project lineage and contest-period work

The November 28, 2026 build reused the design experience recorded in the HMT IRIS product and technical design, audit baseline `0d37c5f3`. The reused ideas were evidence-bound claims, deterministic growth, ranking continuity, report recovery, and the A1, A2, A6, and A11 acceptance scenarios. LinkTrace has a new implementation and a new Relate graph. It contains no IRIS production code or production data. Tests alone use synthetic finance cases modeled on the disclosed A1 fixture.

Contest-period work includes the Relate spike, filing selection and capture, directory graph, vector and lexical retrieval, finance and publishing logic, CLI, web interface, persistent report jobs, MCP adapter, tests, and documentation. The filing data comes from SEC EDGAR. Only public financial facts, official professional roles, and original paraphrases of disclosures are displayed. [Data provenance and display basis](data/seed/SOURCE_MANIFEST.md)

## Product and third-party tools

| Tool | Use | License |
| --- | --- | --- |
| Relate v1.4.0 | Embedded native directory store, Cypher, vector indexing and search, independent CLI inspection | [Apache-2.0](https://github.com/relatedb/relate) |
| Python 3.12 | Runtime, decimal arithmetic, standard library, and unittest | [PSF license](https://docs.python.org/3.12/license.html) |
| SQLite | Job state and atomic report publication through Python | [Public domain](https://sqlite.org/copyright.html) |
| FastAPI 0.135.1 | Web API and static UI serving | [MIT](https://github.com/fastapi/fastapi/blob/master/LICENSE) |
| Uvicorn 0.41.0 | Local ASGI server | [BSD-3-Clause](https://github.com/Kludex/uvicorn/blob/main/LICENSE.md) |
| OpenAI Python SDK 2.30.0 | Responses API adapter | [Apache-2.0](https://github.com/openai/openai-python/blob/main/LICENSE) |

The dependencies are installed from upstream. The MCP server implements the [public stdio protocol](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) over the same research tools. LinkTrace is released under [Apache-2.0](LICENSE).

## AI use

OpenAI Codex, from the GPT-6 model family, assisted with public-source research, application and test implementation, local verification, and documentation in this workspace. The coordinator’s spike notes record a planned Codex CLI selection of `gpt-6.2-sol`. The exact model variant behind this API turn is unavailable in its session metadata. [Build record](BUILD_LOG.md)

The app uses one model, **OpenAI `gpt-5.4-mini-2026-03-17`**, with a judge-supplied key set through `LINKTRACE_LLM_API_KEY`. It classifies research requests and assembles conclusions from verified statements. Relate and Python supply all financial inputs and calculations. The publisher checks the cited evidence before returning a conclusion. The adapter was exercised with a stub SDK in this workspace. A live provider run is pending. [Model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
