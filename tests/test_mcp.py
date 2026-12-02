import json
from subprocess import PIPE, Popen
import sys
import unittest


class MCPClientAcceptance(unittest.TestCase):
    def test_stdio_client_uses_same_relate_tools(self):
        with Popen([sys.executable, "-m", "linktrace", "mcp"], stdin=PIPE, stdout=PIPE,
                   stderr=PIPE, encoding="utf-8") as process:
            def send(payload):
                process.stdin.write(json.dumps({"jsonrpc": "2.0", **payload}) + "\n")
                process.stdin.flush()

            def call(request_id, method, params=None):
                send({"id": request_id, "method": method, "params": params or {}})
                response = json.loads(process.stdout.readline())
                self.assertEqual(response["id"], request_id)
                return response["result"]

            version = call(1, "initialize", {
                "protocolVersion": "2025-11-25", "capabilities": {},
                "clientInfo": {"name": "acceptance-client", "version": "0.1"},
            })
            self.assertEqual(version["protocolVersion"], "2025-11-25")
            send({"method": "notifications/initialized"})
            self.assertEqual(len(call(2, "tools/list")["tools"]), 5)
            results = {}
            requests = {
                "resolve_company": {"term": "LOW"},
                "query_company_financials": {"company_ids": ["NYSE:LOW"], "years": [2023, 2025], "metrics": ["revenue"]},
                "traverse_graph": {"company_ids": ["NYSE:HD", "NYSE:LOW"]},
                "search_evidence": {"company_ids": ["NYSE:HD"], "question": "inventory", "limit": 3},
                "read_evidence": {"evidence_id": "E-hd-2025-revenue-2025"},
            }
            for request_id, (name, arguments) in enumerate(requests.items(), 3):
                result = call(request_id, "tools/call", {"name": name, "arguments": arguments})
                self.assertFalse(result["isError"])
                results[name] = result["structuredContent"]
            self.assertEqual(results["resolve_company"]["candidates"][0]["company_id"], "NYSE:LOW")
            facts = results["query_company_financials"]["series"][0]["facts"]
            self.assertEqual([fact["value_decimal"] for fact in facts], ["86377", "86286"])
            self.assertIn("PEER_OF", {edge["type"] for edge in results["traverse_graph"]["relationships"].values()})
            self.assertTrue(all(item["filing"]["company_id"] == "NYSE:HD" for item in results["search_evidence"]["hits"]))
            self.assertEqual(results["read_evidence"]["value_decimal"], "164683")
            process.stdin.close()
            self.assertEqual(process.wait(timeout=5), 0, process.stderr.read())
