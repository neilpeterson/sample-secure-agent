"""Connects the agent to the MCP server, as the person who is asking.

The server decides what may happen. This file only says where the server is, and
sends the person's token along with every call.
"""

import os

from agent_framework import MCPStreamableHTTPTool

# Only these. If the server ever offers more, the agent doesn't get it by itself.
TOOLS = ["list_findings", "run_saved_query", "request_change", "apply_change"]


def connect_compliance_tools(user_token: str) -> MCPStreamableHTTPTool:
    return MCPStreamableHTTPTool(
        name="compliance",
        url=f"{os.environ['TOOLS_URL']}/mcp",
        allowed_tools=TOOLS,
        load_prompts=False,
        approval_mode="never_require",
        # The model never sees this header. It goes only to the address above.
        static_headers={"Authorization": f"Bearer {user_token}"},
    )
