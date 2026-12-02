"""Persist report state and publish the entire Markdown document atomically."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import UTC, datetime
import fcntl
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from .graph import Graph
from .model import METRICS

SCHEMA = """
CREATE TABLE IF NOT EXISTS latest_turn (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    run_id TEXT NOT NULL,
    snapshot TEXT NOT NULL,
    answer TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    snapshot TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('queued','running','completed','failed','cancelled')),
    progress TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    answer TEXT NOT NULL,
    failure TEXT,
    markdown TEXT,
    CHECK ((state = 'completed') = (markdown IS NOT NULL))
);
"""


def timestamp():
    return datetime.now(UTC).isoformat()


def job_path(store):
    store = Path(store)
    return store.with_name(f"{store.name}-jobs.sqlite3")


class JobStore:
    def __init__(self, path, store):
        self.path = Path(path)
        self.store = store
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            yield db

    def current_snapshot(self):
        with Graph(self.store) as graph:
            return graph.snapshot()["snapshot_version"]

    def remember(self, answer):
        if answer["status"] != "answered":
            return
        with self.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO latest_turn VALUES (1, ?, ?, ?)",
                (answer["run_id"], answer["snapshot_version"], json.dumps(answer, ensure_ascii=False)),
            )

    def submit(self, run_id, snapshot):
        current_snapshot = self.current_snapshot()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            turn = db.execute("SELECT * FROM latest_turn WHERE singleton=1").fetchone()
            if not turn or run_id != turn["run_id"] or snapshot != turn["snapshot"] or snapshot != current_snapshot:
                raise ValueError("Stale run or snapshot. Run the comparison again before publishing a report.")
            job_id, now = uuid4().hex, timestamp()
            db.execute(
                """INSERT INTO jobs(id, run_id, snapshot, state, progress, created_at, updated_at, answer)
                   VALUES (?, ?, ?, 'queued', 'Waiting for report worker', ?, ?, ?)""",
                (job_id, run_id, snapshot, now, now, turn["answer"]),
            )
            return self._status(db, job_id)

    def _status(self, db, job_id):
        row = db.execute(
            """SELECT id, run_id, snapshot, state, progress, created_at, updated_at, failure
               FROM jobs WHERE id=?""", (job_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"Unknown report job: {job_id}")
        return dict(row)

    def status(self, job_id):
        with self.connect() as db:
            return self._status(db, job_id)

    def recent(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                """SELECT id, run_id, snapshot, state, progress, created_at, updated_at, failure
                   FROM jobs ORDER BY created_at DESC LIMIT 30"""
            )]

    def cancel(self, job_id):
        with self.connect() as db:
            db.execute(
                """UPDATE jobs SET state='cancelled', progress='Cancelled by request', updated_at=?
                   WHERE id=? AND state IN ('queued', 'running')""",
                (timestamp(), job_id),
            )
            return self._status(db, job_id)

    def markdown(self, job_id):
        with self.connect() as db:
            row = db.execute("SELECT markdown FROM jobs WHERE id=? AND state='completed'", (job_id,)).fetchone()
            if not row:
                raise ValueError("Published Markdown is available after the report completes.")
            return row["markdown"]

    def _claim(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY created_at LIMIT 1").fetchone()
            if row:
                db.execute(
                    "UPDATE jobs SET state='running', progress='Checking source provenance', updated_at=? WHERE id=?",
                    (timestamp(), row["id"]),
                )
            return row

    def _fail(self, job_id, reason):
        with self.connect() as db:
            db.execute(
                """UPDATE jobs SET state='failed', progress='Report failed', failure=?, updated_at=?
                   WHERE id=? AND state='running'""",
                (reason, timestamp(), job_id),
            )

    def _publish(self, job, markdown):
        if job["snapshot"] != self.current_snapshot():
            self._fail(job["id"], "The snapshot changed before publication.")
            return
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            turn = db.execute("SELECT run_id, snapshot FROM latest_turn WHERE singleton=1").fetchone()
            if not turn or job["run_id"] != turn["run_id"] or job["snapshot"] != turn["snapshot"]:
                db.execute(
                    """UPDATE jobs SET state='failed', progress='Report failed', failure=?, updated_at=?
                       WHERE id=? AND state='running'""",
                    ("The research run was superseded before publication.", timestamp(), job["id"]),
                )
            else:
                db.execute(
                    """UPDATE jobs SET state='completed', progress='Published Markdown ready', markdown=?, updated_at=?
                       WHERE id=? AND state='running'""",
                    (markdown, timestamp(), job["id"]),
                )

    def work(self, *, renderer=None):
        # The operating system releases the lock if a worker exits abruptly.
        with self.path.with_suffix(".worker").open("a") as lockfile:
            fcntl.flock(lockfile, fcntl.LOCK_EX)
            with self.connect() as db:
                db.execute(
                    """UPDATE jobs SET state='failed', progress='Report failed', failure=?, updated_at=?
                       WHERE state='running'""",
                    ("The previous worker stopped before publication.", timestamp()),
                )
            while job := self._claim():
                try:
                    answer = json.loads(job["answer"])
                    with Graph(self.store) as graph:
                        markdown = (renderer or render_markdown)(graph, answer, job["id"])
                    if not markdown.startswith("# LinkTrace research report\n") or not markdown.endswith("\n<!-- report-complete -->\n"):
                        raise ValueError("Report output is incomplete.")
                    self._publish(job, markdown)
                except (ValueError, OSError) as error:
                    self._fail(job["id"], f"Report could not be published. {error}")
                except Exception as error:
                    self._fail(job["id"], f"Report could not be published ({type(error).__name__}).")


class ReportWorker:
    def __init__(self, jobs):
        self.jobs = jobs
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="linktrace-report")


    def kick(self):
        self.pool.submit(self.jobs.work)

    def close(self):
        self.pool.shutdown(wait=True)


def md(text):
    return re.sub(r"([\\`*_{}\[\]<>#|])", r"\\\1", str(text)).replace("\n", " ").replace("\r", " ")


def render_markdown(graph, answer, job_id):
    from .retrieval import read_evidence

    snapshot = graph.snapshot()
    if snapshot["snapshot_version"] != answer["snapshot_version"]:
        raise ValueError("The report's snapshot is stale.")
    context = answer["context"]
    lines = [
        "# LinkTrace research report", "", f"Published report {job_id}", "",
        f"Run {answer['run_id']} · Snapshot {md(answer['snapshot_version'])}", "",
        "## Research question", "", md(answer["question"]), "",
        "## Coverage", "", f"Captured {snapshot['captured_at']}. Source scope: official filings.",
        f"Fiscal periods: {', '.join(f'FY{year}' for year in context['years'])}.",
        f"Companies in this report: {', '.join(md(answer['company_names'][key]) for key in answer['selected_companies'])}.",
    ]
    if answer["inherited"]:
        ranking = " → ".join(md(answer["company_names"].get(key, key)) for key in context["ranking"])
        lines.append(f"Inherited the original {METRICS[context['ranking_metric']]['label'].lower()} CAGR ranking: {ranking}.")
    lines.extend(["", "## Reported facts", "",
                  "| Company | Metric | Period | Reported value | Evidence |",
                  "| --- | --- | --- | --- | --- |"])
    refs = []
    for series in answer["financials"]["series"]:
        label = md(METRICS[series["metric_id"]]["label"])
        company = md(answer["company_names"][series["company_id"]])
        for fact in series["facts"]:
            evidence = fact["evidence_ids"]
            refs.extend(evidence)
            value = f"{fact['value_decimal']} {fact['currency']} {fact['unit']} ({fact['scope']})" if fact["status"] == "ok" else fact["status"]
            lines.append(f"| {company} | {label} | FY{fact['fiscal_period']} | {md(value)} | {'; '.join(map(md, evidence)) or '—'} |")
        change = series["changes"]["cagr"]
        if change["status"] == "ok":
            refs.extend(change["evidence_ids"])
            lines.append(f"| {company} | {label} CAGR | Selected fiscal years | {change['value_decimal']}% | "
                         f"{'; '.join(map(md, change['evidence_ids']))} |")
    lines.extend(["", "## Conclusion and claim-to-evidence map", "", md(answer["draft"]["message"]), ""])
    for claim in answer["claims"]:
        refs.extend(claim["evidence_ids"])
        lines.append(f"- **{md(claim['kind'])}** · {md(claim['text'])} "
                     f"Evidence: {', '.join(map(md, claim['evidence_ids']))}."
                     + (f" Period: {md(claim['scope_note'])}." if claim.get("scope_note") else ""))
    lines.extend(["", "## Evidence", ""])
    for ref in dict.fromkeys(refs):
        item = read_evidence(graph, ref)
        location = md(item.get("section", item["locator"]))
        lines.append(f"- **{md(ref)}** · {md(item['filing']['title'])} · {location}. <{item['source_url']}>")
    lines.extend(["", "## Gaps", ""])
    lines.extend([f"- {md(gap)}" for gap in answer["gaps"]] or ["- No gaps within the requested snapshot cells."])
    replay = answer["graph"]["query"]
    lines.extend(["", "## Cypher replay", "", "```cypher", replay["cypher"], "```", "",
                  "```json", json.dumps(replay["params"], ensure_ascii=False, indent=2), "```",
                  "", "<!-- report-complete -->", ""])
    return "\n".join(lines)
