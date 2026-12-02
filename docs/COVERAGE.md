# S&P 500 snapshot coverage

Snapshot `sec-sp500-20261202-v2` was generated on 2026-12-02 and ships as a built Relate store. [Store inspection](../data/relate-store/STORE_README.md)

## Membership and provenance

The constituent list is a 2026-12-02 snapshot of Wikipedia’s “List of S&P 500 companies,” retrieved as MediaWiki API wikitext and cross-checked against the SEC’s `company_tickers_exchange.json`. The 502 unique symbols map to 499 unique CIKs, including three dual-class pairs. The cross-check found zero CIK mismatches and two exchange mismatches. The snapshot uses Wikipedia’s NYSE listing for GM and HLT, which the SEC file lists as NASDAQ. Index membership changes over time. The manifest records both input hashes and one SHA-256 per fetched company-facts payload. The 500 payloads cover the 499 constituent CIKs and one predecessor. [Ingestion manifest](../data/seed/INGESTION_MANIFEST.json)

## Methodology

- Tier 1 uses the SEC EDGAR XBRL company-facts API. Eligible entries are USD facts from Form 10-K or 10-K/A, marked `fp=FY` and covering periods of 300–400 days. The latest-filed value wins for each period, and `REVISION_OF` links amendments to their original filings.
- Ingest chooses the tagged concept for each metric by completeness within the coverage window, then recency, then concept preference order. A secondary concept can fill a gap only when all overlapping values agree exactly.
- Fiscal-year labels are derived from annual period sequences to handle January or February year-ends and fiscal-year changes. Comparisons use issuer fiscal-year labels. For example, Walmart FY2026 and Target FY2025 both ended on 2026-01-31.
- A Tier 1 citation gives the concept, value, period, form, filed date, accession, and EDGAR filing URL. Tier 2 preserves the curated Home Depot and Lowe’s statement excerpts, MD&A on operating drivers, and evidence about people and events from the 2014 Home Depot Form 8-K. The curated and XBRL values agree in all 12 overlapping cells. [Source manifest](../data/seed/SOURCE_MANIFEST.md)

## Coverage

The window is five consecutive fiscal years ending at each company’s latest label. Full coverage requires both revenue and operating cash flow for every year. Partial means at least one value is available and the window has gaps. Missing means neither metric has any annual values in the window.

| Full | Partial | Missing |
| ---: | ---: | ---: |
| 478 | 22 | 2 |

Coverage reasons can overlap for the same company.

- Operating cash flow is available for 4/5 years at 14 companies. Most of these gaps come from discontinued-operations recasts where total and continuing-operations values differ, so the secondary concept cannot fill the gap.
- APA, SYF, and TFC report revenue components without a consolidated total-revenue XBRL concept.
- Revenue is available for 4/5 years at nine companies, reflecting recent spin-offs and IPOs and one bank tagging gap. FDXF and Q have 3/5 years, and SKYD has 2/5.
- HONA and VYLR have no Form 10-K history in the snapshot.

### Partial and missing coverage by company

| Company | Status | Revenue years | Operating cash flow years | Manifest reasons |
| --- | --- | ---: | ---: | --- |
| NASDAQ:APA | partial | 0/5 | 5/5 | revenue concept not found |
| NYSE:BLK | partial | 4/5 | 4/5 | revenue years 4/5, operating cash flow years 4/5 |
| NASDAQ:DLTR | partial | 5/5 | 4/5 | operating cash flow years 4/5 |
| NYSE:DOV | partial | 5/5 | 4/5 | operating cash flow years 4/5 |
| NYSE:FDXF | partial | 3/5 | 3/5 | revenue years 3/5, operating cash flow years 3/5 |
| NYSE:FERG | partial | 4/5 | 4/5 | revenue years 4/5, operating cash flow years 4/5 |
| NYSE:FIS | partial | 5/5 | 4/5 | operating cash flow years 4/5 |
| NYSE:GEV | partial | 4/5 | 4/5 | revenue years 4/5, operating cash flow years 4/5 |
| NASDAQ:HONA | missing | 0/5 | 0/5 | revenue concept not found, operating cash flow concept not found, no annual USD facts |
| NYSE:MTB | partial | 4/5 | 5/5 | revenue years 4/5 |
| NASDAQ:NWS | partial | 5/5 | 4/5 | operating cash flow years 4/5 |
| NASDAQ:NWSA | partial | 5/5 | 4/5 | operating cash flow years 4/5 |
| NYSE:Q | partial | 3/5 | 3/5 | revenue years 3/5, operating cash flow years 3/5 |
| NYSE:RDDT | partial | 4/5 | 4/5 | revenue years 4/5, operating cash flow years 4/5 |
| NYSE:SKYD | partial | 2/5 | 2/5 | revenue years 2/5, operating cash flow years 2/5 |
| NASDAQ:SNDK | partial | 4/5 | 4/5 | revenue years 4/5, operating cash flow years 4/5 |
| NYSE:SOLV | partial | 4/5 | 4/5 | revenue years 4/5, operating cash flow years 4/5 |
| NYSE:SW | partial | 4/5 | 4/5 | revenue years 4/5, operating cash flow years 4/5 |
| NYSE:SYF | partial | 0/5 | 5/5 | revenue concept not found |
| NYSE:T | partial | 5/5 | 4/5 | operating cash flow years 4/5 |
| NYSE:TFC | partial | 0/5 | 5/5 | revenue concept not found |
| NYSE:USB | partial | 4/5 | 5/5 | revenue years 4/5 |
| NYSE:VYLR | missing | 0/5 | 0/5 | revenue concept not found, operating cash flow concept not found, no annual USD facts |
| NYSE:ZBH | partial | 5/5 | 4/5 | operating cash flow years 4/5 |

## Concept and registrant notes

Most issuers use tagged contract revenue or total `Revenues`. Berkshire Hathaway’s total revenues include investment gains, which its contract revenue would exclude. Goldman Sachs reports total net revenues under `RevenuesNetOfInterestExpense`.

ExxonMobil’s successor registrant, CIK 2115436, has no Form 10-K history. Its company node retains that CIK. The financial facts and EDGAR filing URLs use predecessor Exxon Mobil Corp’s CIK 34088. [CIK overrides](../data/seed/CIK_OVERRIDES.json)

## Rebuild the data

Run from the repository root with the environment from the [README quick start](../README.md#quick-start). Set `LINKTRACE_EDGAR_UA` to a User-Agent with your actual contact information before fetching source data. These commands use separate outputs for each build.

```bash
export LINKTRACE_EDGAR_UA='LinkTrace (your-email@example.com)'
LINKTRACE_REBUILD_DIR="$(mktemp -d)"
python -m linktrace ingest --sp500 --cache-dir data/edgar-cache --years 5 \
  --store "$LINKTRACE_REBUILD_DIR/fetched-store" --manifest-out "$LINKTRACE_REBUILD_DIR/fetched-manifest.json"
python -m linktrace ingest --sp500 --offline --cache-dir data/edgar-cache --years 5 \
  --store "$LINKTRACE_REBUILD_DIR/offline-store" --manifest-out "$LINKTRACE_REBUILD_DIR/offline-manifest.json"
```

The fetch uses the network and populates `data/edgar-cache/`. With a complete cache, you can run the offline command on its own after setting `LINKTRACE_REBUILD_DIR`. The raw cache is git-ignored and excluded from the shipment. A fresh fetch can reflect changed membership and filings. The shipped store and ingestion manifest capture the reported snapshot.
