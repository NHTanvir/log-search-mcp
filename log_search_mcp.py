"""Log analysis MCP server."""

import inspect
import json
import re
import sys
from collections import Counter
from pathlib import Path

VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
TYPES = {"string": str, "integer": int}
TOOLS = {}


def tool(description, **arguments):
    """Register a function as a tool; arguments maps names to descriptions."""

    def decorator(func):
        parameters = inspect.signature(func).parameters
        properties = {
            name: {"type": "integer" if param.annotation is int else "string",
                   "description": arguments[name]}
            for name, param in parameters.items()
        }
        required = [name for name, param in parameters.items()
                    if param.default is param.empty]
        TOOLS[func.__name__] = {
            "func": func,
            "info": {
                "name": func.__name__,
                "description": description,
                "inputSchema": {"type": "object", "properties": properties,
                                "required": required},
                "annotations": {"readOnlyHint": True},
            },
        }
        return func

    return decorator


def check_arguments(schema, arguments):
    for name in schema["required"]:
        if name not in arguments:
            raise ValueError(f"Missing argument: {name}")
    for name, value in arguments.items():
        if name not in schema["properties"]:
            raise ValueError(f"Unknown argument: {name}")
        kind = schema["properties"][name]["type"]
        if isinstance(value, bool) or not isinstance(value, TYPES[kind]):
            raise ValueError(f"Argument {name} must be of type {kind}")


def call_tool(params):
    entry = TOOLS[params["name"]]
    arguments = params.get("arguments") or {}
    try:
        check_arguments(entry["info"]["inputSchema"], arguments)
        text, failed = json.dumps(entry["func"](**arguments), indent=2), False
    except Exception as exc:  # a failing tool must not stop the server
        text, failed = f"{type(exc).__name__}: {exc}", True
    return {"content": [{"type": "text", "text": text}], "isError": failed}


def error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id,
            "error": {"code": code, "message": message}}


def handle(message):
    """Return the reply to a message, or None for notifications."""
    if not isinstance(message, dict):
        return error(None, -32600, "Invalid request")
    if "id" not in message:
        return None
    request_id, method = message["id"], message.get("method")
    params = message.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {
            "protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "log-search-mcp", "version": "0.1.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [entry["info"] for entry in TOOLS.values()]}
    elif method == "tools/call":
        if params.get("name") not in TOOLS:
            return error(request_id, -32602, f"Unknown tool: {params.get('name')}")
        result = call_tool(params)
    else:
        return error(request_id, -32601, f"Method not found: {method}")
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


FILE = "Path to the log file"
LEVEL = re.compile(r"\b(DEBUG|INFO|NOTICE|WARN(?:ING)?|ERROR|CRITICAL|FATAL)\b", re.I)
ERROR = re.compile(r"\b(ERROR|CRITICAL|FATAL|Exception|Traceback)\b", re.I)
CHANGING = re.compile(r"\b0x[0-9a-f]+\b|\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b|\d+",
                      re.I)


def lines(file):
    """Yield (line number, line) without loading the whole file."""
    with Path(file).expanduser().open(encoding="utf-8", errors="replace") as handle:
        for number, line in enumerate(handle, 1):
            yield number, line.rstrip("\n")[:2000]


@tool("Find log lines that contain a text, ignoring case.",
      file=FILE, text="Text to look for", limit="Maximum lines to return, up to 500")
def search_log(file: str, text: str, limit: int = 50):
    limit, found, total = max(1, min(limit, 500)), [], 0
    for number, line in lines(file):
        if text.lower() in line.lower():
            total += 1
            if len(found) < limit:
                found.append({"line": number, "text": line})
    return {"total": total, "matches": found}


@tool("Count the lines of a log by level.", file=FILE)
def log_levels(file: str):
    counts, total = Counter(), 0
    for _, line in lines(file):
        total += 1
        match = LEVEL.search(line)
        if match:
            counts[match.group(1).upper().replace("WARNING", "WARN")] += 1
    return {"lines": total, "levels": dict(counts.most_common())}


@tool("Group similar errors and rank them by how often they happen.",
      file=FILE, limit="Maximum groups to return")
def top_errors(file: str, limit: int = 10):
    groups = {}
    for number, line in lines(file):
        if ERROR.search(line):
            group = groups.setdefault(CHANGING.sub("#", line), {
                "count": 0, "first_line": number, "example": line})
            group["count"] += 1
            group["last_line"] = number
    ranked = sorted(groups.values(), key=lambda group: -group["count"])
    return ranked[:max(1, limit)]


@tool("Show the lines around a line number.",
      file=FILE, line="Line number", context="Lines to show before and after, up to 100")
def log_context(file: str, line: int, context: int = 5):
    context = max(0, min(context, 100))
    return [{"line": number, "text": text} for number, text in lines(file)
            if abs(number - line) <= context]


def serve(stdin, stdout):
    for line in stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            reply = error(None, -32700, "Parse error")
        else:
            reply = handle(message)
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()


def main():
    serve(sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
