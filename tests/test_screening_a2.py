import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fixtures import fixture_store
from linktrace.finance import query_company_financials, ranked_company, screen
from linktrace.graph import Graph


class ScreeningAcceptance(unittest.TestCase):
    def test_a2_page_and_follow_up_use_original_ranking(self):
        with TemporaryDirectory() as tmp:
            with Graph(fixture_store(Path(tmp), opening_b="100")) as graph:
                facts = query_company_financials(graph, ["TEST:A", "TEST:C", "TEST:B"], [2023, 2025], ["revenue"])
                first = screen(facts, "revenue", minimum_cagr="5", per_page=1)
                second = screen(facts, "revenue", minimum_cagr="5", per_page=1, page=2)
                full = screen(facts, "revenue", minimum_cagr="5")
                self.assertEqual(first["total_hits"], 2)
                self.assertEqual([item["company_id"] for item in full["missing"]], ["TEST:C"])
                self.assertEqual(first["hits"] + second["hits"], full["hits"])
                self.assertEqual(first["snapshot_version"], "fixture-1")
                self.assertEqual(ranked_company(first["ranking"], 2), "TEST:A")
