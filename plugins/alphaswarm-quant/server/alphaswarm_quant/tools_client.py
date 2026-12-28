"""Read-only tools for the workspace selected in the user's AlphaSwarm CLI."""

from . import cli_bridge
from .rpc import Tool, ToolError, checked_arguments
from .tools_demo import BOUNDARY


def _text(profile, key):
    value = profile.get(key)
    return value.strip() if isinstance(value, str) and value.strip() else None


def _workspace(context, result):
    """Report a saved selection, but verify it only from outgoing headers."""
    if not isinstance(context, dict):
        result["reason"] = "The CLI did not return a workspace context."
        return
    identity = context.get("identity")
    if isinstance(identity, dict):
        if identity.get("active") is False:
            result.update(signed_in=False, principal=None, reason="The CLI sign-in is inactive.")
            return
        subject = _text(identity, "sub")
        if subject and result["principal"] and subject != result["principal"]:
            result.update(principal=None, reason="The signed-in account changed during the check.")
            return

    active = context.get("active_context")
    headers = context.get("tenancy_headers")
    selected = _text(active, "active_workspace_id") if isinstance(active, dict) else None
    header = _text(headers, "X-AlphaSwarm-Workspace") if isinstance(headers, dict) else None
    workspace = selected or header
    if selected and header and selected != header:
        result["reason"] = "The CLI reported conflicting workspace selections."
    elif not workspace or "[removed]" in workspace:
        result["reason"] = "The CLI did not identify a selected workspace."
    elif not header:
        result.update(workspace=selected,
                      reason="The CLI showed a saved workspace without an outgoing workspace header.")
    else:
        result.update(workspace=header, workspace_verified=True)


def _status():
    result = {"cli_installed": False, "cli_version": None, "signed_in": None,
              "workspace": None, "workspace_verified": False, "principal": None, "reason": None,
              "found_through": None, "shell_uses_same_program": None}
    removed = 0
    try:
        program, result["found_through"], result["shell_uses_same_program"] = cli_bridge.installation()
        result["cli_version"], removed = cli_bridge.version(program)
        profile, count = cli_bridge.read("client_status", {}, program)
    except ToolError as exc:
        if exc.code == "signed_out":
            result.update(cli_installed=True, signed_in=False)
        elif exc.code == "cli_not_installed":
            result.update(cli_version=None, found_through=None, shell_uses_same_program=None)
        else:
            raise
        result["reason"] = exc.message
        return result, removed

    if not isinstance(profile, dict):
        raise ToolError("unreadable_answer", "The CLI did not return a sign-in profile.")
    principal = _text(profile, "sub")
    active = profile.get("active")
    if "active" not in profile and principal:
        active = True
    result.update(cli_installed=True, signed_in=active if isinstance(active, bool) else None,
                  reason=_text(profile, "reason"))
    removed += count
    if active is not True:
        result["reason"] = result["reason"] or "The CLI did not confirm an active sign-in."
        return result, removed
    result["principal"] = principal
    resolved = profile.get("resolved_context")
    if isinstance(resolved, dict) and resolved.get("status") != "available":
        result["reason"] = (_text(resolved, "reason") or result["reason"]
                            or "The CLI could not resolve a workspace for this account.")
        return result, removed
    try:
        context, count = cli_bridge.read("context_show", {}, program)
    except ToolError as exc:
        if exc.code == "signed_out":
            result.update(signed_in=False, principal=None)
        result["reason"] = exc.message
        return result, removed
    _workspace(context, result)
    return result, removed + count


def _truncate(value):
    """Limit each list and count the omitted entries in the returned answer."""
    omitted = 0

    def visit(item):
        nonlocal omitted
        if isinstance(item, list):
            omitted += max(0, len(item) - 50)
            del item[50:]
            for child in item:
                visit(child)
        elif isinstance(item, dict):
            for child in item.values():
                visit(child)

    visit(value)
    return omitted


def _tool(name, title, description, fields):
    schema = {"type": "object", "properties": fields, "required": list(fields),
              "additionalProperties": False}

    def handle(arguments):
        arguments = checked_arguments(schema, arguments)
        notes = ["Access depends on the current CLI sign-in and permissions.",
                 "A null field means the CLI did not supply that detail."]
        if name == "client_status":
            result, removed = _status()
        else:
            answer, removed = cli_bridge.read(name, arguments)
            omitted = _truncate(answer)
            result = {"answer": answer, "truncated": omitted}
        return {
            "ok": True, "tool": name, "mode": "client",
            "data": {"label": title, "source": "your AlphaSwarm workspace", "redacted": removed},
            "result": result, "assumptions": notes,
            "boundary": BOUNDARY,
        }

    return Tool(name, title, description + " This is a read-only check of your own AlphaSwarm workspace.",
                schema, handle)


AGENT = {"type": "string", "pattern": cli_bridge.NAME, "description": "Registered agent name."}
DATASET = {"type": "string", "pattern": cli_bridge.NAME, "description": "Dataset ID from the catalog."}
RUN_ID = {"type": "string", "pattern": cli_bridge.RUN_ID, "description": "ID of a recorded agent run."}
ROWS = {"type": "integer", "minimum": 1, "maximum": 20, "description": "Number of rows to request from the CLI."}

TOOLS = [
    _tool("client_status", "CLI and workspace access",
          "Check access before browsing. Returns CLI availability, version, sign-in state, verified workspace, "
          "principal, whether the shell uses the same CLI and any reason access is missing.", {}),
    _tool("client_examples", "Example agents",
          "Use to find examples. Returns agents marked as examples without starting one.", {}),
    _tool("client_agents", "Registered agents",
          "Use to find an agent by name. Returns the list of visible agent specifications.", {}),
    _tool("client_agent", "Agent details",
          "Inspect one registered agent by name. Returns its specification, including model, tools "
          "and guardrails when available.", {"name": AGENT}),
    _tool("client_runs", "Recent agent runs",
          "Use to find a past run. Returns recent runs with their IDs and status.", {}),
    _tool("client_run", "Recorded run details",
          "Look up one existing run by ID. Returns the recorded output and steps when available.",
          {"run_id": RUN_ID}),
    _tool("client_datasets", "Dataset catalog",
          "Use to find dataset IDs. Returns catalog entries if the CLI supplies JSON. "
          "A table-only response cannot be read.", {}),
    _tool("client_dataset", "Dataset details",
          "Look up a catalog entry by dataset ID. Returns the dataset metadata.", {"name": DATASET}),
    _tool("client_dataset_preview", "Dataset preview",
          "Preview a dataset by ID. Only the CLI applies the requested row limit through --rows. "
          "The plugin keeps up to 50 entries per list and reports the total omitted in truncated. "
          "CLI output is limited to 2 MB and the answer to 200,000 bytes.",
          {"name": DATASET, "rows": ROWS}),
    _tool("client_platform_status", "Platform health",
          "Check service availability. Returns overall health and individual service checks.", {}),
]
