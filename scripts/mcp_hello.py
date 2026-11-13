"""Trivial MCP server for the Day 1 connectivity test (D-005).

It exposes one fake tool, `measure_voltage`, that always answers 2.5 V. If Codex CLI or
Claude Desktop can list and call it, MCP works on this machine and Week 6 can use it.

Run by hand (it waits silently for a client on stdin/stdout; Ctrl-C to stop):
    uv run --with "mcp>=2,<3" scripts/mcp_hello.py
`--with` pulls the official MCP Python SDK (v2; FastMCP was renamed MCPServer) into a
throwaway env, so pyproject.toml does not change yet. It becomes a real dependency in Week 6.
"""

from mcp.server.mcpserver import MCPServer

server = MCPServer("benchagent-hello")


@server.tool()
def measure_voltage(node: str) -> str:
    """Measure the DC voltage at a circuit node (fake: always 2.5 V)."""
    return f"v({node}) = 2.5 V"


if __name__ == "__main__":
    server.run()  # stdio transport
