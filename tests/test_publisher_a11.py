import unittest

from linktrace.graph import Graph
from linktrace.model import DEFAULT_STORE
from linktrace.publisher import publish_claims


class PublisherAcceptance(unittest.TestCase):
    def test_a11_rejects_inaccessible_out_of_scope_and_unsupported_numbers(self):
        evidence_id = "E-hd-2025-revenue-2025"
        with Graph(DEFAULT_STORE) as graph:
            snapshot = graph.snapshot()["snapshot_version"]
            (fact,) = graph.query(
                "MATCH (:Company {company_id: 'NYSE:HD'})-[:FILES]->(:Filing)-[:CONTAINS]->"
                "(f:Fact {company_id: 'NYSE:HD', fiscal_period: 2025, "
                "metric_id: 'revenue', snapshot_version: $snapshot}) "
                "RETURN f.fact_id AS fact_id LIMIT 2",
                snapshot=snapshot,
            )
            canonical = dict(claim_id="verified", kind="fact", evidence_ids=[evidence_id],
                             text="Home Depot FY2025 net sales were USD 164683 million.",
                             numeric_facts={fact["fact_id"]: "164683"})
            missing_fact = {**canonical, "claim_id": "missing_fact", "text": "Net sales were 99.",
                            "numeric_facts": {"missing-fact": "99"}}
            inaccessible = {**canonical, "evidence_ids": ["E-does-not-exist"]}
            out_of_scope = {**canonical, "text": "A different retailer is going out of business."}
            verified, gaps = publish_claims(
                graph, [inaccessible, out_of_scope, missing_fact, canonical],
                {"verified": canonical, "missing_fact": missing_fact}, scope={evidence_id},
                snapshot=snapshot,
            )
        self.assertEqual(verified, [canonical])
        self.assertEqual(len(gaps), 3)
        self.assertTrue(any("no matching Fact" in gap for gap in gaps))
        self.assertNotIn("99", "\n".join(gaps))

    def test_a11_partial_output_is_unavailable_and_completed_markdown_survives_reopening(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        from linktrace.jobs import JobStore
        from linktrace.llm import KEY_VARIABLE
        from linktrace.research import CANONICAL_QUESTION, ask

        with TemporaryDirectory() as tmp, patch.dict("os.environ", {KEY_VARIABLE: ""}):
            path = Path(tmp) / "reports.sqlite3"
            jobs = JobStore(path, DEFAULT_STORE)
            answer = ask(DEFAULT_STORE, CANONICAL_QUESTION)
            jobs.remember(answer)
            run, snapshot = answer["run_id"], answer["snapshot_version"]
            partial = jobs.submit(run, snapshot)
            jobs.work(renderer=lambda *_: "# LinkTrace research report\n\nPartial draft")
            self.assertEqual(jobs.status(partial["id"])["state"], "failed")
            self.assertIn("incomplete", jobs.status(partial["id"])["failure"])
            with self.assertRaises(ValueError):
                jobs.markdown(partial["id"])
            complete = jobs.submit(run, snapshot)
            jobs.work()
            reopened = JobStore(path, DEFAULT_STORE)
            markdown = reopened.markdown(complete["id"])
            self.assertTrue(markdown.startswith("# LinkTrace research report\n"))
            self.assertIn("https://www.sec.gov/Archives/edgar", markdown)
            self.assertIn("## Conclusion and claim-to-evidence map", markdown)
            self.assertIn("## Gaps", markdown)
            self.assertNotIn("Partial draft", markdown)
