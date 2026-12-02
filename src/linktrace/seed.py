"""Import an immutable snapshot using transaction-sized checkpoints."""

import csv
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .finance import GROWTH_FORMULA_VERSION, derived_facts, query_company_financials
from .graph import Graph
from .model import METRICS
from .text_index import EMBEDDING_DIMENSIONS, embedding


def load_seed(source):
    """Parse and validate the seed without opening a graph store."""
    source = Path(source)
    seed_files = [source / "companies.json", source / "facts.csv", *sorted((source / "excerpts").glob("*.json"))]
    digest = hashlib.sha256()
    for path in seed_files:
        digest.update(str(path.relative_to(source)).encode() + b"\0" + path.read_bytes() + b"\0")
    fingerprint = digest.hexdigest()
    spec = json.loads((source / "companies.json").read_text())
    version = spec["snapshot_version"]
    excerpts = [item for path in seed_files[2:] for item in json.loads(path.read_text())]
    with (source / "facts.csv").open(newline="") as file:
        facts = list(csv.DictReader(file))

    filings = {item["filing_id"]: item for item in spec["filings"]}
    companies = {item["company_id"]: item for item in spec["companies"]}
    for filing_id, filing in filings.items():
        visited = {filing_id}
        prior = filing.get("revision_of")
        while prior:
            original = filings.get(prior)
            if prior in visited or original is None or any(
                original[key] != filing[key] for key in ("company_id", "fiscal_period")
            ):
                raise ValueError(f"Invalid revision chain for {filing_id}")
            visited.add(prior)
            prior = original.get("revision_of")
    evidence = {item["evidence_id"]: item for item in excerpts}
    for path in seed_files[2:]:
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        for item in json.loads(path.read_text()):
            expected_hash = filings[item["filing_id"]].get("capture_sha256")
            if expected_hash and checksum != expected_hash:
                raise ValueError(f"Source capture SHA-256 mismatch: {path.name}")
    coverage_years = spec.get("coverage_years", spec["years"])
    expected = {(company, year, metric) for company in companies for year in coverage_years
                for metric in spec["metrics"]}
    cells = set()
    for row in facts:
        row["fiscal_period"] = int(row["fiscal_period"])
        key = row["company_id"], row["fiscal_period"], row["metric_id"]
        if key in cells:
            raise ValueError(f"Duplicate financial cell: {key}")
        cells.add(key)
        if filings[row["filing_id"]]["company_id"] != row["company_id"]:
            raise ValueError(f"Filing belongs to another company: {key}")
        if row["status"] == "ok":
            try:
                valid = Decimal(row["value_decimal"]).is_finite()
            except InvalidOperation:
                valid = False
            item = evidence[row["evidence_id"]]
            if (not valid or item["filing_id"] != row["filing_id"]
                    or item.get("value_decimal") != row["value_decimal"]
                    or item.get("fiscal_period") != row["fiscal_period"]
                    or item.get("metric_id") != row["metric_id"]):
                raise ValueError(f"Financial cell disagrees with its evidence: {key}")
        elif row["status"] not in {"missing", "invalid"} or row["value_decimal"]:
            raise ValueError(f"Invalid status or value: {key}")
    if cells != expected or len(evidence) != len(excerpts):
        raise ValueError("Seed coverage or evidence identities do not match the manifest")

    return {
        "spec": spec, "companies": companies, "filings": filings, "facts": facts,
        "excerpts": excerpts, "evidence": evidence, "fingerprint": fingerprint, "version": version,
    }


def write_seed_identities(g, loaded):
    spec, companies, filings = (loaded[key] for key in ("spec", "companies", "filings"))
    for label, items in [
        ("Company", companies.values()), ("Filing", filings.values()),
        ("Person", spec.get("people", [])), ("Event", spec.get("events", [])),
        ("Topic", spec.get("topics", [])),
    ]:
        for item in items:
            g.node(label, item)
    for key in spec["metrics"]:
        g.node("Metric", {"metric_id": key, "unit": "million",
                          "formula_version": "reported-1", **METRICS[key]})
    for filing in filings.values():
        key = filing["filing_id"]
        g.edge("FILES", "Company", filing["company_id"], "Filing", key)
        if filing.get("revision_of"):
            g.edge("REVISION_OF", "Filing", key, "Filing", filing["revision_of"])
    for edge in spec.get("edges", []):
        g.edge(*edge)


