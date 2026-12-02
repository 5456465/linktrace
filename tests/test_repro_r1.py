import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from linktrace.llm import KEY_VARIABLE, MODEL
from linktrace.model import DEFAULT_STORE
from linktrace.research import CANONICAL_QUESTION, FOLLOW_UP, ask


class ReproAcceptance(unittest.TestCase):
    def test_r1_copied_store_has_no_key_deterministic_results(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / "data/relate-store"
            shutil.copytree(DEFAULT_STORE, store, ignore=shutil.ignore_patterns(".cypherlite.writer"))
            environment = {**os.environ, "PYTHONPATH": str(Path("src").resolve())}
            environment.pop(KEY_VARIABLE, None)

            def run(*args):
                result = subprocess.run(
                    [sys.executable, "-m", "linktrace", *args, "--store", str(store)],
                    cwd=root, env=environment, check=True, capture_output=True, text=True, timeout=15,
                )
                return json.loads(result.stdout)

            self.assertEqual(run("graph", "inspect"), run("graph", "inspect"))
            answer = run("ask", "--json", CANONICAL_QUESTION)
            self.assertEqual(answer["draft"]["state"], "needs_key")
            self.assertEqual(len(answer["financials"]["series"]), 4)
            first = answer["financials"]["series"][0]["facts"][0]
            evidence = run("evidence", first["evidence_ids"][0])
            self.assertEqual(evidence["value_decimal"], first["value_decimal"])
            path = root / "answer.json"
            path.write_text(json.dumps(answer))
            self.assertEqual(run("graph", "replay", str(path)), answer["graph"])
            report = run("report", "submit", "--queue-only", "--run-id", answer["run_id"],
                         "--snapshot", answer["snapshot_version"])
            self.assertEqual(report["state"], "queued")
            run("report", "work")
            self.assertEqual(run("report", "status", report["id"])["state"], "completed")

    def test_r1_keyed_adapter_contract_with_stubbed_sdk(self):
        requests = []

        class Client:
            def __init__(self, **options):
                self.responses = self
                self.options = options

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                pass

            def create(self, **request):
                requests.append(request)
                payload = json.loads(request["input"])
                result = {"conclusion": payload["claims"][:2]} if "claims" in payload else {
                    "intent": "compare", "metrics": ["revenue"]
                }
                return SimpleNamespace(status="completed", output_text=json.dumps(result))

        with patch.dict("os.environ", {KEY_VARIABLE: "test-runtime-value"}):
            with patch.dict(sys.modules, {"openai": SimpleNamespace(OpenAI=Client)}):
                result = ask(DEFAULT_STORE, "Compare Home Depot and Lowe’s on top line, FY2023 vs FY2025.")
        self.assertEqual(result["draft"]["state"], "drafted")
        self.assertEqual(result["context"]["metrics"], ["revenue"])
        self.assertTrue(result["claims"])
        self.assertEqual([request["model"] for request in requests], [MODEL, MODEL])
        self.assertTrue(all(request["text"]["format"]["strict"] for request in requests))
        self.assertTrue(all(request["store"] is False for request in requests))

    @unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("httpx"),
                         "FastAPI and HTTPX are needed for the ASGI transport test")
    def test_r1_web_transport(self):
        from fastapi.testclient import TestClient

        from linktrace.web import create_app

        with TemporaryDirectory() as tmp, patch.dict("os.environ", {KEY_VARIABLE: ""}):
            store = Path(tmp) / "store"
            shutil.copytree(DEFAULT_STORE, store, ignore=shutil.ignore_patterns(".cypherlite.writer"))
            with TestClient(create_app(store)) as client:
                self.assertIn('id="ask-form"', client.get("/").text)
                self.assertEqual(client.get("/static/app.js").status_code, 200)
                result = client.post("/api/ask", json={"question": CANONICAL_QUESTION}).json()
                self.assertEqual(result["draft"]["state"], "needs_key")
                self.assertEqual(client.get("/api/evidence/E-hd-2025-revenue-2025").json()["value_decimal"], "164683")
                self.assertEqual(client.get("/api/graph/person/person-marvin-ellison").status_code, 200)
                follow = client.post("/api/ask", json={"question": FOLLOW_UP, "run_id": result["run_id"]}).json()
                self.assertEqual(follow["selected_companies"], ["NYSE:LOW"])
                queued = client.post("/api/reports", json={"run_id": follow["run_id"],
                                     "snapshot_version": follow["snapshot_version"]})
                self.assertEqual(queued.status_code, 202)
                self.assertIn(queued.json()["id"], {row["id"] for row in client.get("/api/reports").json()})
