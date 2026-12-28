"""Proves that a conversation can be followed in the traces, and that they hold no user token.

This test waits for the trace to arrive, which can take several minutes.
"""

import json
import os
import subprocess
import time

import pytest

from chat import Conversation

QUESTION = "Which controls does billing-api fail? Then explain how to fix LC-101."
STEPS = ("invoke_agent", "chat", "execute_tool search_guides", "execute_tool list_findings", "compliance-tools")
WAIT_MINUTES = 15


def run_query(query: str) -> list[dict]:
    """Run a query in Log Analytics as yourself."""
    result = subprocess.run(
        [
            "az", "rest", "--method", "post",
            "--url", f"https://api.loganalytics.azure.com/v1/workspaces/{os.environ['WORKSPACE_ID']}/query",
            "--resource", "https://api.loganalytics.io",
            "--body", json.dumps({"query": query}),
        ],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    if result.returncode:
        raise RuntimeError(result.stderr)
    table = json.loads(result.stdout)["tables"][0]
    names = [column["name"] for column in table["columns"]]
    return [dict(zip(names, row, strict=True)) for row in table["rows"]]


def in_trace(trace_id: str) -> str:
    """The condition for one trace. AppGenAIContent names its column differently, and may not exist."""
    return f'(OperationId == "{trace_id}" or column_ifexists("TraceId", "") == "{trace_id}")'


@pytest.fixture(scope="module")
def trace_id() -> str:
    """Ask one question, and wait until every step has arrived, also those of the MCP server."""
    conversation = Conversation()
    conversation.send(QUESTION)
    query = f'union AppRequests, AppDependencies | where OperationId == "{conversation.trace_id}" | project Name = iff(AppRoleName == "compliance-tools", AppRoleName, Name)'
    names = []
    for _ in range(WAIT_MINUTES * 2):
        names = [row["Name"] for row in run_query(query)]
        if all(any(name.startswith(step) for name in names) for step in STEPS):
            return conversation.trace_id
        time.sleep(30)
    pytest.fail(f"After {WAIT_MINUTES} minutes, trace {conversation.trace_id} holds only: {names}")


def test_trace_shows_which_guide_was_found(trace_id):
    if os.environ.get("TRACE_CONTENT", "true").lower() == "false":
        pytest.skip("TRACE_CONTENT is false, so the traces don't hold what the search found.")
    # Azure keeps this text with the step or in AppGenAIContent, so look in both.
    rows = run_query(
        f"union isfuzzy=true AppDependencies, AppGenAIContent | where {in_trace(trace_id)}"
        ' | where tostring(pack_all()) contains "lc-101-public-storage.md" | take 1'
    )
    assert rows


def test_trace_holds_no_user_token(trace_id):
    # Every Entra token starts with one of these two. Never put a real token in a query, because queries can be logged too.
    rows = run_query(
        "union isfuzzy=true AppRequests, AppDependencies, AppTraces, AppExceptions, AppEvents, AppGenAIContent"
        f" | where {in_trace(trace_id)}"
        ' | where tostring(pack_all()) matches regex "eyJ(0eX|hbG)" | project Type | take 5'
    )
    assert not rows
