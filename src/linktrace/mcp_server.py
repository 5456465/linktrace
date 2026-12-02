"""Read-only MCP stdio transport over the LinkTrace tool functions."""

import json
import sys

import relate

from .finance import query_company_financials
from .graph import Graph
from .model import METRICS
from .retrieval import read_evidence, search_evidence
from .traversal import resolve_company, traverse_graph

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
TEXT = {"type": "string", "minLength": 1, "maxLength": 2000}
COMPANIES = {"type": "array", "items": TEXT, "minItems": 1, "maxItems": 20, "uniqueItems": True}
YEARS = {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2}
METRIC_IDS = {"type": "array", "items": {"enum": list(METRICS)}, "minItems": 1, "maxItems": len(METRICS)}
PATH_PARAMS = {
    "company_ids": COMPANIES, "years": YEARS, "metrics": METRIC_IDS,
    "focus_type": {"enum": ["person", "event", "topic"]}, "focus_id": TEXT,
}


def search(graph, question, limit=5, **path):
    return search_evidence(graph, question, traverse_graph(graph, **path), limit=limit)


TOOLS = {
    "resolve_company": (resolve_company, "Resolve an exact company name, security code, or alias.",
                        {"term": TEXT}, ["term"]),
    "query_company_financials": (query_company_financials, "Return reported facts and deterministic YoY/CAGR.",
                                 {"company_ids": COMPANIES, "years": YEARS, "metrics": METRIC_IDS,
                                  "snapshot_version": TEXT}, ["company_ids", "years", "metrics"]),
    "traverse_graph": (traverse_graph, "Walk files and peers for company_ids, or use focus_type and focus_id.",
                       PATH_PARAMS, []),
    "search_evidence": (search, "Search excerpts only within a named graph walk. Choose company IDs or a focus.",
                        {**PATH_PARAMS, "question": TEXT, "limit": {"type": "integer", "minimum": 1, "maximum": 5}},
                        ["question"]),
    "read_evidence": (read_evidence, "Read a citable excerpt and its original filing locator.",
                      {"evidence_id": TEXT}, ["evidence_id"]),
}


def list_tools():
    return {"tools": [
        {"name": name, "description": description,
         "inputSchema": {"type": "object", "properties": properties, "required": required,
                         "additionalProperties": False},
         "annotations": {"readOnlyHint": True, "openWorldHint": False}}
        for name, (_, description, properties, required) in TOOLS.items()
    ]}


def valid(value, schema):
    if "enum" in schema:
        return value in schema["enum"]
    if schema["type"] == "string":
        return isinstance(value, str) and schema["minLength"] <= len(value) <= schema["maxLength"]
    if schema["type"] == "integer":
        return type(value) is int and schema.get("minimum", value) <= value <= schema.get("maximum", value)
    return (isinstance(value, list) and schema["minItems"] <= len(value) <= schema["maxItems"]
            and all(valid(item, schema["items"]) for item in value)
            and (not schema.get("uniqueItems") or len(set(value)) == len(value)))


def call_tool(store, name, arguments):
    function, _, properties, required = TOOLS[name]
    if (not isinstance(arguments, dict) or not set(required) <= arguments.keys()
            or not arguments.keys() <= properties.keys()
            or any(not valid(value, properties[key]) for key, value in arguments.items())):
        raise ValueError("Tool arguments do not match the input schema.")
    if name in {"traverse_graph", "search_evidence"}:
        focus = {"focus_type", "focus_id"} & arguments.keys()
        if ((focus and (len(focus) != 2 or "company_ids" in arguments))
                or (not focus and "company_ids" not in arguments)):
            raise ValueError("Choose company IDs or supply both a focus type and ID.")
    try:
        with Graph(store) as graph:
            graph.connection.statement_timeout = 3
            result = function(graph, **arguments)
        return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                "structuredContent": result, "isError": False}
    except (ValueError, relate.DatabaseError, OSError) as error:
        return {"content": [{"type": "text", "text": str(error)}], "isError": True}


def serve_mcp(store):
    def response(request_id, **result):
        print(json.dumps({"jsonrpc": "2.0", "id": request_id, **result}, ensure_ascii=False), flush=True)

    def fail(request_id, code, message):
        response(request_id, error={"code": code, "message": message})

    for line in sys.stdin:
        try:
            request = json.loads(line)
        except ValueError:
            fail(None, -32700, "Invalid JSON")
            continue
        if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
            fail(None, -32600, "Invalid JSON-RPC request")
            continue
        if "id" not in request:
            continue
        request_id, method = request["id"], request.get("method")
        params = request.get("params", {})
        if not isinstance(params, dict):
            fail(request_id, -32602, "Expected an object for params")
        elif method == "initialize":
            version = params.get("protocolVersion")
            response(request_id, result={
                "protocolVersion": version if version in PROTOCOLS else PROTOCOLS[0],
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "LinkTrace", "version": "0.1.0"},
            })
        elif method == "ping":
            response(request_id, result={})
        elif method == "tools/list":
            response(request_id, result=list_tools())
        elif method == "tools/call":
            name = params.get("name")
            if not isinstance(name, str) or name not in TOOLS:
                fail(request_id, -32602, "Unknown tool")
                continue
            try:
                response(request_id, result=call_tool(store, name, params.get("arguments", {})))
            except ValueError as error:
                fail(request_id, -32602, str(error))
        else:
            fail(request_id, -32601, "Method not found")
