"""Line-based MCP transport. This file can be used on its own."""

import json
import math
import os
import re
import sys
import traceback
from contextlib import redirect_stdout
from dataclasses import dataclass
from typing import Callable

_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
_MAX_LINE = 4_000_000
_MAX_ANSWER = 200_000


class ToolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Tool:
    name: str
    title: str
    description: str
    input_schema: dict
    handler: Callable
    read_only: bool = True

    def describe(self):
        return {
            "name": self.name, "title": self.title, "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": {
                "title": self.title, "readOnlyHint": self.read_only,
                "destructiveHint": False, "idempotentHint": True, "openWorldHint": False,
            },
        }


def _type(value):
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "integer" if value.is_integer() else "number"
    if value is None:
        return "null"
    return {dict: "object", list: "array", str: "string"}.get(type(value))


def _equal(a, b):
    # JSON booleans and numbers are distinct even inside an array or object.
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def validate(schema: dict, value) -> list:
    """Check the supported JSON Schema keywords. Include the field in each error."""
    errors = []

    def check(rule, item, path):
        kind = _type(item)
        expected = rule.get("type")
        if expected and kind != expected and not (kind == "integer" and expected == "number"):
            errors.append(f"{path} must have type {expected}.")
            return
        if kind == "number" and not math.isfinite(item):
            errors.append(f"{path} must be finite.")
            return
        if "enum" in rule and not any(_equal(item, x) for x in rule["enum"]):
            errors.append(f"{path} must be one of {_json(rule['enum'])}.")
        if "oneOf" in rule and sum(not validate(r, item) for r in rule["oneOf"]) != 1:
            errors.append(f"{path} must match exactly one of the allowed forms.")

        def bounds(n, low, high):
            if low in rule and n < rule[low]:
                errors.append(f"{path} needs at least {rule[low]}.")
            if high in rule and n > rule[high]:
                errors.append(f"{path} allows at most {rule[high]}.")

        if kind == "object":
            bounds(len(item), "minProperties", "maxProperties")
            for key in rule.get("required", []):
                if key not in item:
                    errors.append(f"{path}[{_json(key)}] is required.")
            fields = rule.get("properties", {})
            extra = rule.get("additionalProperties", True)
            for key, child in item.items():
                field = fields.get(key, extra)
                child_path = f"{path}[{_json(key)}]"
                if field is False:
                    errors.append(f"{child_path} is not allowed.")
                elif isinstance(field, dict):
                    check(field, child, child_path)
        elif kind == "array":
            bounds(len(item), "minItems", "maxItems")
            if "items" in rule:
                for i, child in enumerate(item):
                    check(rule["items"], child, f"{path}[{i}]")
        elif kind == "string":
            bounds(len(item), "minLength", "maxLength")
            if "pattern" in rule and not re.search(rule["pattern"], item):
                errors.append(f"{path} has the wrong format.")
        elif kind in ("integer", "number"):
            bounds(item, "minimum", "maximum")
            if "exclusiveMinimum" in rule and item <= rule["exclusiveMinimum"]:
                errors.append(f"{path} must exceed {rule['exclusiveMinimum']}.")

    check(schema, value, "arguments")
    return errors


def _integers(schema, value):
    """Convert only fields declared as integers, including nested parameters."""
    if not isinstance(schema, dict):
        return value
    if schema.get("type") == "integer":
        return int(value)
    if isinstance(value, dict):
        fields = schema.get("properties", {})
        extra = schema.get("additionalProperties")
        return {k: _integers(fields.get(k, extra), v) for k, v in value.items()}
    if isinstance(value, list) and "items" in schema:
        return [_integers(schema["items"], item) for item in value]
    return value


def checked_arguments(schema, arguments, *, in_handler=False):
    errors = validate(schema, arguments)
    if errors:
        if in_handler:
            raise ToolError("invalid_arguments", errors[0])
        first = errors[0].removesuffix(".")
        more = len(errors) - 1
        suffix = f" ({more} more {'problem' if more == 1 else 'problems'})" if more else ""
        raise ToolError("invalid_arguments", f"The schema check found that {first}{suffix}.")
    return _integers(schema, arguments)


