"""Live look-ups and actions through MCP tools. No server is connected yet."""


class ConfirmationRequired(Exception):
    pass


async def call_tool(server: str, tool: str, arguments: dict, changes_data: bool, confirmed: bool = False):
    """`changes_data` comes from our own list of tools, never from what a server claims."""
    if changes_data and not confirmed:
        raise ConfirmationRequired(f"Confirm {server}.{tool} before it runs")
    raise NotImplementedError("MCP servers are not connected yet")
