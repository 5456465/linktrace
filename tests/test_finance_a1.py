import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fixtures import fixture_store
from linktrace.finance import growth, query_company_financials
from linktrace.graph import Graph


class FinanceAcceptance(unittest.TestCase):
    def test_a1_positive_cagr_and_zero_opening(self):
        with TemporaryDirectory() as tmp:
            with Graph(fixture_store(Path(tmp))) as graph:
                result = query_company_financials(graph, ["TEST:A", "TEST:B"], [2023, 2025], ["revenue"])
                a, b = [row["changes"]["cagr"] for row in result["series"]]
                self.assertEqual(a["value_decimal"], "10")
                self.assertEqual(a["evidence_ids"], ["E-A-2023", "E-A-2025"])
                self.assertEqual([row["value_decimal"] for row in a["inputs"]], ["100", "121"])
                self.assertEqual(a["formula_version"], "growth-1")
                self.assertEqual(b["inputs"][0]["value_decimal"], "0")
                self.assertEqual(b["status"], "not_calculable")
                self.assertIn("positive", b["reason"])
                edges = graph.query("MATCH (:Fact {fact_id: $id})-[:DERIVED_FROM]->(f:Fact) "
                                    "RETURN f.value_decimal AS value ORDER BY f.fiscal_period", id=a["fact_id"])
                self.assertEqual([row["value"] for row in edges], ["100", "121"])

    def test_yoy_to_zero_and_mismatched_currency(self):
        prior = dict(status="ok", fiscal_period=2023, value_decimal="100", unit="million",
                     currency="USD", scope="consolidated", evidence_ids=["A"])
        current = {**prior, "fiscal_period": 2024, "value_decimal": "0", "evidence_ids": ["B"]}
        self.assertEqual(growth(prior, current, method="yoy")["value_decimal"], "-100")
        mismatch = growth(prior, {**current, "currency": "EUR"}, method="yoy")
        self.assertEqual(mismatch["status"], "not_calculable")
        self.assertEqual(mismatch["evidence_ids"], ["A", "B"])