def write_seed_evidence(g, loaded):
    excerpts, filings = loaded["excerpts"], loaded["filings"]
    for item in excerpts:
        filing = filings[item["filing_id"]]
        content = item["excerpt"]
        props = {
            "canonical_url": filing["source_url"], "publication": filing["publication"],
            "captured_at": filing["captured_at"], "locator": "document",
            **item, "content_hash": hashlib.sha256(content.encode()).hexdigest(),
            "embedding": embedding(content),
        }
        g.node("Evidence", props)
        g.edge("CONTAINS", "Filing", item["filing_id"], "Evidence", item["evidence_id"])
        for topic in item.get("topic_ids", []):
            g.edge("ABOUT", "Evidence", item["evidence_id"], "Topic", topic)


def write_seed_facts(g, loaded, version):
    for row in loaded["facts"]:
        key = f'{version}/{row["company_id"]}/{row["fiscal_period"]}/{row["metric_id"]}'
        refs = [row["evidence_id"]] if row["status"] == "ok" else []
        fact = {k: v for k, v in row.items() if k != "evidence_id"}
        g.node("Fact", {**fact, "fact_id": key, "snapshot_version": version,
                        "formula_version": "reported-1", "evidence_ids": refs})
        g.edge("CONTAINS", "Filing", row["filing_id"], "Fact", key)
        for ref in refs:
            g.edge("SUPPORTS", "Evidence", ref, "Fact", key)


def create_evidence_index(graph):
    graph.write(
        "CREATE VECTOR INDEX evidence_embeddings IF NOT EXISTS "
        "FOR (e:Evidence) ON (e.embedding) OPTIONS {indexConfig: "
        f"{{`vector.dimensions`: {EMBEDDING_DIMENSIONS}, `vector.similarity_function`: 'cosine'}}}}"
    )


def seed(store, source, *, after_stage=None):
    loaded = load_seed(source)
    spec, companies, facts = (loaded[key] for key in ("spec", "companies", "facts"))
    version, fingerprint = loaded["version"], loaded["fingerprint"]
    coverage_years = spec.get("coverage_years", spec["years"])
    stages = [
        ("identities", lambda graph: write_seed_identities(graph, loaded)),
        ("evidence", lambda graph: write_seed_evidence(graph, loaded)),
        ("facts", lambda graph: write_seed_facts(graph, loaded, version)),
    ]
    with Graph(store, read_only=False) as graph:
        state = graph.snapshot(complete=False)
        if state and (state["snapshot_version"], state["fingerprint"]) != (version, fingerprint):
            raise ValueError("A different seed is already present. Use a separate directory.")
        finished = state["stage"] if state else None
        checkpoints = [None, *(name for name, _ in stages), "complete"]
        for index, (name, write) in enumerate(stages, 1):
            if index <= checkpoints.index(finished):
                continue
            with graph.transaction():
                write(graph)
                graph.write(
                    "MERGE (s:Snapshot {snapshot_version: $version}) "
                    "SET s.fingerprint = $fingerprint, s.stage = $stage, "
                    "s.years = $years, s.metrics = $metrics, s.captured_at = $captured_at",
                    version=version, fingerprint=fingerprint, stage=name, years=spec["years"],
                    metrics=spec["metrics"], captured_at=spec["captured_at"],
                )
            if after_stage:
                after_stage(name)
        if finished != "complete":
            create_evidence_index(graph)
        if finished != "complete" or graph.snapshot().get("derivations_version") != GROWTH_FORMULA_VERSION:
            with graph.transaction():
                graph.write(
                    "MATCH (s:Snapshot {snapshot_version: $version}) SET s.stage = 'complete'",
                    version=version,
                )
                totals = query_company_financials(graph, list(companies), spec["years"], spec["metrics"])
                for props, inputs in derived_facts(totals, version, spec["years"]):
                    key = props["fact_id"]
                    graph.node("Fact", props)
                    for row in inputs:
                        graph.edge("DERIVED_FROM", "Fact", key, "Fact", row["fact_id"])
                    for ref in props["evidence_ids"]:
                        graph.edge("SUPPORTS", "Evidence", ref, "Fact", key)
                graph.write("MATCH (s:Snapshot) SET s.derivations_version = $version",
                            version=GROWTH_FORMULA_VERSION)
        coverage = {
            "snapshot_version": version, "companies": list(companies), "years": coverage_years,
            "metrics": spec["metrics"], "captured_at": spec["captured_at"],
            "missing_cells": [row for row in facts if row["status"] != "ok"],
        }
        return {"coverage": coverage, **graph.inspect()}
