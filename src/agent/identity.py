"""Finds out who is asking, from the token that their sign-in produced.

The client sends the person's own Entra token in a header. It never goes into
the conversation, so the model can't read it, change it or make one up.
"""

from agent_framework.foundry import InvalidHostedRequest, ResponsesRequest

USER_TOKEN_HEADER = "x-client-search-token"


def read_user_token(request: ResponsesRequest) -> str:
    """Return the caller's token, or refuse the request if there isn't one.

    This only checks that a token is there. Azure AI Search checks that it is
    genuine, and decides what its owner may read.
    """
    # Foundry can save a background request, headers included, to restart it later.
    # Refusing background requests keeps the token out of storage.
    if request.raw_request.get("background"):
        raise InvalidHostedRequest("This agent doesn't accept background requests.")

    token = request.client_headers.get(USER_TOKEN_HEADER, "").strip()
    if not token:
        raise InvalidHostedRequest("Sign in first: this request has no user token.")
    return token
