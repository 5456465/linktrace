"""The publication gate for conclusion drafts."""

from decimal import Decimal
import re

NUMERIC = re.compile(r"(?P<fiscal>\bFY\s*)?(?P<value>[+−-]?\d+(?:,\d{3})*(?:\.\d+)?)", re.I)
CLAIM_KINDS = {"fact", "inference", "open_question"}


def publish_claims(graph, proposed, approved, *, scope, snapshot):
    verified, gaps, seen = [], [], set()
    if not isinstance(proposed, list):
        return [], ["Conclusion not published because the draft was incomplete."]
    for claim in proposed:
        if not isinstance(claim, dict):
            gaps.append("A claim was omitted because the draft was incomplete.")
            continue
        claim_id = claim.get("claim_id")
        if not isinstance(claim_id, str) or claim_id in seen:
            continue
        canonical = approved.get(claim_id)
        evidence_ids = claim.get("evidence_ids")
        text = claim.get("text")
        if not isinstance(evidence_ids, list) or any(not isinstance(ref, str) for ref in evidence_ids):
            gaps.append("A claim was omitted because its citation list was invalid.")
        elif not evidence_ids or not set(evidence_ids) <= scope:
            gaps.append("A claim was omitted because its evidence is inaccessible in this answer.")
        elif (canonical is None or not isinstance(text, str) or claim.get("kind") not in CLAIM_KINDS
              or any(claim.get(key) != canonical[key] for key in ("text", "kind", "evidence_ids"))):
            gaps.append("A claim was omitted because it does not match a verified statement in scope.")
        elif NUMERIC.search(text) and not matched_facts(graph, canonical, snapshot):
            gaps.append("A numeric claim was omitted because no matching Fact supports it.")
        else:
            verified.append(canonical)
            seen.add(claim_id)
    return verified, list(dict.fromkeys(gaps))


def matched_facts(graph, claim, snapshot):
    expected = claim.get("numeric_facts", {})
    if not expected:
        return False
    found = graph.query(
        "MATCH (e:Evidence)-[:SUPPORTS]->(f:Fact) "
        "WHERE f.fact_id IN $ids AND f.snapshot_version = $snapshot AND f.status = 'ok' "
        "RETURN f.fact_id AS id, f.value_decimal AS value, f.fiscal_period AS year, "
        "f.start_year AS start_year, collect(e.evidence_id) AS refs LIMIT 20",
        ids=list(expected), snapshot=snapshot,
    )
    if ({row["id"]: row["value"] for row in found} != expected
            or {ref for row in found for ref in row["refs"]} != set(claim["evidence_ids"])):
        return False
    values = {Decimal(row["value"]) for row in found}
    years = {row[key] for row in found for key in ("year", "start_year") if row[key] is not None}
    for match in NUMERIC.finditer(claim["text"]):
        number = Decimal(match["value"].replace(",", "").replace("−", "-"))
        if number not in (years if match["fiscal"] else values):
            return False
    return True
