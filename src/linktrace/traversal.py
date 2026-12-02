"""Named, parameterized Cypher paths used by every entry point."""

from .model import NODE_KEYS

RETURN_PATH = " RETURN $path_name AS name, nodes(p) AS nodes, relationships(p) AS edges"
COMPANIES_QUERY = "MATCH (c:Company) RETURN properties(c) AS company ORDER BY c.company_id LIMIT 1000"
COMPARE_PATHS = [
    ("reported facts", """MATCH p=(c:Company)-[:FILES]->(f:Filing)-[:CONTAINS]->(n:Fact)
WHERE c.company_id IN $companies AND n.fiscal_period IN $years
  AND n.metric_id IN $metrics AND n.snapshot_version = $snapshot AND n.formula_version = 'reported-1'
  AND n.company_id = c.company_id"""),
    ("peer", """MATCH p=(a:Company)-[:PEER_OF]->(b:Company)
WHERE a.company_id IN $companies AND b.company_id IN $context_companies"""),
    ("peer", """MATCH p=(a:Company)-[:PEER_OF]->(b:Company)
WHERE b.company_id IN $companies AND a.company_id IN $context_companies"""),
    ("filing evidence", """MATCH p=(c:Company)-[:FILES]->(f:Filing)-[:CONTAINS]->(e:Evidence)
WHERE c.company_id IN $companies
  AND ((e.company_id IS NULL AND f.company_id = c.company_id
        AND (e.fiscal_period IS NULL OR e.fiscal_period IN $years))
       OR (e.company_id = c.company_id AND e.fiscal_period IN $years))"""),
    ("person mentioned", """MATCH p=(c:Company)-[:FILES]->(f:Filing)-[:MENTIONS]->(n:Person)
WHERE c.company_id IN $companies"""),
    ("topic", """MATCH p=(c:Company)-[:FILES]->(f:Filing)-[:ABOUT]->(n:Topic)
WHERE c.company_id IN $companies AND f.fiscal_period IN $years"""),
    ("sector", "MATCH p=(c:Company)-[:ABOUT]->(n:Topic) WHERE c.company_id IN $companies"),
    ("event", """MATCH p=(c:Company)-[:PARTICIPATES_IN]->(n:Event)
WHERE c.company_id IN $companies"""),
]
FOCUS_PATHS = {
    "person": [
        ("person mentioned", "MATCH p=(c:Company)-[:FILES]->(f:Filing)-[:MENTIONS]->(n:Person) WHERE n.person_id = $focus"),
        ("person evidence", """MATCH (f:Filing)-[:MENTIONS]->(n:Person)
MATCH p=(c:Company)-[:FILES]->(f)-[:CONTAINS]->(e:Evidence)
WHERE n.person_id = $focus AND e.person_id = $focus"""),
        ("executive role", "MATCH p=(n:Person)-[:HOLDS_ROLE]->(c:Company) WHERE n.person_id = $focus"),
        ("person event", "MATCH p=(n:Person)-[:PARTICIPATES_IN]->(v:Event) WHERE n.person_id = $focus"),
    ],
    "event": [
        ("event participant", "MATCH p=(c:Company)-[:PARTICIPATES_IN]->(n:Event) WHERE n.event_id = $focus"),
        ("event participant", "MATCH p=(n:Person)-[:PARTICIPATES_IN]->(v:Event) WHERE v.event_id = $focus"),
        ("event mention", "MATCH p=(n:Event)-[:MENTIONS]->(v:Person) WHERE n.event_id = $focus"),
        ("event evidence", """MATCH (c:Company)-[:PARTICIPATES_IN]->(n:Event)
MATCH p=(c)-[:FILES]->(f:Filing)-[:CONTAINS]->(e:Evidence)
WHERE n.event_id = $focus AND e.evidence_id = n.evidence_id"""),
    ],
    "topic": [
        ("topic company", "MATCH p=(c:Company)-[:ABOUT]->(n:Topic) WHERE n.topic_id = $focus"),
        ("topic", "MATCH p=(c:Company)-[:FILES]->(f:Filing)-[:ABOUT]->(n:Topic) WHERE n.topic_id = $focus"),
        ("topic evidence", """MATCH p=(c:Company)-[:FILES]->(f:Filing)-[:CONTAINS]->(e:Evidence)-[:ABOUT]->(n:Topic)
WHERE n.topic_id = $focus"""),
    ],
}


def company_ticker(company):
    return company.get("ticker") or company["company_id"].partition(":")[2]


def resolve_company(graph, term):
    def normal(text):
        return text.casefold().replace("’", "'").strip()
    needle = normal(term)
    companies = [row["company"] for row in graph.query(COMPANIES_QUERY)]
    exact = [
        company for company in companies
        if needle in {normal(text) for text in [
            company["company_id"], company["name"], *company.get("aliases", []),
            *company.get("exact_aliases", []), company_ticker(company),
        ] if text}
    ]
    candidates = exact or [c for c in companies if needle and needle in normal(c["name"])]
    status = "resolved" if len(candidates) == 1 else "ambiguous" if candidates else "unknown"
    return {"status": status, "term": term, "candidates": candidates}


def traverse_graph(graph, company_ids=None, years=None, metrics=None, *, focus_type=None, focus_id=None,
                   context_companies=None):
    snapshot = graph.snapshot()
    if focus_type:
        if focus_type not in FOCUS_PATHS or not focus_id:
            raise ValueError("Choose an existing person, event, or topic ID.")
        patterns, params = FOCUS_PATHS[focus_type], {"focus": focus_id}
    else:
        patterns = COMPARE_PATHS
        params = {"companies": company_ids, "context_companies": context_companies or company_ids,
                  "years": years or snapshot["years"], "metrics": metrics or snapshot["metrics"],
                  "snapshot": snapshot["snapshot_version"]}
        if not company_ids:
            raise ValueError("A comparison path needs at least one company.")
    branches = []
    for i, (name, pattern) in enumerate(patterns):
        param = f"path{i}"
        params[param] = name
        branches.append(pattern + RETURN_PATH.replace("$path_name", f"${param}") + " LIMIT 100")
    cypher = "\nUNION\n".join(branches)
    return describe_paths(graph.query(cypher, **params), {"cypher": cypher, "params": params})


def describe_paths(rows, replay):
    nodes, edges, paths = {}, {}, []
    for row in rows:
        path_ids = []
        for node in row["nodes"]:
            label = node.labels[0]
            props = {k: v for k, v in node.properties.items() if k != "embedding"}
            key = props[NODE_KEYS[label]]
            nodes[node.id] = {**props, "id": key, "kind": label}
            path_ids.append(key)
        path_edges = []
        for edge in row["edges"]:
            item = {"source": nodes[edge.start_node]["id"], "target": nodes[edge.end_node]["id"],
                    "type": edge.type, "properties": edge.properties}
            key = str(edge.id)
            edges[key] = item
            path_edges.append(key)
        paths.append({"name": row["name"], "nodes": path_ids, "edges": path_edges})
    return {"nodes": sorted(nodes.values(), key=lambda node: (node["kind"], node["id"])),
            "relationships": dict(sorted(edges.items())),
            "paths": sorted(paths, key=lambda path: (path["name"], path["nodes"])),
            "query": replay}
