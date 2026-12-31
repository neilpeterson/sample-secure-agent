"""My first evaluation: one question, one answer, one judge."""

import os
import sys

from azure.identity import get_bearer_token_provider
from deepeval import assert_test
from deepeval.metrics import GEval
from deepeval.models import AzureOpenAIModel
from deepeval.test_case import LLMTestCase, SingleTurnParams
from dotenv import load_dotenv

sys.path.append("src/client")

# Import the conversation client and sign-in credentials (this is our code).
from chat import Conversation
from sign_in import my_credential

load_dotenv(".env")

# The judge: a model in Foundry that scores the answer. It uses your own sign-in.
judge = AzureOpenAIModel(
    model=os.environ["CHAT_MODEL"],
    deployment_name=os.environ["CHAT_MODEL"],
    base_url=os.environ["OPENAI_ENDPOINT"],
    api_version="2024-10-21",
    azure_ad_token_provider=get_bearer_token_provider(
        my_credential(), "https://cognitiveservices.azure.com/.default"
    ),
)

# The rule: what the judge looks for.
correct = GEval(
    name="Correct",
    criteria="Does the actual output make the same point as the expected output? Extra detail is fine.",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT, SingleTurnParams.EXPECTED_OUTPUT],
    threshold=0.7,
    model=judge,
)


def test_teams():
    question = "How many controls are there?"
    # answer = "We don't measure teams, we measure services. The teams each own some of the controls." # Passes
    # answer = "We measure compliance against four teams: Platform, Identity, Security and Operations." # Fails
    answer = Conversation().ask(question)
    print(answer)

    case = LLMTestCase(
        input=question,
        actual_output=answer,
        expected_output="There are 8 controlls.",
    )
    assert_test(case, [correct])