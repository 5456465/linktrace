# LinkTrace demo script

Target duration **1:55**. Start the web app using the keyed setup in the README. Keep the key-entry shell outside the recording. Confirm the app reports a reviewed conclusion before recording the keyed portion. [Setup](../README.md)

| Time | Show on screen | Narration |
| --- | --- | --- |
| 0:00–0:12 | LinkTrace and the prefilled research question | “When an analyst compares two companies, every reported number should lead back to its filing. LinkTrace keeps that trail open.” |
| 0:12–0:39 | Run the prefilled question. Hold on the financial table and conclusion. | “I’m comparing Home Depot and Lowe’s on revenue and operating cash flow, FY2023 versus FY2025. The figures come from their consolidated SEC statements. The conclusion cites the filings, and the cash-flow commentary shows the period it actually explains.” |
| 0:39–1:04 | Select Home Depot’s FY2025 revenue. Open the original SEC filing. Return and expand **Cypher and parameters**. | “This value opens the evidence row and its original filing. The same Cypher retrieves the company, filing, and reported fact, and joins the two companies as peers.” |
| 1:04–1:24 | Select Marvin R. Ellison in the graph, then use **Ask about the second company**. | “Marvin Ellison connects Lowe’s annual report to an earlier Home Depot disclosure. The follow-up keeps the original revenue growth ranking and selects Lowe’s, using official filings.” |
| 1:24–1:46 | Submit the follow-up under **Deep reports**. Open the completed report and show its evidence map and gaps. | “The report records its scope and citations. I can reopen the published Markdown after the app restarts.” |
| 1:46–1:55 | Show `python -m linktrace graph inspect` in a terminal and the two company names. | “The Relate directory store ships with the project, so you can inspect it and reproduce the comparison locally.” |

The prefilled question is “Compare Home Depot and Lowe’s on revenue and operating cash flow, FY2023 vs FY2025. Explain the difference using official filings.”

Capture three screenshots from that run. Use the populated **Reported financials** section, the **Evidence graph** with the shared-person connections and Cypher panel open, and the **Evidence inspector** after clicking **164,683**. Keep the evidence title and SEC link visible. Use the [capture script](../scripts/capture_demo.py) with a running local web app, Python Playwright, and its Chromium browser. Save the video or demo link where judges can open it without a login or payment.
