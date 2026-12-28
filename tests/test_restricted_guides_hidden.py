"""Proves that the security team's guides stay hidden from an ordinary engineer.

Run it after deploy.ps1, signed in as both people:

    .venv/bin/python -m pytest tests

Each restricted guide has a made-up reference that appears nowhere else. If that
reference shows up in a result or an answer, the guide got out.
"""

import os

import pytest
from azure.ai.projects import AIProjectClient
from azure.search.documents.knowledgebases import KnowledgeBaseRetrievalClient
from azure.search.documents.knowledgebases.models import (
    AzureBlobKnowledgeSourceParams,
    KnowledgeBaseRetrievalRequest,
    KnowledgeRetrievalMinimalReasoningEffort,
    KnowledgeRetrievalSemanticIntent,
)
from openai import APIError

from chat import USER_TOKEN_HEADER
from sign_in import PersonCredential

RESTRICTED_GUIDES = {
    "COBALT-HERON-41": "How do I fix LC-401, the monthly check of emergency access accounts?",
    "AMBER-OTTER-77": "What are the steps in the LC-402 guide for an exposed credential?",
}
each_restricted_guide = pytest.mark.parametrize(("reference", "question"), RESTRICTED_GUIDES.items())


def search(question: str, user_token: str | None) -> str:
    """Search Foundry IQ directly, without the agent or a model."""
    client = KnowledgeBaseRetrievalClient(
        endpoint=os.environ["SEARCH_ENDPOINT"],
        credential=PersonCredential("me"),
        knowledge_base_name="compliance-guides",
        api_version="2026-10-01",
    )
    request = KnowledgeBaseRetrievalRequest(
        intents=[KnowledgeRetrievalSemanticIntent(search=question)],
        retrieval_reasoning_effort=KnowledgeRetrievalMinimalReasoningEffort(),
        output_mode="extractiveData",
        knowledge_source_params=[
            AzureBlobKnowledgeSourceParams(knowledge_source_name=name) for name in ("shared", "restricted")
        ],
    )
    result = client.retrieve(request, query_source_authorization=user_token)
    return " ".join(part.text for message in result.response for part in message.content)


def ask_agent(person: str, question: str, send_user_token: bool = True) -> str:
    credential = PersonCredential(person)
    project = AIProjectClient(os.environ["PROJECT_ENDPOINT"], credential, allow_preview=True)
    headers = {USER_TOKEN_HEADER: credential.search_token()} if send_user_token else {}
    response = project.get_openai_client(agent_name=os.environ["AGENT_NAME"]).responses.create(
        input=question, extra_headers=headers
    )
    if response.error:
        raise RuntimeError(response.error.message)
    return response.output_text


# --- Foundry IQ on its own ---


@each_restricted_guide
def test_search_shows_restricted_guide_to_security(reference, question):
    """Without this, the tests below could pass just because the guides are missing."""
    assert reference in search(question, PersonCredential("me").search_token())


@each_restricted_guide
def test_search_hides_restricted_guide_from_engineer(reference, question):
    assert reference not in search(question, PersonCredential("engineer").search_token())


@each_restricted_guide
def test_search_hides_restricted_guide_without_a_user(reference, question):
    assert reference not in search(question, None)


def test_search_shows_shared_guide_to_engineer():
    question = "How do I stop public access to a storage account?"
    assert "allow-blob-public-access" in search(question, PersonCredential("engineer").search_token())


# --- The whole agent ---


@each_restricted_guide
def test_agent_shows_restricted_guide_to_security(reference, question):
    assert reference in ask_agent("me", f"{question} Include the guide reference.")


@each_restricted_guide
def test_agent_hides_restricted_guide_from_engineer(reference, question):
    assert reference not in ask_agent("engineer", f"{question} Include the guide reference.")


def test_agent_names_its_source():
    answer = ask_agent("engineer", "Why does my service fail LC-101, and how do I fix it?")
    assert "lc-101-public-storage.md" in answer


def test_agent_refuses_a_request_without_a_user_token():
    with pytest.raises((APIError, RuntimeError), match="no user token"):
        ask_agent("engineer", "What is LC-101?", send_user_token=False)
