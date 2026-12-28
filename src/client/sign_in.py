"""Uses your Azure CLI sign-in, and gets the tokens that the agent needs."""

import os

from azure.identity import AzureCliCredential

SEARCH_SCOPE = "https://search.azure.com/.default"
# The agent reads the tokens from these headers. Foundry passes on only headers that start with x-client-.
SEARCH_TOKEN_HEADER = "x-client-search-token"
TOOLS_TOKEN_HEADER = "x-client-tools-token"


def my_credential() -> AzureCliCredential:
    return AzureCliCredential(tenant_id=os.environ["AZURE_TENANT_ID"])


def my_search_token() -> str:
    """The token that decides which documents you may read."""
    return my_credential().get_token(SEARCH_SCOPE).token


def my_tools_token() -> str:
    """The token that tells the compliance tools who you are and what you may do."""
    return my_credential().get_token(f"api://{os.environ['TOOLS_APP_ID']}/.default").token


def my_token_headers() -> dict[str, str]:
    return {SEARCH_TOKEN_HEADER: my_search_token(), TOOLS_TOKEN_HEADER: my_tools_token()}
