import unittest

from linktrace.graph import Graph
from linktrace.model import DEFAULT_STORE
from linktrace.retrieval import search_evidence
from linktrace.traversal import describe_paths, traverse_graph


class GraphAcceptance(unittest.TestCase):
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
