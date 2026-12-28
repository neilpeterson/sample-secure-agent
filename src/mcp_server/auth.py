"""Finds out who is calling, from their Entra token, and what they may do.

Every call to this server brings the person's own token. Entra signed it, so
nobody can change the name or the roles in it. A token that was made for another
service, such as the search, is refused here.
"""

import asyncio
import os
from dataclasses import dataclass

import jwt
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken

TENANT = os.environ["AZURE_TENANT_ID"]
APP_ID = os.environ["TOOLS_APP_ID"]
SCOPE = "use_tools"

# The app roles, which are given to people in the Entra admin center.
MAY_USE_TOOLS = "Tools.Use"
MAY_APPROVE = "Requests.Approve"

# Entra has two token formats. Which one it sends depends on the app registration.
ISSUERS = [f"https://login.microsoftonline.com/{TENANT}/v2.0", f"https://sts.windows.net/{TENANT}/"]
AUDIENCES = [APP_ID, f"api://{APP_ID}"]

_signing_keys = jwt.PyJWKClient(f"https://login.microsoftonline.com/{TENANT}/discovery/v2.0/keys")


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    roles: tuple[str, ...]


def read_token(token: str) -> Person | None:
    """Check the token, and return the person it belongs to. Returns None if anything is wrong."""
    try:
        claims = jwt.decode(
            token,
            _signing_keys.get_signing_key_from_jwt(token).key,
            algorithms=["RS256"],
            audience=AUDIENCES,
            issuer=ISSUERS,
            options={"require": ["exp", "iss", "aud", "oid", "tid"]},
        )
    except jwt.PyJWTError:
        return None
    # Only tokens of a signed-in person have this scope. An app on its own can't get in.
    if claims["tid"] != TENANT or SCOPE not in claims.get("scp", "").split():
        return None
    return Person(claims["oid"], claims.get("name", "Unknown"), tuple(claims.get("roles", [])))


async def person_from_header(header: str | None) -> Person | None:
    scheme, _, token = (header or "").partition(" ")
    if scheme.lower() != "bearer":
        return None
    return await asyncio.to_thread(read_token, token)


class TokenChecker:
    """Checks the token of every tool call, before the call reaches a tool."""

    async def verify_token(self, token: str) -> AccessToken | None:
        person = await asyncio.to_thread(read_token, token)
        if not person:
            return None
        # Pass on who it is, but not the token itself.
        return AccessToken(
            token="", client_id=APP_ID, subject=person.id, scopes=list(person.roles), claims={"name": person.name}
        )


def caller() -> Person:
    """The person behind the current tool call."""
    checked = get_access_token()
    if not checked or not checked.subject:
        raise PermissionError("This call has no signed-in user.")
    return Person(checked.subject, checked.claims["name"], tuple(checked.scopes))
