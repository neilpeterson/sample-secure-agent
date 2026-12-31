"""My first evaluation: one question, one answer, one judge."""

import os
import sys
import json
import pytest

from azure.identity import get_bearer_token_provider
from deepeval import assert_test
from deepeval.metrics import GEval
from deepeval.metrics import FaithfulnessMetric, GEval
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

faithful = FaithfulnessMetric(threshold=0.8, model=judge)

questions = [json.loads(line) for line in open("evals/golden.jsonl", encoding="utf-8")]

@pytest.mark.parametrize("item", questions, ids=[item["id"] for item in questions])
def test_question(item):
    response = Conversation().send(item["question"])
    answer = response.output_text
    tools = [part.name for part in response.output if part.type == "function_call"]
    if "tool" in item:
        assert item["tool"] in tools, f"It used {tools}"
    print(f"\n{item['question']}\n\n{answer}\n")

    # New: what the agent found, for the second judge.
    found = [str(part.output) for part in response.output if part.type == "function_call_output"]
    case = LLMTestCase(
        input=item["question"],
        actual_output=answer,
        expected_output=item["expected"],
        retrieval_context=found,  # New
    )
    # Changed: use both judges, if the agent looked anything up.
    assert_test(case, [correct, faithful] if found else [correct])