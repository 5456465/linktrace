"""Stable identities and the allowed relationship endpoints."""

NODE_KEYS = {
    "Company": "company_id",
    "Filing": "filing_id",
    "Fact": "fact_id",
    "Evidence": "evidence_id",
    "Person": "person_id",
    "Event": "event_id",
    "Topic": "topic_id",
    "Metric": "metric_id",
}
RELATIONSHIPS = {
    "FILES": {("Company", "Filing")},
    "CONTAINS": {("Filing", "Fact"), ("Filing", "Evidence")},
    "SUPPORTS": {("Evidence", "Fact")},
    "PEER_OF": {("Company", "Company")},
    "MENTIONS": {("Filing", "Person"), ("Event", "Person")},
    "HOLDS_ROLE": {("Person", "Company")},
    "PARTICIPATES_IN": {("Company", "Event"), ("Person", "Event")},
    "ABOUT": {("Company", "Topic"), ("Filing", "Topic"), ("Event", "Topic"), ("Evidence", "Topic")},
    "REVISION_OF": {("Filing", "Filing")},
    "DERIVED_FROM": {("Fact", "Fact")},
}
METRICS = {
    "revenue": {"label": "Revenue", "source_field": "Net sales"},
    "operating_cash_flow": {
        "label": "Operating cash flow",
        "source_field": "Net cash provided by operating activities",
    },
}
DEFAULT_STORE = "data/relate-store"
DEFAULT_SEED = "data/seed"
DEFAULT_EDGAR_CACHE = "data/edgar-cache"
DEFAULT_CIK_OVERRIDES = "data/seed/CIK_OVERRIDES.json"
DEFAULT_INGEST_MANIFEST = "data/seed/INGESTION_MANIFEST.json"
EDGAR_SNAPSHOT_VERSION = "sec-sp500-20261202-v2"
