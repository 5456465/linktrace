"""Deterministic research plans, scoped evidence, and inherited comparisons."""

from dataclasses import dataclass, field
import re
from time import monotonic
from uuid import uuid4

from .finance import query_company_financials, ranked_company, screen
from .graph import Graph
from .llm import Drafter, DraftUnavailable, NEEDS_KEY
from .model import METRICS
from .publisher import publish_claims
from .retrieval import search_evidence
from .traversal import COMPANIES_QUERY, company_ticker, resolve_company, traverse_graph

CANONICAL_QUESTION = (
    "Compare Home Depot and Lowe’s on revenue and operating cash flow, FY2023 vs FY2025. "
    "Explain the difference using official filings."
)
FOLLOW_UP = "For the second one, what changed in operations? Use official filings only."
YEAR = re.compile(r"(?<!\w)(?:FY\s*)?((?:19|20)[0-9]{2})(?!\w)", re.IGNORECASE)
ORDINAL = re.compile(r"\b(?:the\s+)?(first|second|third)\s+(?:one|company)\b", re.IGNORECASE)
FOLLOW = re.compile(r"\b(follow.up|what changed|official (?:filings|sources) only|that ranking)\b", re.IGNORECASE)
ORDINALS = {"first": 1, "second": 2, "third": 3}


@dataclass
class Budget:
    deadline: float = field(default_factory=lambda: monotonic() + 60)
    rounds: int = 0
    searches: int = 0

    def remaining(self):
        left = self.deadline - monotonic()
        if left <= 0:
            raise TimeoutError("The research turn reached its 60-second budget.")
        return left

    def next_round(self):
        self.rounds += 1
        if self.rounds > 4:
            raise TimeoutError("The research turn reached four tool rounds.")
        return self.remaining()

    def search(self):
        self.searches += 1
        if self.searches > 3:
            raise TimeoutError("The research turn reached three evidence searches.")
        self.remaining()


def clarify(code, message, **details):
    return {"status": "clarification", "clarification": {"code": code, "message": message, **details}}


def normal(text):
    return text.casefold().replace("’", "'")


