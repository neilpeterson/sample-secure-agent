"""The MCP server: four tools for the agent, and an endpoint for approvers.

MCP is a standard way to offer tools to an agent. The agent calls the tools with
the token of the person who is chatting. Approvers don't go through the agent:
they use their own command, which calls /requests.
"""

import os
from collections.abc import Awaitable
from typing import Annotated, Any, Literal

from azure.identity import DefaultAzureCredential as TracesCredential
from azure.identity.aio import DefaultAzureCredential
from azure.monitor.opentelemetry import configure_azure_monitor
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse

from auth import ISSUERS, MAY_APPROVE, MAY_USE_TOOLS, Person, TokenChecker, caller, person_from_header
from saved_queries import QUERIES, SavedQueries
from store import Refused, Store

# The server's own identity. It reads the logs and writes the table.
credential = DefaultAzureCredential()
store = Store(credential)
queries = SavedQueries(credential)

server = MCPServer(
    "compliance",
    token_verifier=TokenChecker(),
    auth=AuthSettings(
        issuer_url=ISSUERS[0],
        resource_server_url=None,
        required_scopes=[MAY_USE_TOOLS],
    ),
)

Service = Annotated[str, Field(description="The name of the service, such as billing-api.", max_length=40)]
# LC-401 and LC-402 are left out. They belong to the security team, and these tools are for every engineer.
Control = Literal["LC-101", "LC-102", "LC-201", "LC-202", "LC-301", "LC-302"]
Change = Annotated[Literal["fix", "exception"], Field(description="Fix it now, or allow it for at most 90 days.")]
Reason = Annotated[
    str,
    Field(
        description="Why, in the person's own words. For an exception, also what lowers the risk until then.",
        min_length=10,
        max_length=500,
    ),
]

# Naming the type makes the server return data instead of text.
Result = dict[str, Any]


@server.tool()
async def list_findings(service: Service) -> Result:
    """List the controls that a service fails, and the person's own requests for that service."""
    return await answer(_list_findings(service))


async def _list_findings(service: str) -> dict:
    return {"findings": await store.findings(service), "your_requests": await store.own_requests(caller(), service)}


@server.tool()
async def run_saved_query(control: Control, service: Service) -> Result:
    """Run the saved query of a control for one service. It shows exactly what failed."""
    return await answer(_run_saved_query(control, service))


async def _run_saved_query(control: str, service: str) -> dict:
    await store.findings(service)  # Refuses a service that doesn't exist.
    return await queries.run(control, service)


@server.tool()
async def request_change(control: Control, service: Service, change: Change, reason: Reason) -> Result:
    """Ask for a fix or an exception. A person on the security team decides, outside this chat."""
    return await answer(_request_change(control, service, change, reason))


async def _request_change(control: str, service: str, change: str, reason: str) -> dict:
    return {"request": await store.create_request(caller(), service, control, change, reason)}


@server.tool()
async def apply_change(control: Control, service: Service, change: Change) -> Result:
    """Make a change that was approved. Without a recorded approval, this does nothing."""
    return await answer(_apply_change(control, service, change))


async def _apply_change(control: str, service: str, change: str) -> dict:
    return {"done": await store.apply(caller(), service, control, change)}


async def answer(work: Awaitable[dict]) -> dict:
    """Return the result as JSON. A refusal is an answer too, so that the model can explain it."""
    try:
        return await work
    except Refused as reason:
        return {"refused": str(reason)}


# ------------------------------------------------------------- For approvers


async def approver(request: Request) -> Person | JSONResponse:
    person = await person_from_header(request.headers.get("authorization"))
    if not person:
        return JSONResponse({"error": "Sign in first."}, status_code=401)
    if MAY_APPROVE not in person.roles:
        return JSONResponse({"error": f"You need the role {MAY_APPROVE}."}, status_code=403)
    return person


@server.custom_route("/requests", methods=["GET"])
async def list_requests(request: Request) -> JSONResponse:
    person = await approver(request)
    return person if isinstance(person, JSONResponse) else JSONResponse(await store.pending_requests())


@server.custom_route("/requests/{service}/{request_id}", methods=["POST"])
async def decide(request: Request) -> JSONResponse:
    person = await approver(request)
    if isinstance(person, JSONResponse):
        return person
    try:
        body = await request.json()
    except ValueError:
        body = None
    decision = body.get("decision") if isinstance(body, dict) else None
    if decision not in ("approved", "rejected"):
        return JSONResponse({"error": "The decision must be 'approved' or 'rejected'."}, status_code=400)
    try:
        await store.decide(person, request.path_params["service"], request.path_params["request_id"], decision)
    except Refused as reason:
        return JSONResponse({"error": str(reason)}, status_code=409)
    return JSONResponse({"status": decision})


if __name__ == "__main__":
    import uvicorn

    assert set(Control.__args__) == QUERIES.keys(), "Every control needs exactly one saved query."
    # Records each step under the same trace ID as the agent. Never the request headers, because they hold the token.
    configure_azure_monitor(credential=TracesCredential())
    uvicorn.run(
        # Each call stands on its own, so any copy of this server can answer it.
        server.streamable_http_app(stateless_http=True, json_response=True, host="0.0.0.0"),
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8080")),
    )
