"""Finds out who is asking, from the tokens that their sign-in produced.

The client sends the person's own Entra tokens in two headers, one for the search
and one for the compliance tools. They never go into the conversation, so the
model can't read them, change them or make one up.
"""

from agent_framework.foundry import InvalidHostedRequest, ResponsesRequest

SEARCH_TOKEN_HEADER = "x-client-search-token"
TOOLS_TOKEN_HEADER = "x-client-tools-token"


def read_user_tokens(request: ResponsesRequest) -> tuple[str, str]:
    """Return the caller's tokens for the search and the tools, or refuse the request if one is missing.

    This only checks that the tokens are there. Azure AI Search and the MCP server
    each check that theirs is genuine, and decide what its owner may do.
    """
    # Foundry can save a background request, headers included, to restart it later.
    # Refusing background requests keeps the tokens out of storage.
    if request.raw_request.get("background"):
        raise InvalidHostedRequest("This agent doesn't accept background requests.")

    tokens = [request.client_headers.get(name, "").strip() for name in (SEARCH_TOKEN_HEADER, TOOLS_TOKEN_HEADER)]
    if not all(tokens):
        raise InvalidHostedRequest("Sign in first: this request has no user token.")
    return tokens[0], tokens[1]
