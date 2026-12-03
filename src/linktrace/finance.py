"""Compare reported decimal values and preserve the provenance of each input."""

from decimal import Decimal, localcontext

GROWTH_FORMULA_VERSION = "growth-1"
REPORTED_FACTS = """
MATCH (c:Company)-[:FILES]->(filing:Filing)-[:CONTAINS]->(f:Fact)
WHERE c.company_id IN $company_ids AND f.fiscal_period IN $years
  AND f.metric_id IN $metrics AND f.snapshot_version = $snapshot AND f.company_id = c.company_id
RETURN properties(f) AS fact
ORDER BY f.company_id, f.metric_id, f.fiscal_period LIMIT 10000
""".strip()
CAPTURED_YEAR_BOUNDS = """
MATCH (f:Fact)
WHERE f.company_id IN $company_ids AND f.snapshot_version = $snapshot
  AND f.formula_version = 'reported-1'
RETURN f.company_id AS company_id, min(f.fiscal_period) AS first_year, max(f.fiscal_period) AS last_year
""".strip()


def decimal_string(value):
    if value == 0:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def growth(prior, current, *, method):
    if method not in {"yoy", "cagr"}:
        raise ValueError("Growth method must be yoy or cagr")
    inputs = [prior, current]
    evidence_ids = list(dict.fromkeys(ref for row in inputs for ref in row.get("evidence_ids", [])))
    result = {
        "kind": method, "status": "not_calculable", "value_decimal": None, "unit": "percent",
        "formula_version": GROWTH_FORMULA_VERSION, "inputs": inputs, "evidence_ids": evidence_ids,
    }
    if any(row["status"] != "ok" for row in inputs):
        reason = "Missing or invalid period input."
    elif any(prior[key] != current[key] for key in ("currency", "scope", "unit")):
        reason = "Currency, scope, or unit mismatch."
    else:
        start, end = (Decimal(row["value_decimal"]) for row in inputs)
        gap = current["fiscal_period"] - prior["fiscal_period"]
        if gap <= 0 or (method == "yoy" and gap != 1):
            reason = "YoY requires consecutive fiscal years." if method == "yoy" else "Invalid fiscal-year gap."
        elif start <= 0 or (method == "cagr" and end <= 0):
            reason = "CAGR requires positive start and end values." if method == "cagr" else "YoY requires a positive prior value."
        else:
            with localcontext() as ctx:
                ctx.prec = 40
                ratio = end / start
                factor = ratio if method == "yoy" else ratio ** (Decimal(1) / Decimal(gap))
                value = ((factor - 1) * 100).quantize(Decimal("0.000001"))
            return {**result, "status": "ok", "value_decimal": decimal_string(value), "reason": None}
    return {**result, "reason": reason}


def outside_window_reasons(graph, company_ids, years, snapshot):
    reasons = {}
    for row in graph.query(CAPTURED_YEAR_BOUNDS, company_ids=company_ids, snapshot=snapshot):
        first, last = row["first_year"], row["last_year"]
        outside = [f"FY{year}" for year in years if not first <= year <= last]
        if outside:
            subject = " and ".join(outside)
            verb = "is" if len(outside) == 1 else "are"
            window = f"FY{first}" if first == last else f"FY{first}-FY{last}"
            reasons[row["company_id"]] = f"{subject} {verb} outside the captured window {window}."
    return reasons


