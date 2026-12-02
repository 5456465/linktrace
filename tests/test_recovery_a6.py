import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch

from fixtures import fixture_source
from linktrace.graph import Graph
from linktrace.jobs import JobStore, render_markdown
from linktrace.llm import KEY_VARIABLE
from linktrace.model import DEFAULT_STORE
from linktrace.research import CANONICAL_QUESTION, FOLLOW_UP, ask
from linktrace.seed import seed


class RecoveryAcceptance(unittest.TestCase):
    def test_a6_checkpoint_resumes_idempotently(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = fixture_source(root / "fixture")
            store = root / "store"

            def interrupt(stage):
                if stage == "evidence":
                    raise InterruptedError("Injected importer interruption")

            with self.assertRaises(InterruptedError):
                seed(store, source, after_stage=interrupt)
            with Graph(store) as graph:
                self.assertEqual(graph.snapshot(complete=False)["stage"], "evidence")
                self.assertEqual(graph.inspect()["nodes"]["Evidence"], 5)
                self.assertNotIn("Fact", graph.inspect()["nodes"])
            recovered = seed(store, source)
            self.assertEqual(recovered, seed(store, source))
            self.assertEqual(recovered["nodes"]["Evidence"], 5)

    def test_a6_stale_confirmation_and_running_job_cancellation(self):
        with TemporaryDirectory() as tmp, patch.dict("os.environ", {KEY_VARIABLE: ""}):
            jobs = JobStore(Path(tmp) / "jobs.sqlite3", DEFAULT_STORE)
            answer = ask(DEFAULT_STORE, CANONICAL_QUESTION)
            follow = ask(DEFAULT_STORE, FOLLOW_UP, context=answer["context"])
            jobs.remember(answer)
            jobs.remember(follow)
            with self.assertRaisesRegex(ValueError, "Stale"):
                jobs.submit(answer["run_id"], answer["snapshot_version"])
            with self.assertRaisesRegex(ValueError, "Stale"):
                jobs.submit(follow["run_id"], "obsolete-snapshot")
            job = jobs.submit(follow["run_id"], follow["snapshot_version"])
            self.assertEqual(job["state"], "queued")
            started, release = Event(), Event()

            def pause(graph, report, job_id):
                started.set()
                if not release.wait(3):
                    raise TimeoutError("Test worker release timed out")
                return render_markdown(graph, report, job_id)

            thread = Thread(target=jobs.work, kwargs={"renderer": pause}, daemon=True)
            thread.start()
            try:
                self.assertTrue(started.wait(3))
                self.assertEqual(jobs.status(job["id"])["state"], "running")
                self.assertEqual(jobs.cancel(job["id"])["state"], "cancelled")
            finally:
                release.set()
                thread.join(timeout=3)
            self.assertEqual(jobs.status(job["id"])["state"], "cancelled")
            with self.assertRaisesRegex(ValueError, "after the report completes"):
                jobs.markdown(job["id"])
