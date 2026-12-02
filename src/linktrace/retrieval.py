"""Rank filing excerpts within a scope obtained from a named graph walk."""

from collections import Counter

import relate

from .text_index import embedding, tokens

VECTOR = """
CALL db.index.vector.queryNodes('evidence_embeddings', $count, $vector)
YIELD node, score
WHERE node.evidence_id IN $scope
RETURN node.evidence_id AS evidence_id, score ORDER BY score DESC, evidence_id
""".strip()
COSINE = """
MATCH (e:Evidence) WHERE e.evidence_id IN $scope
RETURN e.evidence_id AS evidence_id, vector.similarity.cosine(e.embedding, $vector) AS score
ORDER BY score DESC, evidence_id LIMIT 100
""".strip()


def read_evidence(graph, evidence_id):
    matches = graph.query(
        "MATCH (c:Company)-[:FILES]->(f:Filing)-[:CONTAINS]->(e:Evidence {evidence_id: $id}) "
        "RETURN properties(e) AS evidence, properties(f) AS filing, c.name AS company LIMIT 1",
        id=evidence_id,
    )
    if not matches:
        raise ValueError(f"Unknown evidence ID: {evidence_id}")
    row = matches[0]
    evidence, filing = row["evidence"], row["filing"]
    evidence.pop("embedding", None)
    evidence["source_url"] = evidence.get("source_url") or filing["source_url"]
    if evidence["locator"] == "exact" and (
        not filing.get("sha256") or evidence.get("coordinate_sha256") != filing.get("sha256")
    ):
        has_page = (filing.get("sha256") and evidence.get("page_sha256") == filing.get("sha256")
                    and evidence.get("page") in range(1, (filing.get("pdf_pages") or 0) + 1))
        evidence["locator"] = "page" if has_page else "document"
        evidence["source_url"] = filing["source_url"]
        evidence["locator_note"] = "Exact location hash is stale. Open the verified page." if has_page else (
            "Exact location hash is stale. Open the document and find the listed section."
        )
    if evidence["locator"] in {"page", "exact"} and evidence.get("page"):
        evidence["source_url"] = filing["source_url"].split("#", 1)[0] + f'#page={evidence["page"]}'
    return {**evidence, "filing": filing, "company": row["company"]}


def search_evidence(graph, question, subgraph, *, limit=5, verify_vector=False):
    if not 1 <= limit <= 5:
        raise ValueError("Each search supports one to five reads.")
    candidates = {node["id"]: node for node in subgraph["nodes"] if node["kind"] == "Evidence"}
    if not candidates:
        return {"hits": [], "vector_method": None, "vector_check": None}
    count = graph.query("MATCH (e:Evidence) RETURN count(e) AS total")[0]["total"]
    params = {"scope": sorted(candidates), "vector": embedding(question)}
    try:
        scores = graph.query(VECTOR, count=count, **params)
        method = "index"
        if {row["evidence_id"] for row in scores} != candidates.keys():
            scores = graph.query(COSINE, **params)
            method = "cosine fallback"
    except relate.DatabaseError:
        scores = graph.query(COSINE, **params)
        method = "cosine fallback"
    vector_check = None
    if verify_vector and method == "index":
        brute = {row["evidence_id"]: row["score"] for row in graph.query(COSINE, **params)}
        vector_check = all(abs(row["score"] - brute[row["evidence_id"]]) < 0.00001 for row in scores)
    terms = set(tokens(question))
    def rank(row):
        entry = candidates[row["evidence_id"]]
        words = Counter(tokens(entry["excerpt"]))
        lexical = sum(term in words for term in terms) / max(len(terms), 1)
        return 0.65 * lexical + 0.35 * row["score"]
    ranked = sorted(scores, key=lambda row: (-rank(row), row["evidence_id"]))
    return {
        "hits": [read_evidence(graph, row["evidence_id"]) for row in ranked[:limit]],
        "vector_method": method, "vector_check": vector_check,
    }
