"""LinkTrace command line."""

import argparse
import json
from pathlib import Path

from .model import (
    DEFAULT_EDGAR_CACHE, DEFAULT_INGEST_MANIFEST, DEFAULT_SEED, DEFAULT_STORE, EDGAR_SNAPSHOT_VERSION, METRICS,
)


def output(data):
    print(json.dumps(data, ensure_ascii=False, indent=2, default=lambda value: value.to_dict()))


def show_answer(answer):
    if answer["status"] == "clarification":
        output(answer)
        return
    context = answer["context"]
    print(f"Run {answer['run_id']}  |  {answer['snapshot_version']}  |  {context['source_scope']}")
    names = answer["company_names"]
    if answer["inherited"]:
        print("Inherited the original companies, ranking, fiscal years, snapshot, and source scope.")
    if context["ranking"]:
        print("CAGR ranking (" + METRICS[context["ranking_metric"]]["label"] + ") · "
              + " → ".join(names.get(company, company) for company in context["ranking"]))
    print()
    for row in answer["financials"]["series"]:
        values = []
        for fact in row["facts"]:
            if fact["status"] == "ok":
                suffix = f'{fact["currency"]} {fact["unit"]} · {fact["scope"]}'
                values.append(f"FY{fact['fiscal_period']} {fact['value_decimal']} {suffix} [{', '.join(fact['evidence_ids'])}]")
            else:
                values.append(f"FY{fact['fiscal_period']} {fact['status']}")
        change = row["changes"]["cagr"]
        annotated = f"CAGR {change['value_decimal']}%" if change["status"] == "ok" else change["reason"]
        print(f"{names[row['company_id']]} · {METRICS[row['metric_id']]['label']} — {' → '.join(values)} | {annotated}")
    print(f"\n{answer['draft']['message']}")
    for claim in answer["claims"]:
        print(f"- [{claim['kind']}] {claim['text']} [{', '.join(claim['evidence_ids'])}]"
              + (f" ({claim['scope_note']})" if claim.get("scope_note") else ""))
    for gap in answer["gaps"]:
        print(f"- Gap · {gap}")
    replay = answer["graph"]["query"]
    print("\nCypher\n" + replay["cypher"])
    print("\nParameters\n" + json.dumps(replay["params"], ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(prog="linktrace")
    commands = parser.add_subparsers(dest="command", required=True)

    def base(parent, name):
        command = parent.add_parser(name)
        command.add_argument("--store", default=DEFAULT_STORE)
        return command

    importer = base(commands, "seed")
    importer.add_argument("--source", default=DEFAULT_SEED)
    edgar = base(commands, "ingest")
    edgar.add_argument("--source", default=DEFAULT_SEED)
    selection = edgar.add_mutually_exclusive_group(required=True)
    selection.add_argument("--sp500", action="store_true")
    selection.add_argument("--tickers")
    selection.add_argument("--cik-list", type=Path)
    edgar.add_argument("--years", type=int, default=5)
    edgar.add_argument("--cache-dir", type=Path, default=DEFAULT_EDGAR_CACHE)
    edgar.add_argument("--offline", action="store_true")
    edgar.add_argument("--force", action="store_true")
    edgar.add_argument("--snapshot", default=EDGAR_SNAPSHOT_VERSION)
    edgar.add_argument("--manifest-out", type=Path, default=DEFAULT_INGEST_MANIFEST)
    graph_commands = commands.add_parser("graph").add_subparsers(dest="graph_command", required=True)
    inspect = base(graph_commands, "inspect")
    inspect.add_argument("--summary", action="store_true", help="Show graph counts and a sample of companies")
    focus = base(graph_commands, "focus")
    focus.add_argument("kind", choices=["person", "topic", "event"])
    focus.add_argument("id")
    replay = base(graph_commands, "replay")
    replay.add_argument("answer", type=Path)

    asker = base(commands, "ask")
    asker.add_argument("question")
    asker.add_argument("--context", type=Path)
    asker.add_argument("--json", action="store_true")
    compare = base(commands, "compare")
    compare.add_argument("--companies", nargs="+", required=True)
    compare.add_argument("--years", nargs=2, type=int, required=True)
    compare.add_argument("--json", action="store_true")
    evidence = base(commands, "evidence")
    evidence.add_argument("id")
    serve = base(commands, "serve")
    serve.add_argument("--port", type=int, default=8765)
    base(commands, "mcp")
    reports = commands.add_parser("report").add_subparsers(dest="report_command", required=True)
    submit = base(reports, "submit")
    submit.add_argument("--run-id", required=True)
    submit.add_argument("--snapshot", required=True)
    submit.add_argument("--queue-only", action="store_true")
    for name in ("status", "show", "cancel"):
        base(reports, name).add_argument("job_id")
    base(reports, "list")
    base(reports, "work")
    args = parser.parse_args()
    try:
        if args.command == "seed":
            from .seed import seed
            output(seed(args.store, args.source))
        elif args.command == "ingest":
            from .ingest import ingest
            summary = ingest(
                args.store, seed_source=args.source, sp500=args.sp500, tickers=args.tickers,
                cik_list=args.cik_list, years=args.years, cache_dir=args.cache_dir,
                offline=args.offline, force=args.force, snapshot_version=args.snapshot,
                manifest_out=args.manifest_out,
            )
            output({
                "snapshot_version": summary["snapshot_version"],
                "coverage": {key: summary["coverage"][key] for key in ("full", "partial", "missing")},
                "nodes": summary["nodes"], "relationships": summary["relationships"],
            })
        elif args.command in {"ask", "compare"}:
            from .research import ask
            if args.command == "compare":
                answer = ask(args.store, "Compare the requested companies and fiscal years.",
                             comparison={"companies": args.companies, "years": args.years})
            else:
                context = json.loads(args.context.read_text())["context"] if args.context else None
                answer = ask(args.store, args.question, context=context)
            if answer["status"] == "answered":
                from .jobs import JobStore, job_path
                JobStore(job_path(args.store), args.store).remember(answer)
            (output if args.json else show_answer)(answer)
        elif args.command == "report":
            from .jobs import JobStore, job_path
            jobs = JobStore(job_path(args.store), args.store)
            if args.report_command == "submit":
                job = jobs.submit(args.run_id, args.snapshot)
                if not args.queue_only:
                    jobs.work()
                    job = jobs.status(job["id"])
                output(job)
            elif args.report_command == "list":
                output(jobs.recent())
            elif args.report_command == "work":
                jobs.work()
                output(jobs.recent())
            elif args.report_command == "show":
                print(jobs.markdown(args.job_id), end="")
            else:
                action = jobs.status if args.report_command == "status" else jobs.cancel
                output(action(args.job_id))
        elif args.command == "mcp":
            from .mcp_server import serve_mcp
            serve_mcp(args.store)
        elif args.command == "serve":
            import uvicorn
            from .web import create_app
            uvicorn.run(create_app(args.store), host="127.0.0.1", port=args.port)
        else:
            from .graph import Graph
            from .retrieval import read_evidence
            from .traversal import describe_paths, traverse_graph
            with Graph(args.store) as graph:
                if args.command == "evidence":
                    output(read_evidence(graph, args.id))
                elif args.graph_command == "inspect":
                    output(graph.inspect(summary=args.summary))
                elif args.graph_command == "focus":
                    output(traverse_graph(graph, focus_type=args.kind, focus_id=args.id))
                else:
                    replay = json.loads(args.answer.read_text())["graph"]["query"]
                    output(describe_paths(graph.query(replay["cypher"], **replay["params"]), replay))
    except (ValueError, OSError, KeyError, TimeoutError, ModuleNotFoundError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
