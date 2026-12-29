"""Lets an approver decide on requests, outside the chat.

    make approve

It calls the MCP server directly, with your own sign-in. The server checks that
you are an approver, and refuses if the request is your own.
"""

import os

import requests
from azure.core.exceptions import ClientAuthenticationError
from dotenv import load_dotenv

from sign_in import my_tools_token

DECISIONS = {"a": "approved", "r": "rejected"}


def call_server(method: str, path: str, **options) -> requests.Response:
    return requests.request(
        method,
        f"{os.environ['TOOLS_URL']}{path}",
        headers={"Authorization": f"Bearer {my_tools_token()}"},
        timeout=60,
        **options,
    )


def main() -> None:
    load_dotenv(os.environ.get("ENV_FILE", ".env"))
    response = call_server("GET", "/requests")
    if not response.ok:
        raise SystemExit(f"The server refused: {response.text}")
    waiting = response.json()
    if not waiting:
        print("No requests are waiting for a decision.")
    for request in waiting:
        print(f"\n{request['requested_by']} asks for: {request['change']} for {request['control']} on {request['service']}")
        print(f"Reason: {request['reason']}")
        answer = input("Approve, reject or skip? [a/r/s] ").strip().lower()
        if answer not in DECISIONS:
            print("Skipped.")
            continue
        path = f"/requests/{request['service']}/{request['id']}"
        result = call_server("POST", path, json={"decision": DECISIONS[answer]}).json()
        print(result.get("error") or f"Recorded: {result['status']}.")


if __name__ == "__main__":
    try:
        main()
    except ClientAuthenticationError as error:
        raise SystemExit(f'You aren\'t signed in. Run "az login".\n{error}')
    except (EOFError, KeyboardInterrupt):
        print()