def query_company_financials(graph, company_ids, years, metrics, snapshot_version=None):
    if len(years) != 2 or any(type(year) is not int for year in years) or years[0] >= years[1]:
        raise ValueError("Choose two distinct fiscal years in increasing order.")
    snapshot = graph.snapshot()
    if snapshot_version is not None and snapshot_version != snapshot["snapshot_version"]:
        raise ValueError("Snapshot changed. Start a new comparison.")
    params = dict(company_ids=company_ids, years=years, metrics=metrics, snapshot=snapshot["snapshot_version"])
    facts = {(f["company_id"], f["fiscal_period"], f["metric_id"]): f for row in graph.query(REPORTED_FACTS, **params)
             for f in [row["fact"]]}
    missing_companies = [
        company_id for company_id in company_ids
        if any((company_id, year, metric) not in facts for year in years for metric in metrics)
    ]
    window_reasons = {}
    if missing_companies:
        window_reasons = outside_window_reasons(graph, missing_companies, years, params["snapshot"])
    series = []
    for company_id in company_ids:
        for metric in metrics:
            inputs = [
                facts.get((company_id, year, metric), {
                    "company_id": company_id, "fiscal_period": year, "metric_id": metric, "status": "missing",
                    "value_decimal": None, "formula_version": "reported-1", "snapshot_version": params["snapshot"],
                    "evidence_ids": [],
                })
                for year in years
            ]
            changes = {method: growth(*inputs, method=method) for method in ("yoy", "cagr")}
            for change in changes.values():
                if change["status"] != "ok" and company_id in window_reasons:
                    change["reason"] = window_reasons[company_id]
                elif change["status"] == "ok" and snapshot.get("derivations_version") == GROWTH_FORMULA_VERSION:
                    change["fact_id"] = derived_id(params["snapshot"], company_id, metric, years, change["kind"])
            series.append({"company_id": company_id, "metric_id": metric, "facts": inputs, "changes": changes})
    assessments = {}
    for metric in metrics:
        inputs = [row for item in series if item["metric_id"] == metric for row in item["facts"]]
        signatures = {(row["currency"], row["scope"], row["unit"]) for row in inputs if row["status"] == "ok"}
        status, reason = ("ok", None)
        if len(signatures) > 1:
            status, reason = "not_calculable", "Currency, scope, or unit mismatch across companies."
        elif any(row["status"] != "ok" for row in inputs):
            status, reason = "not_calculable", "Missing or invalid period input."
        assessments[metric] = {
            "status": status, "reason": reason, "inputs": inputs, "formula_version": "comparability-1",
            "evidence_ids": list(dict.fromkeys(ref for row in inputs for ref in row["evidence_ids"])),
        }
    return {
        "series": series, "comparability": assessments, "snapshot": snapshot,
        "query": {"cypher": REPORTED_FACTS, "params": params},
    }


def derived_id(snapshot, company, metric, years, method):
    return f"{snapshot}/{company}/{years[0]}-{years[1]}/{metric}/{method}"


def derived_facts(financials, snapshot, years):
    for series in financials["series"]:
        company, metric = series["company_id"], series["metric_id"]
        for change in series["changes"].values():
            if change["status"] != "ok":
                continue
            props = {key: value for key, value in change.items() if key != "inputs"}
            yield {
                **props, "fact_id": derived_id(snapshot, company, metric, years, change["kind"]),
                "snapshot_version": snapshot, "fiscal_period": years[-1],
                "company_id": company, "metric_id": metric, "start_year": years[0],
            }, change["inputs"]


def screen(financials, metric, *, minimum_cagr=None, page=1, per_page=10):
    if page < 1 or per_page < 1:
        raise ValueError("Page and page size must be positive.")
    hits, missing, excluded = [], [], []
    rows = [item for item in financials["series"] if item["metric_id"] == metric]
    comparable = financials["comparability"][metric]
    mismatch = comparable["reason"] == "Currency, scope, or unit mismatch across companies."
    for item in rows:
        result = {"company_id": item["company_id"], **item["changes"]["cagr"]}
        if any(row["status"] == "missing" for row in result["inputs"]):
            missing.append(result)
        elif mismatch:
            excluded.append({**result, "status": "not_calculable", "value_decimal": None,
                             "reason": comparable["reason"]})
        elif result["status"] != "ok":
            excluded.append(result)
        elif minimum_cagr is None or Decimal(result["value_decimal"]) >= Decimal(minimum_cagr):
            hits.append(result)
    hits.sort(key=lambda row: (-Decimal(row["value_decimal"]), row["company_id"]))
    offset = (page - 1) * per_page
    return {
        "hits": hits[offset:offset + per_page], "total_hits": len(hits), "missing": missing,
        "excluded": excluded, "ranking": [row["company_id"] for row in hits],
        "snapshot_version": financials["snapshot"]["snapshot_version"], "page": page, "per_page": per_page,
    }


def ranked_company(ranking, ordinal):
    if not 1 <= ordinal <= len(ranking):
        raise ValueError("That position is outside the original ranking.")
    return ranking[ordinal - 1]
