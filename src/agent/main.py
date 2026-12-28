"""Starts the agent. Foundry runs this file inside a container.

A new agent is made for every request, because its search tool belongs to the
person who sent that request.
"""

import os
from pathlib import Path

from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient, ResponsesHostServer, ResponsesRequest
from azure.identity.aio import DefaultAzureCredential

from identity import read_user_token
from knowledge import create_search_tool

INSTRUCTIONS = Path(__file__).with_name("instructions.md").read_text(encoding="utf-8")

# The agent's own identity. Foundry provides it, so there is no key or secret.
credential = DefaultAzureCredential()


def create_agent(*, request: ResponsesRequest) -> Agent:
    user_token = read_user_token(request)
    return Agent(
        client=FoundryChatClient(
            project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
            model=os.environ["CHAT_MODEL"],
            credential=credential,
        ),
        name=os.environ.get("FOUNDRY_AGENT_NAME", "agent"),
        instructions=INSTRUCTIONS,
        tools=[create_search_tool(credential, user_token)],
    )


if __name__ == "__main__":
    ResponsesHostServer(agent=create_agent).run()
