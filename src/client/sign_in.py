"""Signs a person in through the Azure CLI, and gets the tokens the agent needs.

You can be signed in as two people at once. Each has their own Azure CLI folder:
  me        your normal Azure CLI sign-in
  engineer  a second sign-in, kept in ~/.azure-larkfield-engineer
"""

import os
import threading
from pathlib import Path

from azure.identity import AzureCliCredential

PEOPLE = ("me", "engineer")
ENGINEER_FOLDER = Path.home() / ".azure-larkfield-engineer"
SEARCH_SCOPE = "https://search.azure.com/.default"

# The folder is chosen with an environment variable, which the whole program
# shares. Only one person at a time may get a token, or they could be mixed up.
_one_at_a_time = threading.Lock()


class PersonCredential:
    """An Azure CLI credential that always uses the sign-in of one person."""

    def __init__(self, person: str) -> None:
        if person not in PEOPLE:
            raise ValueError(f"Unknown person '{person}'. Choose one of: {', '.join(PEOPLE)}.")
        self._folder = str(ENGINEER_FOLDER) if person == "engineer" else None
        self._cli = AzureCliCredential(tenant_id=os.environ["AZURE_TENANT_ID"])

    def get_token(self, *scopes: str, **options):
        # The Azure CLI picks its sign-in from this variable, so set it only
        # for the moment it takes to get the token.
        with _one_at_a_time:
            before = os.environ.get("AZURE_CONFIG_DIR")
            if self._folder:
                os.environ["AZURE_CONFIG_DIR"] = self._folder
            try:
                return self._cli.get_token(*scopes, **options)
            finally:
                if before is None:
                    os.environ.pop("AZURE_CONFIG_DIR", None)
                else:
                    os.environ["AZURE_CONFIG_DIR"] = before

    def search_token(self) -> str:
        """The token that decides which documents this person may read."""
        return self.get_token(SEARCH_SCOPE).token
