import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from linktrace.__main__ import main
from linktrace.graph import Graph
from linktrace.model import DEFAULT_STORE
from linktrace.retrieval import search_evidence
from linktrace.traversal import describe_paths, traverse_graph


class GraphAcceptance(unittest.TestCase):
    def test_inspect_summary_returns_counts_and_company_sample(self):
        with Graph(DEFAULT_STORE) as graph:
            result = graph.inspect(summary=True)

        self.assertEqual(result["companies_total"], 502)
        self.assertEqual(result["companies_total"], result["nodes"]["Company"])
        self.assertTrue(result["relationships"])
        self.assertEqual(len(result["companies_sample"]), 10)
        self.assertNotIn("companies", result)
        self.assertIn("without --summary", result["note"])

    def test_inspect_defaults_to_full_company_list(self):
        with Graph(DEFAULT_STORE) as graph:
            result = graph.inspect()

        self.assertEqual(set(result), {"nodes", "relationships", "companies"})
        self.assertEqual(len(result["companies"]), result["nodes"]["Company"])
        self.assertEqual(len(result["companies"]), 502)

    def test_cli_graph_inspect_summary(self):
        stdout = StringIO()
        with patch("sys.argv", ["linktrace", "graph", "inspect", "--summary"]), redirect_stdout(stdout):
            main()

        result = json.loads(stdout.getvalue())
        self.assertEqual(result["companies_total"], 502)
        self.assertIn("companies_sample", result)
        self.assertNotIn("companies", result)

    def test_g1_named_path_and_replay(self):
        with Graph(DEFAULT_STORE) as graph:
            result = traverse_graph(graph, ["NYSE:HD", "NYSE:LOW"], [2023, 2025])
        with Graph(DEFAULT_STORE) as graph:
            query = result["query"]
            replay = describe_paths(graph.query(query["cypher"], **query["params"]), query)
        self.assertEqual(result, replay)
        self.assertEqual({path["nodes"][0] for path in result["paths"] if path["name"] == "reported facts"},
                         {"NYSE:HD", "NYSE:LOW"})
        self.assertEqual({edge["type"] for edge in result["relationships"].values()} &
                         {"FILES", "CONTAINS", "PEER_OF"}, {"FILES", "CONTAINS", "PEER_OF"})

    def test_g2_shared_person_and_scoped_hybrid(self):
        with Graph(DEFAULT_STORE) as graph:
            result = traverse_graph(graph, focus_type="person", focus_id="person-marvin-ellison")
            mentioned = {tuple(path["nodes"][:2]) for path in result["paths"] if path["name"] == "person mentioned"}
            self.assertEqual(mentioned, {("NYSE:HD", "sec-0000354950-14-000038"),
                                          ("NYSE:LOW", "sec-0000060667-26-000029")})
            evidence = search_evidence(graph, "Ellison role stores", result, verify_vector=True)
            self.assertTrue(evidence["vector_check"])
            self.assertEqual({item["evidence_id"] for item in evidence["hits"]},
                             {"E-hd-2014-ellison", "E-low-2025-ellison"})
