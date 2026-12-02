import unittest
from unittest.mock import patch

from linktrace.llm import KEY_VARIABLE
from linktrace.model import DEFAULT_STORE
from linktrace.research import CANONICAL_QUESTION, FOLLOW_UP, ask
from linktrace.web import Workspace


class ResearchFlow(unittest.TestCase):
    def test_web_workspace_and_cli_service_share_no_key_research(self):
        with patch.dict("os.environ", {KEY_VARIABLE: ""}):
            workspace = Workspace(DEFAULT_STORE)
            answer = workspace.research(CANONICAL_QUESTION)
            follow = workspace.research(FOLLOW_UP, answer["run_id"])
            reference = answer["financials"]["series"][0]["facts"][0]["evidence_ids"][0]
            self.assertEqual(workspace.evidence(reference)["evidence_id"], reference)
            self.assertEqual(follow["selected_companies"], ["NYSE:LOW"])
            self.assertEqual(answer["context"], follow["context"])
            self.assertTrue(follow["inherited"])
            self.assertIn("needs a key", answer["draft"]["message"])
            self.assertEqual(workspace.focus("person", "person-marvin-ellison")["nodes"][0]["kind"], "Company")
            self.assertEqual(ask(DEFAULT_STORE, "Compare Lowe’s and Home Depot revenue")["clarification"]["code"], "fiscal_years")
            self.assertEqual(ask(DEFAULT_STORE, "Compare Lowe’s vs unknown on revenue FY2023 FY2025")["status"], "clarification")
            self.assertEqual(ask(DEFAULT_STORE, FOLLOW_UP)["clarification"]["code"], "missing_context")

    def test_conclusion_mock_returns_only_approved_statement(self):
        class Drafter:
            configured = True

            def draft(self, question, approved, timeout):
                self.last_timeout = timeout
                return [{**approved[0], "text": "Impossible unsupported number 123456."}, approved[-1]]

        drafter = Drafter()
        result = ask(DEFAULT_STORE, CANONICAL_QUESTION, drafter=drafter)
        self.assertEqual(result["draft"]["state"], "drafted")
        self.assertEqual(len(result["claims"]), 1)
        self.assertNotIn("123456", result["claims"][0]["text"])
        self.assertTrue(any("verified statement" in gap for gap in result["gaps"]))
        self.assertLessEqual(drafter.last_timeout, 20)
