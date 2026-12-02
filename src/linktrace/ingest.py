"""Build an EDGAR snapshot with curated seed cells and source provenance."""

import hashlib
import json
import re
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from itertools import combinations
from pathlib import Path

from .edgar import (
    SEC_TICKERS_URL,
    CompanyFactsNotFound,
    build_aliases,
    constituent_company_id,
    fetch_company_facts,
    fetch_constituents,
    fetch_sec_tickers,
    normalize_ticker,
    retrieved_date,
    sec_title,
    select_annual_facts,
)
from .finance import GROWTH_FORMULA_VERSION, derived_facts, query_company_financials
from .graph import Graph
from .model import (
    DEFAULT_CIK_OVERRIDES,
    DEFAULT_EDGAR_CACHE,
    DEFAULT_INGEST_MANIFEST,
    EDGAR_SNAPSHOT_VERSION,
    METRICS,
    NODE_KEYS,
    RELATIONSHIPS,
)
from .seed import (
    create_evidence_index,
    load_seed,
    write_seed_evidence,
    write_seed_facts,
    write_seed_identities,
)
from .text_index import embedding

COMPARISON_YEARS = [2023, 2025]
BATCH_SIZE = 250


def _write_batches(graph, match, merge, rows):
    for offset in range(0, len(rows), BATCH_SIZE):
        batch = rows[offset:offset + BATCH_SIZE]
        with graph.transaction():
            graph.write("UNWIND $rows AS row " + merge, rows=batch)
            count = graph.query("UNWIND $rows AS row " + match + " RETURN count(*) AS total", rows=batch)
            if count[0]["total"] != len(batch):
                raise ValueError(f"Ingest batch count mismatch for {match}")


def _write_nodes(graph, label, nodes):
    key = NODE_KEYS[label]
    rows = [{"id": props[key], "props": props} for props in nodes]
    pattern = f"(n:{label} {{{key}: row.id}})"
    _write_batches(graph, f"MATCH {pattern}", f"MERGE {pattern} SET n += row.props", rows)


def _write_edges(graph, edges):
    for (rel, source_label, target_label), pairs in edges.items():
        if (source_label, target_label) not in RELATIONSHIPS[rel]:
            raise ValueError(f"Invalid endpoints for {rel}")
        source_key, target_key = NODE_KEYS[source_label], NODE_KEYS[target_label]
        rows = [{"source": source, "target": target, "props": props}
                for (source, target), props in pairs.items()]
        source_node = f"(a:{source_label} {{{source_key}: row.source}})"
        target_node = f"(b:{target_label} {{{target_key}: row.target}})"
        _write_batches(
            graph, f"MATCH {source_node}-[:{rel}]->{target_node}",
            f"MATCH {source_node}, {target_node} MERGE (a)-[r:{rel}]->(b) SET r += row.props", rows,
        )


def _write_companies(graph, constituents, seed_companies, edges):
    companies, topics = {}, {}
    new_companies, enrichments = [], []
    industries = defaultdict(list)
    for company_id, constituent in constituents.items():
        sector, industry = constituent["gics_sector"], constituent["gics_sub_industry"]
        details = {
            "company_id": company_id, "ticker": constituent["symbol"], "cik": constituent["cik"],
            "gics_sector": sector, "gics_sub_industry": industry,
        }
        if "predecessor_cik" in constituent:
            details["predecessor_cik"] = constituent["predecessor_cik"]
        if company_id in seed_companies:
            name = seed_companies[company_id]["name"]
            enrichments.append({**details, "exact_aliases": []})
        else:
            name, aliases, exact_aliases = build_aliases(constituent)
            new_companies.append({
                **details, "name": name, "aliases": aliases, "exact_aliases": exact_aliases,
                "market": constituent["exchange"], "currency": "USD", "sector": sector,
                "title_sec": constituent["title_sec"],
            })
        companies[company_id] = name
        slug = re.sub(r"[\W_]+", "-", sector.casefold()).strip("-")
        topic = f"sector-{slug}"
        topics[topic] = {"topic_id": topic, "label": sector, "aliases": [sector]}
        edges["ABOUT", "Company", "Topic"][company_id, topic] = {}
        if industry:
            industries[industry].append(company_id)

    existing_peers = {
        tuple(sorted((row["source"], row["target"])))
        for row in graph.query(
            "MATCH (a:Company)-[:PEER_OF]->(b:Company) RETURN a.company_id AS source, b.company_id AS target"
        )
    }
    for industry, ids in industries.items():
        for pair in combinations(sorted(ids), 2):
            if pair not in existing_peers:
                edges["PEER_OF", "Company", "Company"][pair] = {"basis": f"GICS sub-industry: {industry}"}

    with graph.transaction():
        for props in enrichments:
            graph.node("Company", props)
    _write_nodes(graph, "Company", new_companies)
    _write_nodes(graph, "Topic", list(topics.values()))
    return companies


