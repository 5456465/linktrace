# Source manifest

## Tier 1 XBRL snapshot

Snapshot `sec-sp500-20261202-v2` records constituent provenance, source and SEC company-facts payload hashes, and per-company coverage. The CIK override links ExxonMobil’s successor registrant to its predecessor’s filing history. [Ingestion manifest](INGESTION_MANIFEST.json) · [CIK overrides](CIK_OVERRIDES.json) · [Coverage and methodology](../../docs/COVERAGE.md)

## Tier 2 curated excerpts

Snapshot `sec-hd-low-20261128-v1`. Home Depot (NYSE: HD) and Lowe’s (NYSE: LOW) are listed home-improvement retailers with English SEC annual filings and consolidated USD financials.

| Original SEC filing | Filed | Captured (UTC date) | Local evidence capture | Capture SHA-256 | Original file SHA-256 |
| --- | --- | --- | --- | --- | --- |
| [Home Depot FY2025 Form 10-K](https://www.sec.gov/Archives/edgar/data/354950/000162828026019436/hd-20260201.htm) | 2026-03-18 | 2026-11-28 | `excerpts/hd-2025.json` | `fe86987dbee5ac80041b35ab1aa419cefbe580102eeea32da9975c86c3b1d5ca` | `22d88ff79fe8a859e8b538cbd6988d0fc06ad8457f81c790c540d1466dbd243f` |
| [Lowe’s FY2025 Form 10-K](https://www.sec.gov/Archives/edgar/data/60667/000006066726000029/low-20260130.htm) | 2026-03-23 | 2026-11-28 | `excerpts/low-2025.json` | `19ecff4b35fc966851655d322f762b974f455d18ba8beb73c1863dd587dc9f11` | `6f12b49a572beb30b1e51bd52a64dddf726eb31d399f124f80429f934ffa2961` |
| [Home Depot 2014 Form 8-K](https://www.sec.gov/Archives/edgar/data/354950/000035495014000038/hd_8kx10102014.htm) | 2014-10-13 | 2026-11-28 | `excerpts/hd-2014.json` | `61eaaf60a096cc520fc27499c9b0e0bebbc212cd3bcddfb83f0b1f96b21059ce` | `406c7ebba69a7d6a7e0b050b3afdc6620f7da892cd2ae8f65bee3c4025fee5cd` |

Capture hashes cover the UTF-8 evidence captures shipped here. The coordinator downloaded the original SEC HTML files from EDGAR on 2026-11-28 and computed the original-file hashes. The source links resolve to SEC EDGAR. Exhibit graphics, logos, complete filings and personal details are excluded. The entries in this snapshot are transcribed financial facts, official professional roles and original paraphrases of public disclosures. Source titles and standard line-item names identify the filings and rows.

## Coverage and limitations

All 12 cells are populated across FY2023, FY2024 and FY2025. Revenue maps to consolidated net sales and operating cash flow maps to net cash provided by operating activities. Both are USD millions. Each FY2025 Form 10-K supplies all three fiscal years from its comparative consolidated statements. Home Depot closes FY2023 on January 28, 2024 and FY2025 on February 1, 2026. Lowe’s closes FY2023 on February 2, 2024 and FY2025 on January 30, 2026. Home Depot’s FY2024 ran from January 29, 2024 to February 2, 2025. Lowe’s FY2024 ran from February 3, 2024 to January 31, 2025. Fiscal-year labels are issuer labels. The cutoff dates differ.

The narrative on operating cash flow explains FY2025 relative to FY2024. A full causal decomposition of the FY2023–FY2025 change is outside the snapshot. The historical Home Depot 8-K supplies evidence for Ellison’s departure and Roseborough’s signature. Home Depot’s FY2025 Form 10-K documents the GMS acquisition. There are no captured filing amendments. Source locators use HTML document sections and best-effort text fragments. For PDFs, a stale exact-coordinate locator falls back to a verified page for the same hash, then to the document if the page mapping is unverified.
