"""Switches you between the two people you play, by changing what you may read.

    make play AS=engineer   you lose access to the restricted guides
    make play AS=security   you get it back

You need only one account. What makes someone part of the security team is one
Azure role on the storage container that holds the restricted guides. This file
gives you that role or takes it away, and waits until the search has noticed.
"""

import argparse
import json
import os
import subprocess
import time

from azure.core.exceptions import ClientAuthenticationError
from azure.search.documents.knowledgebases import KnowledgeBaseRetrievalClient
from azure.search.documents.knowledgebases.models import (
    AzureBlobKnowledgeSourceParams,
    KnowledgeBaseRetrievalRequest,
    KnowledgeRetrievalMinimalReasoningEffort,
    KnowledgeRetrievalSemanticIntent,
)
from dotenv import load_dotenv

from sign_in import my_credential, my_search_token

PEOPLE = ("security", "engineer")
# Reads the restricted guides, and uploads them when you deploy or reset.
ROLE = "Storage Blob Data Contributor"
ROLES_THAT_READ = (ROLE, "Storage Blob Data Reader", "Storage Blob Data Owner")
WAIT_MINUTES = 30


def switch_to(person: str, wait: bool = True) -> None:
    """Change your access, and wait until the search treats you as this person."""
    container = restricted_container()
    roles = my_reading_roles()
    mine = [role for role in roles if role["scope"].lower() == container.lower()]
    others = [role for role in roles if role not in mine]

    if person == "engineer":
        if others:
            found = ", ".join(f"{role['roleDefinitionName']} on {role['scope']}" for role in others)
            raise SwitchError(f"You can't play the engineer, because you can also read the guides through: {found}.")
        for role in mine:
            az("role", "assignment", "delete", "--ids", role["id"])
    elif not roles:
        az(
            "role", "assignment", "create", "--role", ROLE, "--scope", container,
            "--assignee-object-id", os.environ["USER_ID"], "--assignee-principal-type", "User",
        )  # fmt: skip
    if wait:
        wait_for_search(person)


def current_person() -> str:
    """Who you play, according to your Azure roles."""
    return "security" if my_reading_roles() else "engineer"


def restricted_container() -> str:
    return f"{os.environ['STORAGE_ID']}/blobServices/default/containers/restricted"


def my_reading_roles() -> list[dict]:
    """Your roles that can read the restricted guides, also those from a group or from higher up."""
    roles = az(
        "role", "assignment", "list", "--scope", restricted_container(),
        "--assignee-object-id", os.environ["USER_ID"], "--include-groups", "--include-inherited",
        # Without this, the Azure CLI looks up names in Microsoft Graph, which some organizations block.
        "--fill-principal-name", "false",
    )  # fmt: skip
    return [role for role in roles if role["roleDefinitionName"] in ROLES_THAT_READ]


def wait_for_search(person: str) -> None:
    """Azure and the search remember old access for a while, so ask until the answer is steady."""
    expected = person == "security"
    steady = 0
    print(f"Waiting until the search treats you as '{person}'. This can take 10 minutes or more.")
    end = time.monotonic() + WAIT_MINUTES * 60
    while time.monotonic() < end:
        steady = steady + 1 if can_read_restricted() == expected else 0
        if steady == 3:
            return
        time.sleep(5 if steady else 20)
    raise SwitchError(f"After {WAIT_MINUTES} minutes, the search still doesn't treat you as '{person}'.")


def can_read_restricted() -> bool:
    """Ask the search itself, with your token."""
    return "LC-401" in search_directly("What is the rule of LC-401?", my_search_token(), ["restricted"])


def search_directly(question: str, user_token: str | None, sources: list[str]) -> str:
    """Search Foundry IQ without the agent or a model. Returns the text of what it found."""
    client = KnowledgeBaseRetrievalClient(
        endpoint=os.environ["SEARCH_ENDPOINT"],
        credential=my_credential(),
        knowledge_base_name="compliance-guides",
        api_version="2026-10-01",
    )
    request = KnowledgeBaseRetrievalRequest(
        intents=[KnowledgeRetrievalSemanticIntent(search=question)],
        retrieval_reasoning_effort=KnowledgeRetrievalMinimalReasoningEffort(),
        output_mode="extractiveData",
        knowledge_source_params=[AzureBlobKnowledgeSourceParams(knowledge_source_name=name) for name in sources],
    )
    with client:
        result = client.retrieve(request, query_source_authorization=user_token)
    return " ".join(part.text or "" for message in result.response or [] for part in message.content or [])


def az(*arguments: str) -> list | dict | None:
    """Run an Azure CLI command and return its result."""
    result = subprocess.run(
        ["az", *arguments, "--only-show-errors", "--output", "json"], capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise SwitchError(result.stderr.strip())
    return json.loads(result.stdout) if result.stdout.strip() else None


class SwitchError(Exception):
    """Your access couldn't be changed."""


def main() -> None:
    parser = argparse.ArgumentParser(description="Play the security team or an engineer.")
    parser.add_argument("person", choices=PEOPLE)
    parser.add_argument("--no-wait", action="store_true", help="don't wait until the search has noticed")
    options = parser.parse_args()
    load_dotenv(os.environ.get("ENV_FILE", ".env"))
    try:
        switch_to(options.person, wait=not options.no_wait)
    except (SwitchError, ClientAuthenticationError) as error:
        raise SystemExit(str(error))
    print(f"You now play '{options.person}'.")


if __name__ == "__main__":
    main()
