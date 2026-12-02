"""The single-user research web interface."""

from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from ..graph import Graph
from ..jobs import JobStore, ReportWorker, job_path
from ..research import ask
from ..retrieval import read_evidence
from ..traversal import traverse_graph

ASSETS = Path(__file__).parent


class Workspace:
    def __init__(self, store, jobs=None):
        self.store = store
        self.jobs = jobs
        self.turns = OrderedDict()
        self.lock = Lock()

    def turn(self, run_id):
        with self.lock:
            if run_id not in self.turns:
                raise ValueError("The comparison session expired. Run the comparison again.")
            return self.turns[run_id]

    def research(self, question, run_id=None):
        context = self.turn(run_id)["context"] if run_id else None
        result = ask(self.store, question, context=context)
        if result["status"] == "answered":
            with self.lock:
                if self.jobs:
                    self.jobs.remember(result)
                self.turns[result["run_id"]] = result
                if len(self.turns) > 50:
                    self.turns.popitem(last=False)
        return result

    def evidence(self, evidence_id):
        with Graph(self.store) as graph:
            return read_evidence(graph, evidence_id)

    def focus(self, kind, focus_id):
        with Graph(self.store) as graph:
            return traverse_graph(graph, focus_type=kind, focus_id=focus_id)


def create_app(store):
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.responses import FileResponse, JSONResponse, Response
    from fastapi.staticfiles import StaticFiles

    jobs = JobStore(job_path(store), store)
    worker = ReportWorker(jobs)
    workspace = Workspace(store, jobs)

    @asynccontextmanager
    async def lifespan(_application):
        worker.kick()
        try:
            yield
        finally:
            worker.close()

    app = FastAPI(title="LinkTrace", docs_url=None, redoc_url=None, lifespan=lifespan)

    @app.exception_handler(ValueError)
    async def invalid_request(_request: Request, error: ValueError):
        return JSONResponse({"detail": str(error)}, status_code=400)

    @app.exception_handler(TimeoutError)
    async def timed_out(_request: Request, error: TimeoutError):
        return JSONResponse({"detail": str(error)}, status_code=504)

    @app.get("/")
    def index():
        return FileResponse(ASSETS / "index.html")

    @app.post("/api/ask")
    def ask_question(body: dict):
        if body.get("run_id") is not None and not isinstance(body["run_id"], str):
            raise HTTPException(422, "The prior run ID must be text.")
        return workspace.research(body.get("question"), body.get("run_id"))

    @app.get("/api/evidence/{evidence_id}")
    def evidence(evidence_id: str):
        return workspace.evidence(evidence_id)

    @app.get("/api/graph/{kind}/{focus_id}")
    def focus(kind: str, focus_id: str):
        return workspace.focus(kind, focus_id)

    @app.get("/api/reports")
    def reports():
        return jobs.recent()

    @app.post("/api/reports", status_code=202)
    def create_report(body: dict):
        run_id, snapshot = body.get("run_id"), body.get("snapshot_version")
        if not isinstance(run_id, str) or not isinstance(snapshot, str):
            raise HTTPException(422, "The run ID and snapshot version must be text.")
        job = jobs.submit(run_id, snapshot)
        worker.kick()
        return job

    @app.post("/api/reports/{job_id}/cancel")
    def cancel_report(job_id: str):
        return jobs.cancel(job_id)

    @app.get("/api/reports/{job_id}/markdown")
    def markdown(job_id: str):
        try:
            report = jobs.markdown(job_id)
        except ValueError as error:
            raise HTTPException(409, str(error)) from None
        return Response(report, media_type="text/markdown",
                        headers={"Content-Disposition": f'attachment; filename="linktrace-{job_id}.md"'})

    app.mount("/static", StaticFiles(directory=ASSETS / "static"), name="static")
    return app
