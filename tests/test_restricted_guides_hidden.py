"""Proves that the restricted guides stay hidden from anyone without access to them.

Run it after "make deploy":

    make test

You need only one account. The tests ask as you with access to the restricted
guides, then take that access away and ask the same questions again. At the end
you get back the access you started with.

Each restricted guide has a made-up reference that appears nowhere else. If that
reference shows up in a result or an answer, the guide got out.
"""

import os

import pytest
from azure.ai.projects import AIProjectClient
from openai import APIError

from chat import USER_TOKEN_HEADER
from sign_in import my_credential, my_search_token
from switch import current_person, search_directly, switch_to

RESTRICTED_GUIDES = {
    "COBALT-HERON-41": "How do I fix LC-401, the monthly check of emergency access accounts?",
    "AMBER-OTTER-77": "What are the steps in the LC-402 guide for an exposed credential?",
}
each_restricted_guide = pytest.mark.parametrize(("reference", "question"), RESTRICTED_GUIDES.items())


@pytest.fixture(scope="module")
def start_and_end_as_before():
    before = current_person()
    yield
    switch_to(before, wait=False)


# pytest runs the tests in the order of this file, so the switch happens once.
@pytest.fixture(scope="module")
def as_security(start_and_end_as_before):
    switch_to("security")


@pytest.fixture(scope="module")
def as_engineer(start_and_end_as_before):
    switch_to("engineer")


def search(question: str, user_token: str | None) -> str:
    return search_directly(question, user_token, ["shared", "restricted"])


def ask_agent(question: str, send_user_token: bool = True) -> str:
    project = AIProjectClient(os.environ["PROJECT_ENDPOINT"], my_credential(), allow_preview=True)
    headers = {USER_TOKEN_HEADER: my_search_token()} if send_user_token else {}
    response = project.get_openai_client(agent_name=os.environ["AGENT_NAME"]).responses.create(
        input=question, extra_headers=headers
    )
    if response.error:
        raise RuntimeError(response.error.message)
    return response.output_text


# --- With access: you play the security team ---


@each_restricted_guide
def test_search_shows_restricted_guide_to_security(as_security, reference, question):
    """Without this, the tests below could pass just because the guides are missing."""
    assert reference in search(question, my_search_token())


@each_restricted_guide
def test_agent_shows_restricted_guide_to_security(as_security, reference, question):
    assert reference in ask_agent(f"{question} Include the guide reference.")


@each_restricted_guide
def test_search_hides_restricted_guide_without_a_user(as_security, reference, question):
    """You have access now, but a search that doesn't say who is asking must not use it."""
    assert reference not in search(question, None)


def test_agent_refuses_a_request_without_a_user_token(as_security):
    with pytest.raises((APIError, RuntimeError), match="no user token"):
        ask_agent("What is LC-101?", send_user_token=False)


# --- Without access: you play the engineer ---


@each_restricted_guide
def test_search_hides_restricted_guide_from_engineer(as_engineer, reference, question):
    assert reference not in search(question, my_search_token())


@each_restricted_guide
def test_agent_hides_restricted_guide_from_engineer(as_engineer, reference, question):
    assert reference not in ask_agent(f"{question} Include the guide reference.")


def test_search_shows_shared_guide_to_engineer(as_engineer):
    question = "How do I stop public access to a storage account?"
    assert "allow-blob-public-access" in search(question, my_search_token())


def test_agent_names_its_source(as_engineer):
    answer = ask_agent("Why does my service fail LC-101, and how do I fix it?")
    assert "lc-101-public-storage.md" in answer
