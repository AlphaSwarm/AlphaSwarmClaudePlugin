"""Assemble the tools available in this installation."""

from importlib import import_module


def collect():
    from . import tools_demo

    tools = list(tools_demo.TOOLS)
    module = __package__ + ".tools_client"
    try:
        client = import_module(module)
    except ModuleNotFoundError as exc:
        if exc.name != module:
            raise
    else:
        tools.extend(client.TOOLS)

    seen = set()
    for tool in tools:
        if tool.name in seen:
            raise ValueError(f"Duplicate tool name: {tool.name}")
        seen.add(tool.name)
    return tools