def _filing_record(company_id, name, cik, label, accession, form, filed, captured_at):
    return {
        "filing_id": f"sec-{accession}", "company_id": company_id, "fiscal_period": label,
        "title": f"{name} FY{label} Form {form}",
        "source_url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.htm",
        "publication": filed, "captured_at": captured_at, "form": form,
        "accession_number": accession, "cik": cik,
    }


def _register_filing(filings, seed_filings, edges, filing):
    filing_id = filing["filing_id"]
    # Share one filing across share classes and comparative periods. Retain the
    # curated record when an older XBRL fact cites the same accession.
    if filing_id not in seed_filings:
        existing = filings.get(filing_id)
        if not existing or filing["fiscal_period"] > existing["fiscal_period"]:
            filings[filing_id] = filing
    edges["FILES", "Company", "Filing"][filing["company_id"], filing_id] = {}


def _reported_rows(constituents, names, selections, loaded, version, captured_at, edges):
    seed_cells = {(row["company_id"], row["fiscal_period"], row["metric_id"]): row for row in loaded["facts"]}
    filings, facts, evidence, agreements = {}, [], [], []
    for company_id, constituent in constituents.items():
        name, ticker = names[company_id], constituent["symbol"]
        cik = constituent.get("predecessor_cik", constituent["cik"])
        for metric_id, metric in selections[company_id]["metrics"].items():
            for label, annual in metric["years"].items():
                cell = company_id, label, metric_id
                seed = seed_cells.get(cell)
                value = annual["value_decimal"]
                if seed:
                    seed_value = seed["value_decimal"]
                    agreements.append({
                        "company_id": company_id, "fy": label, "metric": metric_id,
                        "seed_value": seed_value, "xbrl_value": value,
                        "match": seed["status"] == "ok" and Decimal(seed_value) == Decimal(value),
                    })
                    continue
                accession, form, filed = (annual[key] for key in ("accession", "form", "filed"))
                filing = _filing_record(company_id, name, cik, label, accession, form, filed, captured_at)
                filing_id = filing["filing_id"]
                _register_filing(filings, loaded["filings"], edges, filing)
                if annual["amended_from"]:
                    original = _filing_record(
                        company_id, name, cik, label, annual["amended_from"], "10-K",
                        annual["amended_from_filed"], captured_at,
                    )
                    _register_filing(filings, loaded["filings"], edges, original)
                    edges["REVISION_OF", "Filing", "Filing"][filing_id, original["filing_id"]] = {}

                fact_id = f"{version}/{company_id}/{label}/{metric_id}"
                evidence_id = f"E-xbrl-{ticker}-{label}-{metric_id}"
                concept, raw, start, end = (annual[key] for key in (
                    "concept", "value_raw_usd", "period_start", "period_end",
                ))
                excerpt = (f"{concept} reported USD {raw} for FY{label} ({start} to {end}) "
                           f"in Form {form} filed {filed}, accession {accession}.")
                facts.append({
                    "fact_id": fact_id, "company_id": company_id, "fiscal_period": label,
                    "metric_id": metric_id, "value_decimal": value, "unit": "million",
                    "currency": "USD", "scope": "consolidated", "status": "ok", "filing_id": filing_id,
                    "snapshot_version": version, "formula_version": "reported-1",
                    "evidence_ids": [evidence_id], "period_start": start, "period_end": end,
                    "concept": concept, "accession_number": accession, "value_raw_usd": raw,
                })
                evidence.append({
                    "evidence_id": evidence_id, "filing_id": filing_id, "company_id": company_id,
                    "kind": "xbrl_fact", "title": f"{name} FY{label} {METRICS[metric_id]['label']} (XBRL)",
                    "excerpt": excerpt, "canonical_url": filing["source_url"],
                    "source_url": filing["source_url"], "publication": filed, "captured_at": captured_at,
                    "locator": "SEC EDGAR XBRL company-facts", "fiscal_period": label,
                    "metric_id": metric_id, "value_decimal": value,
                    "content_hash": hashlib.sha256(excerpt.encode()).hexdigest(), "embedding": embedding(excerpt),
                })
                edges["CONTAINS", "Filing", "Fact"][filing_id, fact_id] = {}
                edges["CONTAINS", "Filing", "Evidence"][filing_id, evidence_id] = {}
                edges["SUPPORTS", "Evidence", "Fact"][evidence_id, fact_id] = {}
    return list(filings.values()), facts, evidence, agreements