def parse_question(graph, question, context, parsed=None):
    available = graph.query(COMPANIES_QUERY)
    folded_question = normal(question)
    word_boundary = r"(?<!\w){}(?!\w)"
    names = {}
    for row in available:
        c = row["company"]
        exact = {company_ticker(c), *c.get("exact_aliases", [])} - {""}
        exact_folded = {normal(alias) for alias in exact}
        for alias in [c["name"], c["company_id"], *c.get("aliases", [])]:
            folded = normal(alias)
            if folded and folded not in exact_folded and re.search(word_boundary.format(re.escape(folded)),
                                                                  folded_question):
                names.setdefault(c["company_id"], set()).add(alias)
        for alias in exact:
            if re.search(word_boundary.format(re.escape(alias)), question):
                names.setdefault(c["company_id"], set()).add(alias)
    for aliases in names.values():
        for alias in aliases:
            resolved = resolve_company(graph, alias)
            if resolved["status"] != "resolved":
                return clarify("ambiguous_company", f"Which company did you mean by {alias}?",
                               candidates=resolved["candidates"])

    years = sorted(set(int(year) for year in YEAR.findall(question)))
    metrics = []
    if re.search(r"\b(revenue|net sales|sales)\b", question, re.IGNORECASE):
        metrics.append("revenue")
    if re.search(r"\b(cash flows?|ocf)\b", question, re.IGNORECASE):
        metrics.append("operating_cash_flow")
    if not metrics and parsed:
        metrics = [metric for metric in dict.fromkeys(parsed.get("metrics", [])) if metric in METRICS]
    ordinal = ORDINAL.search(question)
    is_follow = bool(ordinal or (not names and (FOLLOW.search(question) or
                                               (parsed and parsed.get("intent") == "follow_up"))))
    if is_follow and not context:
        return clarify("missing_context", "Start with a comparison so the follow-up has a ranking and fiscal years.")
    if is_follow and context:
        if years and years != context["years"]:
            return clarify("changed_period", "Start a new comparison to change the inherited fiscal years.")
        if names and not set(names) <= set(context["companies"]):
            return clarify("changed_companies", "Start a new comparison to change the inherited companies.")
        chosen = list(names) or context["companies"]
        if ordinal:
            try:
                ranked = ranked_company(context["ranking"], ORDINALS[ordinal[1].casefold()])
            except ValueError as error:
                return clarify("rank_out_of_range", str(error))
            if names and set(names) != {ranked}:
                return clarify("conflicting_company", "The named company and ranking position refer to different companies.")
            chosen = [ranked]
        return {"companies": chosen, "years": context["years"], "metrics": metrics or context["metrics"],
                "inherited": True}
    if len(years) != 2:
        return clarify("fiscal_years", "Specify two fiscal years, for example FY2023 and FY2025.", years=years)
    requested_comparison = bool(re.search(r"\b(compare|versus)\b|\bvs\.?(?=\s)", question, re.I))
    if not names or (re.search(r"\bcompare\b", question, re.I) and re.search(r"\band\b", question, re.I)
                     and len(names) < 2 and not metrics):
        return clarify("companies", "Name the company or companies you want to research.",
                       candidates=[row["company"]["name"] for row in available])
    # A named company and a pair of years are also a valid time comparison.
    if len(names) == 1 and requested_comparison:
        left = re.split(r"\b(?:on|for|in|over)\b|[—:]", question, maxsplit=1, flags=re.I)[0]
        if re.search(r"\b(?:and|versus|vs)\b", left, re.I) and not YEAR.search(left):
            return clarify("companies", "Name the other company in the comparison.",
                           candidates=[row["company"]["name"] for row in available])
    if not metrics:
        return clarify("metrics", "Choose revenue, operating cash flow, or both.")
    return {"companies": list(names), "years": years, "metrics": metrics, "inherited": False}


def comparison_plan(graph, companies, years, metrics=None):
    candidate_sets = [resolve_company(graph, name) for name in companies]
    if any(result["status"] != "resolved" for result in candidate_sets):
        return clarify("companies", "Resolve each company by name or ticker.", candidates=candidate_sets)
    return {"companies": list(dict.fromkeys(result["candidates"][0]["company_id"] for result in candidate_sets)),
            "years": years, "metrics": metrics or graph.snapshot()["metrics"], "inherited": False}


