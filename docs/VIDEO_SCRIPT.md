# LinkTrace demo script v2

Target duration **1:55**. Hard cap **2:00**. Run each shot once before recording.

From the repository root, launch the web app using Zhipu GLM. Keep the key-entry shell off-screen. Use this setup in Windows PowerShell, or follow the Bash commands in the README.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "$PWD\src"
$env:LINKTRACE_LLM_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
$env:LINKTRACE_LLM_MODEL = "glm-5.3-flash"
$env:LINKTRACE_LLM_API_STYLE = "chat"
$secureKey = Read-Host 'GLM API key' -AsSecureString
$plainKey = [System.Net.NetworkCredential]::new('', $secureKey).Password
[Environment]::SetEnvironmentVariable('LINKTRACE_LLM_API_KEY', $plainKey, 'Process')
.venv\Scripts\python.exe -m linktrace serve
```

Open [LinkTrace](http://127.0.0.1:8765) in the browser. [README quick start and keyed setup](../README.md)

| Time | Show | Narration |
| --- | --- | --- |
| 0:00–0:10 | LinkTrace home; coverage line | "LinkTrace answers company questions where every number leads back to its SEC filing. It now covers 502 S&P 500 companies over five fiscal years — 478 with complete data, the rest reported honestly." |
| 0:10–0:35 | Ask: "Compare Apple and Microsoft on revenue and operating cash flow, FY2023 vs FY2025." Hold on table + conclusion (live GLM pass 2026-12-03: revenue CAGR 4.20% vs 15.30%) | "Neither company was hand-seeded. The figures come from their XBRL filings on EDGAR, the growth rates are computed in code, and the conclusion cites the filings it used. Comparisons run by fiscal-year label, and every evidence card shows the exact period behind the number." |
| 0:35–0:55 | Click one value → evidence card → open original SEC filing | "Every value opens its evidence: the XBRL concept, the reporting period, the accession number, and the original filing on sec.gov." |
| 0:55–1:15 | Switch to the Home Depot / Lowe's comparison. In the evidence graph, show sector peers and expand Cypher + parameters. | "The graph knows these are retail peers through their GICS sub-industry, and the same Cypher that found them is shown for replay." |
| 1:15–1:35 | Home Depot / Lowe's graph: Marvin Ellison path; publish deep report | "A curated layer adds what structured data cannot: filing excerpts and people. Marvin Ellison links Lowe's to an earlier Home Depot disclosure, and the report publishes with its evidence map and gaps." |
| 1:35–1:55 | Terminal: `python -m linktrace graph inspect --summary` | "The Relate store ships with the project — 12,892 nodes, 22,234 relationships — so judges can inspect it and reproduce every comparison locally. Where a filing lacks a standard concept, LinkTrace says so instead of guessing." |

Fallback if the Apple/Microsoft shot misbehaves on recording day: use
Walmart vs Target FY2022–FY2025 (verified: revenue CAGR 5.94% vs
−1.34%) with the fiscal-label sentence above, or fall back to the
original HD/LOW script and add one coverage sentence at 0:00. Do not
narrate a capability that did not run on screen. Note: Walmart FY2025
(2024-02-01–2025-01-31) and Target FY2025 (2025-02-02–2026-01-31) are
offset by a year — never describe that pair as the same calendar
period.

For the Home Depot / Lowe’s shots, ask “Compare Home Depot and Lowe's on revenue and operating cash flow, FY2023 vs FY2025. Explain the difference using official filings.” Select Marvin R. Ellison in the graph. Under **Deep reports**, submit the research run and open the completed report.

For the full Home Depot / Lowe’s fallback, use that question at 0:12. Open Home Depot’s FY2025 revenue evidence and show the Cypher replay at 0:39. Select Marvin Ellison and ask about the second company at 1:04, open the deep report at 1:24, and show the terminal inspection at 1:46.
