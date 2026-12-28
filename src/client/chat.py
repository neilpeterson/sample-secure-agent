"""A small command-line chat with the agent, signed in as you.

    make chat
"""

import os
import secrets

from azure.ai.projects import AIProjectClient
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError
from dotenv import load_dotenv
from openai import APIError, omit

from sign_in import my_credential, my_search_token
from switch import can_read_restricted

USER_TOKEN_HEADER = "x-client-search-token"


class Conversation:
    """One conversation between you and the agent."""

    def __init__(self) -> None:
        project = AIProjectClient(
            endpoint=os.environ["PROJECT_ENDPOINT"], credential=my_credential(), allow_preview=True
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
            # Foundry refuses a null here, so leave it out of the first question.
            previous_response_id=self._last_response_id or omit,
            extra_headers={
                USER_TOKEN_HEADER: my_search_token(),
                # The standard header for a trace: version, trace ID, ID of this step, and "record it".
                "traceparent": f"00-{self.trace_id}-{secrets.token_hex(8)}-01",
            },
        )
        if response.error:
            raise RuntimeError(response.error.message)
        self._last_response_id = response.id
        return response


def main() -> None:
    load_dotenv()
    try:
        person = "security" if can_read_restricted() else "engineer"
    except ClientAuthenticationError:
        raise SystemExit('You aren\'t signed in. Run "az login".')
    except HttpResponseError as error:
        raise SystemExit(f"The search refused you. New access can take 10 minutes to work.\n{error.message}")
    conversation = Conversation()
    print(f"You play '{person}'. Press Enter on an empty line to stop.")
    print(f"Trace ID: {conversation.trace_id}\n")
    while question := input("You: ").strip():
        try:
            print(f"\nAgent: {conversation.ask(question)}\n")
        except ClientAuthenticationError:
            print('\nYou aren\'t signed in any more. Run "az login" in another window.\n')
        except (APIError, RuntimeError) as error:
            print(f"\nThe agent couldn't answer: {error}\n")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print()