def _write_derivations(graph, companies, version, metrics):
    # The finance query requires a complete snapshot. The temporary stage is
    # only visible inside this transaction, until derivations are written.
    with graph.transaction():
        graph.write("MATCH (s:Snapshot) SET s.stage = 'complete'")
        financials = query_company_financials(graph, companies, COMPARISON_YEARS, metrics)
        graph.write("MATCH (s:Snapshot) SET s.stage = 'facts'")

    facts, edges = [], defaultdict(dict)
    for props, inputs in derived_facts(financials, version, COMPARISON_YEARS):
        facts.append(props)
        fact_id = props["fact_id"]
        for row in inputs:
            edges["DERIVED_FROM", "Fact", "Fact"][fact_id, row["fact_id"]] = {}
        for ref in props["evidence_ids"]:
            edges["SUPPORTS", "Evidence", "Fact"][ref, fact_id] = {}
    _write_nodes(graph, "Fact", facts)
    _write_edges(graph, edges)


def _require_new_store(store):
    if (store / "manifest.json").exists():
        raise ValueError(f"A store already exists at {store}. Use --force or a separate directory.")


def build_store(store, *, seed_source, constituents, selections, snapshot_version, captured_at, payload_hashes):
    """Build a new snapshot from the seed and already-selected EDGAR facts."""
    store = Path(store)
    _require_new_store(store)
    loaded = load_seed(seed_source)
    companies = {constituent_company_id(item): item for item in constituents}
    if len(companies) != len(constituents):
        raise ValueError("Duplicate EDGAR constituent company ID")
    companies = dict(sorted(companies.items()))
    per_company = {company_id: selections[company_id]["coverage"] for company_id in companies}
    for company_id, coverage in per_company.items():
        if "predecessor_cik" in coverage:
            companies[company_id] = {**companies[company_id], "predecessor_cik": coverage["predecessor_cik"]}
    counts = {status: sum(item["status"] == status for item in per_company.values())
              for status in ("full", "partial", "missing")}
    canonical = json.dumps(
        [companies[constituent_company_id(item)] for item in constituents],
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    fingerprint = hashlib.sha256(
        (loaded["fingerprint"] + canonical + "".join(sorted(payload_hashes.values()))).encode()
    ).hexdigest()
    all_companies = sorted(loaded["companies"].keys() | companies.keys())
    metrics = list(METRICS)
    snapshot = {
        "snapshot_version": snapshot_version, "fingerprint": fingerprint, "stage": "facts",
        "years": COMPARISON_YEARS, "metrics": metrics, "captured_at": captured_at,
        "seed_snapshot_version": loaded["version"], "companies_total": len(all_companies),
        **{f"coverage_{status}": count for status, count in counts.items()},
    }

    with Graph(store, read_only=False) as graph:
        with graph.transaction():
            write_seed_identities(graph, loaded)
            write_seed_evidence(graph, loaded)
            write_seed_facts(graph, loaded, snapshot_version)
        edges = defaultdict(dict)
        names = _write_companies(graph, companies, loaded["companies"], edges)
        filings, facts, evidence, agreements = _reported_rows(
            companies, names, selections, loaded, snapshot_version, captured_at, edges,
        )
        for label, nodes in [("Filing", filings), ("Fact", facts), ("Evidence", evidence)]:
            _write_nodes(graph, label, nodes)
        _write_edges(graph, edges)
        create_evidence_index(graph)
        graph.write(
            "MERGE (s:Snapshot {snapshot_version: $version}) SET s += $snapshot",
            version=snapshot_version, snapshot=snapshot,
        )
        _write_derivations(graph, all_companies, snapshot_version, metrics)
        inspection = graph.inspect()
        if inspection["nodes"].get("Company", 0) != len(all_companies):
            raise ValueError("Ingest company count mismatch")
        graph.write(
            "MATCH (s:Snapshot) SET s.stage = 'complete', s.derivations_version = $version",
            version=GROWTH_FORMULA_VERSION,
        )
    return {
        "snapshot_version": snapshot_version,
        "coverage": {**counts, "per_company": per_company},
        "seed_agreements": agreements,
        **inspection,
    }


def _constituent_stubs(cache_dir, offline, tickers, cik_list):
    by_ticker, digest = fetch_sec_tickers(cache_dir, offline=offline)
    if tickers is not None:
        symbols = list(dict.fromkeys(normalize_ticker(ticker) for ticker in tickers.split(",") if ticker.strip()))
        unknown = set(symbols) - by_ticker.keys()
        if unknown:
            raise ValueError(f"Unknown SEC tickers: {', '.join(sorted(unknown))}")
        selected = [by_ticker[symbol] for symbol in symbols]
    else:
        tokens = Path(cik_list).read_text().replace(",", " ").split()
        if tokens and tokens[0].casefold() == "cik":
            tokens = tokens[1:]
        ciks = {int(token) for token in tokens}
        selected = [item for item in by_ticker.values() if item["cik"] in ciks]
        unknown = ciks - {item["cik"] for item in selected}
        if unknown:
            raise ValueError(f"Unknown SEC CIKs: {', '.join(str(cik) for cik in sorted(unknown))}")
    if not selected:
        raise ValueError("No SEC companies requested")
    constituents = [{
        **item, "security": sec_title(item["title_sec"]),
        "gics_sector": "Unclassified", "gics_sub_industry": "",
    } for item in selected]
    return constituents, {"sec_url": SEC_TICKERS_URL, "sec_sha256": digest, "retrieved": retrieved_date()}


def write_store_readme(store, *, snapshot_version, coverage, years):
    total = coverage["full"] + coverage["partial"] + coverage["missing"]
    year_unit = "year" if years == 1 else "years"
    (Path(store) / "STORE_README.md").write_text(f"""\
# LinkTrace Relate store

Snapshot `{snapshot_version}`. Revenue and operating cash flow coverage over {years} consecutive fiscal {year_unit} per company is {coverage['full']} full, {coverage['partial']} partial, and {coverage['missing']} missing ({total} total).

Relate v1.4.0 writes this native directory store with persistent snapshots and an excerpt vector index. Inspect it independently of LinkTrace from the repository root. If you built or copied the store elsewhere, use its directory as the `--database` path.

```bash
export PATH="$HOME/.local/bin:$PATH"
relate --version
relate info --database data/relate-store
relate --database data/relate-store --read-only --mode table \\
  "MATCH (c:Company)-[:FILES]->(f:Filing)-[:CONTAINS]->(n:Fact) RETURN c.name, f.title, n.fiscal_period, n.metric_id, n.value_decimal ORDER BY c.name, n.fiscal_period, n.metric_id LIMIT 5"
```

Keep the root and WAL `.cypherlite.lock` format markers and the current `wal/*.log` segment in a copy. Relate v1.4.0 needs them to recognize an existing store in read-only mode. The process-local `.cypherlite.writer` files are recreated when needed.
""", encoding="utf-8")


def ingest(store, *, seed_source, cache_dir=DEFAULT_EDGAR_CACHE, snapshot_version=EDGAR_SNAPSHOT_VERSION,
           manifest_out=DEFAULT_INGEST_MANIFEST, sp500=False, tickers=None, cik_list=None, years=5,
           offline=False, force=False, cik_overrides=DEFAULT_CIK_OVERRIDES):
    if sum([sp500, tickers is not None, cik_list is not None]) != 1:
        raise ValueError("Choose exactly one of --sp500, --tickers, and --cik-list")
    if years < 1:
        raise ValueError("Years must be positive")
    store, manifest_out = Path(store), Path(manifest_out)
    if not force:
        _require_new_store(store)
    elif any(Path(path).resolve().is_relative_to(store.resolve()) for path in (seed_source, cache_dir)):
        raise ValueError("The store to replace must have a separate seed source and cache directory.")
    if manifest_out.resolve() == (store.resolve() / "manifest.json"):
        raise ValueError("The ingestion manifest path must differ from the Relate store manifest.")
    if manifest_out.resolve() == (store / "STORE_README.md").resolve():
        raise ValueError("The ingestion manifest path must differ from STORE_README.md.")

    overrides_path = Path(cik_overrides)
    try:
        overrides = json.loads(overrides_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        overrides = {}
    else:
        if force and overrides_path.resolve().is_relative_to(store.resolve()):
            raise ValueError("The store to replace must have a separate CIK overrides file.")

    if sp500:
        result = fetch_constituents(cache_dir, offline=offline)
        constituents, provenance = result["constituents"], result["provenance"]
    else:
        constituents, provenance = _constituent_stubs(cache_dir, offline, tickers, cik_list)
    provenance["cik_overrides"] = overrides
    selections, by_cik, hashes = {}, {}, {}

    def select_cik(cik):
        if cik not in by_cik:
            try:
                payload, digest, _ = fetch_company_facts(cik, cache_dir, offline=offline)
            except CompanyFactsNotFound:
                payload = {}
            else:
                hashes[cik] = digest
            by_cik[cik] = select_annual_facts(payload, years=years)
        return by_cik[cik]

    for constituent in constituents:
        cik = constituent["cik"]
        selection = select_cik(cik)
        override = overrides.get(constituent["symbol"])
        if selection["coverage"]["status"] == "missing" and override and override["cik"] == cik:
            predecessor_cik = override["predecessor_cik"]
            predecessor = select_cik(predecessor_cik)
            selection = {
                **predecessor,
                "coverage": {
                    **predecessor["coverage"], "predecessor_cik": predecessor_cik, "reason": override["reason"],
                },
            }
        selections[constituent_company_id(constituent)] = selection

    if force and store.exists():
        shutil.rmtree(store)
        store.mkdir()
    generated_at = datetime.now(timezone.utc)
    summary = build_store(
        store, seed_source=seed_source, constituents=constituents, selections=selections,
        snapshot_version=snapshot_version, captured_at=generated_at.date().isoformat(), payload_hashes=hashes,
    )
    manifest = {
        "generated_at": generated_at.isoformat(), "snapshot_version": snapshot_version,
        "provenance": provenance, "constituents": constituents, "payloads": hashes,
        "coverage": summary["coverage"], "seed_agreements": summary["seed_agreements"],
        "store": {key: summary[key] for key in ("nodes", "relationships", "companies")},
    }
    manifest_out.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_store_readme(store, snapshot_version=snapshot_version, coverage=summary["coverage"], years=years)
    return summary
