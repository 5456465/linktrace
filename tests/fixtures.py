"""Synthetic finance fixtures are isolated in temporary directory stores."""

import csv
import json

from linktrace.seed import seed


def fixture_source(directory, *, opening_b="0"):
    refs = []
    filings, companies, rows = [], [], []
    for company, start, end in [("A", "100", "121"), ("B", opening_b, "144"), ("C", "", "160")]:
        company_id = f"TEST:{company}"
        filing_id = f"F-{company}"
        companies.append({"company_id": company_id, "name": f"Company {company}", "aliases": [company],
                          "market": "TEST", "currency": "USD", "sector": "Fixture"})
        filings.append({"filing_id": filing_id, "company_id": company_id, "fiscal_period": 2025,
                        "title": f"Fixture {company}", "source_url": f"fixture:///{company}",
                        "captured_at": "2026-11-28", "publication": "2026-11-28"})
        for year, value in [(2023, start), (2025, end)]:
            ref = f"E-{company}-{year}" if value else ""
            if ref:
                refs.append({"evidence_id": ref, "filing_id": filing_id, "kind": "financial_row",
                             "title": ref, "excerpt": "Synthetic fixture revenue", "fiscal_period": year,
                             "metric_id": "revenue", "value_decimal": value})
            rows.append([company_id, year, "revenue", value, "million", "USD", "consolidated",
                         "ok" if value else "missing", filing_id, ref])
    (directory / "excerpts").mkdir(parents=True)
    (directory / "excerpts/rows.json").write_text(json.dumps(refs))
    (directory / "companies.json").write_text(json.dumps({
        "snapshot_version": "fixture-1", "captured_at": "2026-11-28", "years": [2023, 2025],
        "metrics": ["revenue"], "companies": companies, "filings": filings,
    }))
    with (directory / "facts.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["company_id", "fiscal_period", "metric_id", "value_decimal", "unit",
                         "currency", "scope", "status", "filing_id", "evidence_id"])
        writer.writerows(rows)
    return directory


def fixture_store(directory, **options):
    store = directory / "store"
    seed(store, fixture_source(directory / "fixture", **options))
    return store
