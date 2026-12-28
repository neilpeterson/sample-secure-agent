"""A small command-line chat with the agent, signed in as you.

    make chat            chat as yourself
    make chat-engineer   chat as the test user
"""

import argparse
import os
import secrets

from azure.ai.projects import AIProjectClient
from azure.core.exceptions import ClientAuthenticationError
from dotenv import load_dotenv
from openai import APIError

from sign_in import PEOPLE, PersonCredential

USER_TOKEN_HEADER = "x-client-search-token"


class Conversation:
    """One conversation between one person and the agent."""

    def __init__(self, person: str) -> None:
        self._credential = PersonCredential(person)
        project = AIProjectClient(
            endpoint=os.environ["PROJECT_ENDPOINT"], credential=self._credential, allow_preview=True
        )
        self._agent = project.get_openai_client(agent_name=os.environ["AGENT_NAME"])
        self._last_response_id = None
        # Everything that happens in this conversation is recorded under this ID.
        self.trace_id = secrets.token_hex(16)

    def ask(self, question: str) -> str:
        return self.send(question).output_text

    def send(self, question: str):
        """Return the whole response: the answer, the searches behind it, and the tokens used."""
        # Get a fresh token each time, because they expire after about an hour.
        response = self._agent.responses.create(
            input=question,
            previous_response_id=self._last_response_id,
            extra_headers={
                USER_TOKEN_HEADER: self._credential.search_token(),
                # The standard header for a trace: version, trace ID, ID of this step, and "record it".
                "traceparent": f"00-{self.trace_id}-{secrets.token_hex(8)}-01",
            },
        )
        if response.error:
            raise RuntimeError(response.error.message)
        self._last_response_id = response.id
        return response


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with the agent.")
    parser.add_argument("--as", dest="person", choices=PEOPLE, default="me", help="who to sign in as")
    person = parser.parse_args().person

    load_dotenv()
    conversation = Conversation(person)
    print(f"Chatting as '{person}'. Press Enter on an empty line to stop.")
    print(f"Trace ID: {conversation.trace_id}\n")
    while question := input("You: ").strip():
        try:
            print(f"\nAgent: {conversation.ask(question)}\n")
        except ClientAuthenticationError:
            print("\nYou aren't signed in. The guide in docs/1-ask-the-agent.md shows how.\n")
        except (APIError, RuntimeError) as error:
            print(f"\nThe agent couldn't answer: {error}\n")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print()