def _json(value):
    text = json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    # Escaped lone surrogates in a request must not break the next UTF-8 reply.
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def _failure(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def _call(tool, arguments, stderr):
    failed = True
    try:
        value = tool.handler(checked_arguments(tool.input_schema, arguments))
        if not isinstance(value, dict):
            raise TypeError("A tool must return an object.")
        encoded = _json(value)
        if len(encoded.encode("utf-8")) > _MAX_ANSWER:
            raise ToolError("answer_too_large", "Request a smaller result.")
        failed = False
    except ToolError as exc:
        value = _failure(exc.code, exc.message)
    except Exception:
        traceback.print_exc(file=stderr)
        value = _failure("internal_error", "The tool could not complete the calculation.")
    if failed:
        encoded = _json(value)
        if len(encoded.encode("utf-8")) > _MAX_ANSWER:
            value = _failure("answer_too_large", "Request a smaller result.")
            encoded = _json(value)
    return {
        "content": [{"type": "text", "text": encoded}],
        "structuredContent": value, "isError": failed,
    }


def _error(code, message, request_id=None):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _reject_number(value):
    raise ValueError("Invalid JSON number.")


def _float(value):
    number = float(value)
    return number if math.isfinite(number) else _reject_number(value)


def _lines(stream):
    """Bound each read and discard the rest of an oversized line before resuming."""
    while True:
        line = stream.readline(_MAX_LINE + 2)
        if not line:
            return
        if isinstance(line, str):
            line = line.encode("utf-8")
        if len(line.removesuffix(b"\n").removesuffix(b"\r")) > _MAX_LINE:
            while line and not line.endswith(b"\n"):
                line = stream.readline(_MAX_LINE + 2)
                if isinstance(line, str):
                    line = line.encode("utf-8")
            yield None
        else:
            yield line


def serve(server_name, version, tools, instructions="", stdin=None, stdout=None, stderr=None) -> int:
    source = getattr(sys.stdin, "buffer", sys.stdin) if stdin is None else stdin
    output = sys.stdout if stdout is None else stdout
    log = sys.stderr if stderr is None else stderr
    registry = {t.name: t for t in tools}

    def dispatch(line):
        if line is None:
            return _error(-32600, "The request exceeds 4 MB.")
        try:
            request = json.loads(line.decode("utf-8"), parse_constant=_reject_number, parse_float=_float)
        except (ValueError, RecursionError):
            return _error(-32700, "Invalid JSON.")
        if (not isinstance(request, dict) or request.get("jsonrpc") != "2.0"
                or not isinstance(request.get("method"), str)
                or _type(request.get("id")) not in ("string", "integer", "number", "null")):
            return _error(-32600, "Invalid request.")
        if "id" not in request:
            return None
        rid = request["id"]
        method = request["method"]
        if method not in ("initialize", "ping", "tools/list", "tools/call"):
            return _error(-32601, "Unknown method.", rid)
        params = request.get("params", {})
        if not isinstance(params, dict):
            return _error(-32602, "Parameters must be an object.", rid)
        if method == "initialize":
            protocol = params.get("protocolVersion")
            result = {
                "protocolVersion": protocol if protocol in _VERSIONS else _VERSIONS[-1],
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": server_name, "version": version},
            }
            if instructions:
                result["instructions"] = instructions
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": [t.describe() for t in registry.values()]}
        else:
            name = params.get("name")
            if not isinstance(name, str) or name not in registry:
                return _error(-32602, "Unknown tool.", rid)
            result = _call(registry[name], params.get("arguments", {}), log)
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    # Only the saved stream carries protocol bytes, even when a handler prints.
    with redirect_stdout(log):
        for line in _lines(source):
            answer = dispatch(line)
            if answer is not None:
                message = _json(answer) + "\n"
                try:
                    if stdout is None and hasattr(output, "buffer"):
                        output.buffer.write(message.encode("utf-8"))
                    else:
                        output.write(message)
                    output.flush()
                except BrokenPipeError:
                    # Prevent a second flush during interpreter shutdown.
                    if stdout is None and hasattr(output, "buffer"):
                        with open(os.devnull, "w") as sink:
                            os.dup2(sink.fileno(), output.fileno())
                    break
    return 0
