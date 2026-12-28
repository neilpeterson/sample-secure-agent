"""Uses your Azure CLI sign-in, and gets the tokens that the agent needs."""

import os

from azure.identity import AzureCliCredential

SEARCH_SCOPE = "https://search.azure.com/.default"


def my_credential() -> AzureCliCredential:
    return AzureCliCredential(tenant_id=os.environ["AZURE_TENANT_ID"])


def my_search_token() -> str:
    """The token that decides which documents you may read."""
    return my_credential().get_token(SEARCH_SCOPE).token