def ask(store, question, *, context=None, comparison=None, drafter=None):
    if not isinstance(question, str) or not question.strip() or len(question) > 2000:
        return clarify("question", "Enter a research question of up to 2,000 characters.")
    drafter = drafter or Drafter()
    budget = Budget()
    proposed = []
    draft_status = {"state": "needs_key", "message": NEEDS_KEY}
    gaps = []
    with Graph(store, deadline=budget.deadline) as graph:
        version = graph.snapshot()["snapshot_version"]
        budget.next_round()
        plan = comparison_plan(graph, **comparison) if comparison else parse_question(graph, question, context)
        if plan.get("status") == "clarification" and drafter.configured and plan["clarification"]["code"] in {
            "metrics", "companies"
        }:
            try:
                parsed = drafter.parse(question, min(12, budget.remaining()))
                plan = parse_question(graph, question, context, parsed)
            except DraftUnavailable:
                pass
        if plan.get("status") == "clarification":
            return plan
        inherited = plan["inherited"]
        if inherited and context["snapshot_version"] != version:
            return clarify("stale_snapshot", "The snapshot changed. Start a new comparison.")
        ids, years, metrics = (plan[key] for key in ("companies", "years", "metrics"))
        root_ids = context["companies"] if inherited else ids
        budget.next_round()
        financials = query_company_financials(graph, ids, years, metrics, version)
        walk = traverse_graph(graph, ids, years, metrics, context_companies=root_ids)
        names = {node["id"]: node["name"] for node in walk["nodes"] if node["kind"] == "Company"}
        # Include labels even when a requested period has no graph path.
        for company in ids:
            if company not in names:
                names[company] = resolve_company(graph, company)["candidates"][0]["name"]
        if inherited:
            ranking, ranking_metric = context["ranking"], context["ranking_metric"]
        else:
            ranking_metric = "revenue" if "revenue" in metrics else metrics[0]
            ranking = screen(financials, ranking_metric)["ranking"]
        budget.next_round()
        budget.search()
        retrieved = search_evidence(graph, question, walk)
        evidence = {node["id"]: node for node in walk["nodes"] if node["kind"] == "Evidence"}
        narratives = {}
        if "operating_cash_flow" in metrics:
            narrative_nodes = [item for item in evidence.values() if item.get("comparison_period")]
            budget.search()
            for item in search_evidence(graph, question, {**walk, "nodes": narrative_nodes})["hits"]:
                narratives[item["evidence_id"]] = item
        approved = {}
        for ref, item in narratives.items():
            approved[ref] = {"claim_id": ref, "kind": "fact", "text": item["excerpt"],
                             "evidence_ids": [ref], "scope_note": item["comparison_period"]}
        for series in financials["series"]:
            company, metric = series["company_id"], series["metric_id"]
            change = series["changes"]["cagr"]
            if change["status"] != "ok":
                gaps.append(f"{names[company]} · {METRICS[metric]['label']} · {change['reason']}")
                continue
            number = change["value_decimal"]
            movement = "decreased" if number.startswith("-") else "was flat" if number == "0" else "increased"
            key = f"{company}/{metric}/direction"
            approved[key] = {"claim_id": key, "kind": "fact",
                             "text": f"{METRICS[metric]['label']} at {names[company]} {movement} over the selected fiscal years.",
                             "evidence_ids": change["evidence_ids"]}
        if "operating_cash_flow" in metrics:
            if narratives:
                gaps.append("The operating-driver excerpts explain FY2025 versus FY2024. "
                            "The filings captured here do not explain the entire FY2023–FY2025 change.")
            else:
                gaps.append("No operating-driver excerpts are captured for the selected companies in this snapshot.")
        if drafter.configured and approved:
            budget.next_round()
            try:
                proposal = list(approved.values())
                proposed = drafter.draft(question, [
                    {key: claim[key] for key in ("claim_id", "text", "kind", "evidence_ids")} for claim in proposal
                ], min(20, budget.remaining()))
                draft_status = {"state": "drafted", "message": "Filing-backed conclusion reviewed for citations."}
            except DraftUnavailable as error:
                draft_status = {"state": "unavailable", "message": str(error)}
                gaps.append("Model drafting was unavailable. Verified filing excerpts remain available.")
        elif drafter.configured:
            draft_status = {"state": "unavailable", "message": "No verified statements were available to draft."}
        else:
            proposed = list(approved.values())
        claims, publication_gaps = publish_claims(graph, proposed, approved, scope=set(evidence), snapshot=version)
        if not claims:
            claims, _ = publish_claims(graph, [approved[ref] for ref in narratives],
                                      approved, scope=set(evidence), snapshot=version)
            if draft_status["state"] == "drafted":
                draft_status = {"state": "unavailable", "message": "No model-drafted claim passed publication."}
        budget.remaining()
        return {
            "status": "answered", "run_id": uuid4().hex, "question": question, "snapshot_version": version,
            "context": {"companies": root_ids, "years": years, "metrics": metrics,
                        "ranking": ranking, "ranking_metric": ranking_metric,
                        "snapshot_version": version, "source_scope": "official filings"},
            "selected_companies": ids, "company_names": names, "inherited": inherited,
            "financials": financials, "graph": walk, "claims": claims, "draft": draft_status,
            "evidence": retrieved, "gaps": list(dict.fromkeys([*gaps, *publication_gaps])),
        }
