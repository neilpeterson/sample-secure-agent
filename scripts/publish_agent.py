"""Publishes a new version of the agent in Foundry, and waits until it runs.

    python scripts/publish_agent.py <image>

It saves the ID of the agent's own identity in .env, so that deploy.ps1 can
give that identity access.
"""

import os
import sys
import time
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    AgentEndpointProtocol,
    ContainerConfiguration,
    HostedAgentDefinition,
    ProtocolVersionRecord,
)
from azure.core.exceptions import HttpResponseError
from azure.identity import AzureCliCredential
from dotenv import load_dotenv, set_key

from load_documents import KNOWLEDGE_BASE, SOURCES

ENV_FILE = Path(__file__).parents[1] / os.environ.get("ENV_FILE", ".env")


def main(image: str) -> None:
    load_dotenv(ENV_FILE)
    name = os.environ["AGENT_NAME"]
    project = AIProjectClient(
        endpoint=os.environ["PROJECT_ENDPOINT"],
        credential=AzureCliCredential(tenant_id=os.environ["AZURE_TENANT_ID"]),
        allow_preview=True,
    )

    definition = HostedAgentDefinition(
        protocol_versions=[ProtocolVersionRecord(protocol=AgentEndpointProtocol.RESPONSES, version="2.0.0")],
        cpu="1",
        memory="2Gi",
        container_configuration=ContainerConfiguration(image=image),
        # Addresses and names only. These settings are visible in Foundry.
        environment_variables={
            "CHAT_MODEL": os.environ["CHAT_MODEL"],
            "SEARCH_ENDPOINT": os.environ["SEARCH_ENDPOINT"],
            "KNOWLEDGE_BASE": KNOWLEDGE_BASE,
            "KNOWLEDGE_SOURCES": ",".join(SOURCES),
            "TOOLS_URL": os.environ["TOOLS_URL"],
            "PYTHONNOUSERSITE": "1",
            # Whether traces hold the questions, the answers and the passages, or only the steps.
            "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": os.environ.get("TRACE_CONTENT", "true"),
        },
    )
    version = create_version(project, name, definition)
    print(f"Created version {version.version}. Waiting for it to start.")
    version = wait_until_active(project, name, version.version)

    set_key(ENV_FILE, "AGENT_PRINCIPAL_ID", version.instance_identity.principal_id, quote_mode="never")
    print(f"The agent '{name}' is running.")


def create_version(project: AIProjectClient, name: str, definition: HostedAgentDefinition):
    """Try again for up to 10 minutes, because new Azure access takes time to work."""
    for attempt in range(10):
        try:
            return project.agents.create_version(agent_name=name, definition=definition)
        except HttpResponseError as error:
            if error.status_code not in (401, 403) or attempt == 9:
                raise
            print("Access may not be ready yet. Trying again in 60 seconds.")
            time.sleep(60)


def wait_until_active(project: AIProjectClient, name: str, number: str):
    for _ in range(60):
        version = project.agents.get_version(agent_name=name, agent_version=number)
        if version["status"] == "active":
            return version
        if version["status"] == "failed":
            raise SystemExit(f"Foundry couldn't start the agent: {version.get('error')}")
        time.sleep(10)
    raise SystemExit("The agent was still starting after 10 minutes. Look at it in the Foundry portal.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/publish_agent.py <image>")
    main(sys.argv[1])
