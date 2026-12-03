"""Own a thread-affine Relate connection for each operation."""

from contextlib import contextmanager
from pathlib import Path
from time import monotonic

import relate

from .model import NODE_KEYS, RELATIONSHIPS


class Graph:
    def __init__(self, path, *, read_only=True, deadline=None):
        if str(path) == ":memory:" or Path(path).suffix == ".rl":
            raise ValueError("LinkTrace requires a persistent directory store")
        path = Path(path)
        if read_only and not (path / "manifest.json").is_file():
            raise ValueError(f"Store missing at {path}. Run linktrace seed first.")
        if not read_only:
            path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = relate.connect(str(path), read_only=read_only)
        self.deadline = deadline

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.connection.close()

    def query(self, cypher, **params):
        if self.deadline is not None:
            remaining = self.deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError("The research turn reached its 60-second budget.")
            self.connection.statement_timeout = min(remaining, 3)
        return self.connection.execute(cypher, params).data()

    def write(self, cypher, **params):
        self.connection.execute(cypher, params).consume()

    @contextmanager
    def transaction(self):
        self.connection.autocommit = False
        try:
            yield
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise
        finally:
            self.connection.autocommit = True

    def node(self, label, props):
        key = NODE_KEYS[label]
        self.write(
            f"MERGE (n:{label} {{{key}: $id}}) SET n += $props",
            id=props[key], props=props,
        )

    def edge(self, rel, source_label, source_id, target_label, target_id, props=None):
        if (source_label, target_label) not in RELATIONSHIPS[rel]:
            raise ValueError(f"Invalid endpoints for {rel}")
        source_key, target_key = NODE_KEYS[source_label], NODE_KEYS[target_label]
        rows = self.query(
            f"MATCH (a:{source_label} {{{source_key}: $source}}), "
            f"(b:{target_label} {{{target_key}: $target}}) "
            f"MERGE (a)-[r:{rel}]->(b) SET r += $props RETURN count(r) AS total",
            source=source_id, target=target_id, props=props or {},
        )
        if rows[0]["total"] != 1:
            raise ValueError(f"Could not link {source_id} to {target_id}")

    def inspect(self, *, summary=False):
        nodes = self.query(
            "MATCH (n) UNWIND labels(n) AS type RETURN type, count(*) AS total ORDER BY type"
        )
        edges = self.query(
            "MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS total ORDER BY type"
        )
        inspection = {
            "nodes": {r["type"]: r["total"] for r in nodes},
            "relationships": {r["type"]: r["total"] for r in edges},
        }
        company_query = "MATCH (c:Company) RETURN c.company_id AS company_id, c.name AS name ORDER BY name"
        if summary:
            inspection.update(
                companies_total=inspection["nodes"].get("Company", 0),
                companies_sample=self.query(company_query + " LIMIT 10"),
                note="Run graph inspect without --summary for the full company list.",
            )
        else:
            inspection["companies"] = self.query(company_query + " LIMIT 1000")
        return inspection

    def snapshot(self, *, complete=True):
        rows = self.query("MATCH (s:Snapshot) RETURN properties(s) AS snapshot LIMIT 1")
        snapshot = rows[0]["snapshot"] if rows else None
        if complete and (snapshot is None or snapshot["stage"] != "complete"):
            raise ValueError("Snapshot import incomplete. Run linktrace seed.")
        return snapshot
