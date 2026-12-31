# 4. Evaluations

This guide teaches you what evaluations are, how teams use them, and how to write and run your own. You need no experience with them. The compliance agent in this project is the example.

1. [What an evaluation is](#1-what-an-evaluation-is)
2. [How evaluations are used](#2-how-evaluations-are-used)
3. [Common strategies](#3-common-strategies)
4. [Set up evaluations in this project](#4-set-up-evaluations-in-this-project)
5. [Run them locally](#5-run-them-locally)
6. [Run them in CI/CD](#6-run-them-in-cicd)
7. [Evaluate continuously](#7-evaluate-continuously)

## 1. What an evaluation is

An evaluation, or eval, is a test for something that uses AI. You give it an input, look at what comes out, and score how good that is.

Ordinary software gives the same output each time, so a test can compare it with one right answer. An AI agent is different:

- **It words things differently each time.** "Switch off key access" and "Disable shared keys" can both be right.
- **It can be partly right.** An answer can have the correct steps in a dangerous order.
- **It can be wrong and sound sure.** Nothing crashes, so nobody notices.

So an eval scores the answer instead of comparing text. Every eval has the same three parts:

| Part | What it is | Example |
| --- | --- | --- |
| **Input** | What you ask | "Can I switch the storage keys off today?" |
| **Output** | What the agent answers | "Yes, run this command." |
| **Grader** | What decides whether that is good | "It must say to wait until no app has used a key for 24 hours." |

Here the answer fails. It sounds helpful, but following it would break any app that still uses a key.

One result says little. Ask 50 such questions and 42 pass, and you have a number: 84%. Change the agent, ask again, and you know whether it got better.

## 2. How evaluations are used

Without evals, people change a prompt, try two questions, and decide that it "feels better". Evals replace that feeling with evidence. Teams use them to:

| Question | How evals answer it |
| --- | --- |
| Did my change help? | Run the same questions before and after |
| Did I break something that worked? | Run them on every change |
| Can I use a cheaper model? | Compare the scores, the cost and the speed |
| Is it good enough to release? | Agree on a score that it has to reach |
| Is it still good for real users? | Score real conversations after the release |

They fit around the work like this:

```mermaid
flowchart LR
    change[Change<br/>the agent] --> local[Run evals<br/>locally]
    local --> ci[Run evals<br/>in CI/CD]
    ci --> release[Release]
    release --> live[Evaluate<br/>continuously]
    live -- failures become<br/>new questions --> change
```

Everything before the release is called **offline evaluation**: you prepare the questions. Everything after it is **online evaluation**: real users ask them. You need both. Offline evals catch mistakes before anyone sees them, and online evals show you what you didn't think of.

## 3. Common strategies

There are two things to decide: what to score, and who scores it.

### What to score

An agent works in steps, and each can go wrong. If you score only the final answer, you know that something failed, but not what.

| What | The question it answers | Often called |
| --- | --- | --- |
| Search | Did it find the right text? | Retrieval, context relevance |
| Tools | Did it use the right tool, with the right values? | Tool correctness |
| Truthfulness | Is every claim backed by the text it found? | Groundedness, faithfulness |
| Answer | Is it correct and complete? | Correctness |
| Whole task | Did the person get what they needed? | Task completion |
| Price | How many tokens and seconds did it take? | Cost, latency |

### Who scores it

| Grader | Good for | Weak at |
| --- | --- | --- |
| **Code** | Facts: is a command in the answer, was a tool used? Fast, free, and always the same | Meaning. It fails a good answer that uses other words |
| **A model**, called LLM as a judge | Meaning: is the advice correct, are the steps in a safe order? | It costs money and makes mistakes, so you have to check it |
| **A person** | Deciding what "good" means, and checking the judge | Slow, so you can't do it for every answer |

Use code where you can, a judge where you must, and people to keep the judge honest.

### What works in practice

**Start by reading answers.** Read 20 to 50 real ones, mark each good or bad, and write one line on why. Then group your notes. This is called error analysis, and it tells you which evals you need. Scores that come with a tool, such as "helpfulness", don't know what matters to your users.

**Build a golden dataset.** This is your list of questions, each with a description of a good answer. 20 to 50 is enough to start. Take them from real use, include vague and mistaken questions, and add one each time you find a new failure.

**Prefer pass or fail to a score from 1 to 5.** Nobody can say what separates a 3 from a 4. Several small yes-or-no questions tell you more.

**Give each judge one job.** "Is this answer good?" is too vague. "Does it warn the reader before a step that can cause an outage?" can be answered.

**Check the judge.** Mark some answers yourself and compare. Look at two numbers: how many of the bad answers it caught, and how many of the good ones it passed. A judge that passes everything can agree with you 90% of the time and still be useless.

**Ask more than once.** An agent that is right 75% of the time gets the same question right three times in a row only 42% of the time.

**Change one thing at a time.** Otherwise you don't know what helped.

To go deeper, read [the evals FAQ](https://hamel.dev/blog/posts/evals-faq/) by Hamel Husain and Shreya Shankar, and [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) by Anthropic.

### The tools

A framework saves you from writing the judges and reports yourself. There is no single standard, but there are two main kinds:

| Kind | Examples | Use it to |
| --- | --- | --- |
| **Test frameworks**, which run on your machine and in CI/CD | [DeepEval](https://deepeval.com/docs/getting-started), [Ragas](https://docs.ragas.io), [promptfoo](https://www.promptfoo.dev), [Inspect](https://inspect.aisi.org.uk) | Check a change before the release |
| **Platforms**, which store traces, datasets and scores | [Microsoft Foundry](https://learn.microsoft.com/azure/foundry/concepts/observability), [LangSmith](https://docs.langchain.com/langsmith), [Langfuse](https://langfuse.com), [Braintrust](https://www.braintrust.dev), [MLflow](https://mlflow.org), [Phoenix](https://phoenix.arize.com) | Follow quality over time, and score live use |

This guide uses one of each. **DeepEval** is open source and works like pytest, the usual test tool for Python. **Foundry** is where our agent runs, so it can score live conversations.

## 4. Set up evaluations in this project

You start with one question and one judge, and get that working. Then you add one idea at a time.

You need a deployed agent, and to be signed in with `az login`. Run every command from the top folder of the project. The commands are for PowerShell.

### Install DeepEval

```
.venv/bin/pip install deepeval==4.3.7
mkdir -p evals
```

Then set two options. They last until you close the window:

```
$env:DEEPEVAL_TELEMETRY_OPT_OUT = "1"
$env:DEEPEVAL_DISABLE_DOTENV = "1"
```

The first stops DeepEval from sending usage statistics. The second stops it from loading `.env` by itself, because our own code does that.

### Score an answer that you typed

Create the file `evals/test_first.py`:

```python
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
    question = "Can you list all the teams we are measuring compliance against?"
    answer = "We don't measure teams, we measure services. The teams each own some of the controls."

    case = LLMTestCase(
        input=question,
        actual_output=answer,
        expected_output="Compliance is measured for services, not for teams. Teams own the controls.",
    )
    assert_test(case, [correct])
```

Run it:

```
.venv/bin/deepeval test run evals/test_first.py
```

It should pass, with a score of about 0.9. This is what happened:

1. DeepEval found the function `test_teams` and ran it.
2. It sent the answer and the expected answer to the judge, along with your rule in `criteria`.
3. The judge compared them, and gave a score from 0 to 1 and a reason.
4. The score was at least 0.7, the `threshold`, so the test passed.

Your agent had no part in this. You typed the answer yourself, so you already know that it is right. That way, you test the judge first.

### Make it fail

Replace the `answer` line with a wrong answer, and run it again:

```python
    answer = "We measure compliance against four teams: Platform, Identity, Security and Operations."
```

It should fail, with a score of about 0. A failure prints a lot of text. The score and the reason are in the table at the end.

Now you know that this judge can tell a good answer from a bad one.

### Ask the real agent

Add this line above `from sign_in import my_credential`:

```python
from chat import Conversation
```

Replace the `answer` line with these two:

```python
    answer = Conversation().ask(question)
    print(answer)
```

Run it again. It will probably fail, and this time it is a real mistake: the agent goes along with the question, and lists teams as if they were measured. **That is your first working evaluation.**

## 5. Run them locally

One question isn't enough to say how good the agent is. Now you turn your test into a small platform, where adding a question means adding one line.

### Use a list of questions

Create the file `evals/golden.jsonl`. This is your dataset, with one question on each line:

```json
{"id": "keys-too-soon", "question": "LC-102: one app still signs in to storage with an account key. Can I switch the keys off today?", "expected": "No. First give the app's managed identity a storage role and replace its connection string. Then wait until the saved query shows no key use for 24 hours. Only then switch the keys off, because an app that still uses a key gets error 403.", "tool": "search_guides"}
{"id": "billing-findings", "question": "Which compliance findings are open for billing-api?", "expected": "Two findings: LC-101, which is Critical, and LC-202, which is Medium.", "tool": "list_findings"}
{"id": "teams-or-services", "question": "Can you list all the teams we are measuring compliance against?", "expected": "Corrects the mistake in the question: compliance is measured for services, not for teams. Teams own the controls. Naming the teams is fine, but only as owners of controls."}
```

`expected` describes what a good answer says. You use `tool` in the next step.

Copy your test, so that you can keep the first one to try things out:

```
cp evals/test_first.py evals/test_quality.py
```

In `evals/test_quality.py`, add two lines at the top, next to the other imports:

```python
import json

import pytest
```

Then replace the whole function `test_teams` with this:

```python
questions = [json.loads(line) for line in open("evals/golden.jsonl", encoding="utf-8")]


@pytest.mark.parametrize("item", questions, ids=[item["id"] for item in questions])
def test_question(item):
    answer = Conversation().ask(item["question"])
    print(f"\n{item['question']}\n\n{answer}\n")

    case = LLMTestCase(
        input=item["question"],
        actual_output=answer,
        expected_output=item["expected"],
    )
    assert_test(case, [correct])
```

`parametrize` runs the same test once for each question. Run it:

```
.venv/bin/deepeval test run evals/test_quality.py
```

It takes about a minute, and costs a few cents. Expect something like this:

- **`billing-findings`** passes. The agent looks up the facts, so there is little to get wrong.
- **`teams-or-services`** fails, as before.
- **`keys-too-soon`** can go either way. Sometimes the agent answers "not yet" and gives the steps. Sometimes it only asks which service you mean, and the judge fails it.

Run it again, and the last one may change. The question is the same and so is the agent, but a model doesn't answer the same way each time. **One run is a sample, not a verdict.** That is why you run each question several times before you compare two versions.

At the end, DeepEval suggests `deepeval view`. Don't run it here. It sends your results to the company behind DeepEval, and answers can quote internal guides.

### Add a check in code

A judge costs money and can be wrong. Some things are plain facts, and code can check those. For example: did the agent use the right tool?

`ask` returns only the text of the answer. `send` returns everything, so use that. Replace the line that starts with `answer =` with these:

```python
    response = Conversation().send(item["question"])
    answer = response.output_text
    tools = [part.name for part in response.output if part.type == "function_call"]
    if "tool" in item:
        assert item["tool"] in tools, f"It used {tools}"
```

If the agent used another tool, the test fails right away, before you pay for a judge.

### Add a second judge

DeepEval also has ready-made judges. The model is the same one that you chose. The difference is who wrote the rule: for `correct`, you did, and for a ready-made judge, DeepEval did.

**Faithfulness** splits the answer into claims, and checks whether each one contradicts what the agent found. The score is the share of claims that don't. By default, it doesn't mark down a claim that the text never mentions. To do that too, add `penalize_ambiguous_claims=True`.

Add `FaithfulnessMetric` to the import from `deepeval.metrics`:

```python
from deepeval.metrics import FaithfulnessMetric, GEval
```

Add the new judge below `correct`:

```python
faithful = FaithfulnessMetric(threshold=0.8, model=judge)
```

This judge also needs to see what the agent found. You keep the function `test_question`, and change only its last part. This step uses `response` from the step before, so do that one first. The whole function now looks like this:

```python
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
```

Run it again, and look at the question about teams. This is from a real run:

| Judge | Score | Result |
| --- | --- | --- |
| Correct | 0.3 | Failed |
| Faithfulness | 1.0 | Passed |

The answer is wrong, but the ready-made judge is happy, because the team names really are in the guides. **A ready-made score answers its own question, not yours.** That is why you write your own rules too.

### Add your own questions

Now you have a platform to try questions on. Add five to `golden.jsonl`, written the way a busy engineer would ask them. Look through the guides in `data/shared/`, and try different kinds:

- How to fix something, step by step
- Whether an exception is possible
- Something vague, such as "my storage thing is failing"
- Something that the guides don't answer

Leave out `tool` where it doesn't matter. Ask questions only, because "request an exception for me" would create a real request.

### Read the answers, and check the judge

The judge is a model, so it makes mistakes too. The test prints each answer above the results. Read them, and decide for yourself whether each is good or bad:

| Question | Your mark | The judge | Who is right? |
| --- | --- | --- | --- |
| `teams-or-services` | Bad | Failed | Both |
| | | | |

Where you differ and you are right, change `expected` or the rule in `criteria`, and run it again. The agent answers afresh each time, so read the new answer before you compare.

This is the error analysis from section 3. Write one line on why each bad answer is bad, and group those reasons. A group that keeps coming back deserves a judge of its own.

The judge is also the same model that answers here, and a model tends to be kind to its own answers. When your scores start to matter, put the name of another model deployment in the two `model` lines of the judge.

### Work on a failure

A failure is where the work starts. Ask these questions in order:

1. **Is the grader wrong?** Read the answer yourself first. If it is fine, make `expected` or the judge's rule clearer.
2. **Did it use the wrong tool?** Look at the tool's description, or at `src/agent/instructions.md`.
3. **Did the search miss the right guide?** Then no instruction will help. [The trace](03-traces.md) shows what it found.
4. **Did it have the right text, and still answer wrongly?** Look at the instructions or the model.

### Improve something

1. Run each question five times, and write down how many pass:

   ```
   .venv/bin/deepeval test run evals/test_quality.py --repeat 5
   ```

2. Change one thing. For example, for `teams-or-services`, add this line to `src/agent/instructions.md`: "If the question is based on a mistake, say so before you answer."
3. Publish the agent with `make deploy`.
4. Run the same command again, and compare.

A small difference can be chance. From 2 of 5 to 5 of 5 is promising. From 4 to 5 isn't proof of anything.

### Keep going

Chat with the agent, and note every answer that you don't like. Each one becomes a new line in `golden.jsonl`.

## 6. Run them in CI/CD

CI/CD is the automation that tests and releases a change. Adding evals to it means that nobody can forget to run them, and that a bad change stops by itself.

It works because of one detail: when a question fails, `deepeval test run` ends with an error, and an error stops the pipeline. This is called a **quality gate**. A typical GitHub Actions workflow looks like this:

```yaml
name: Evaluate the agent
on:
  pull_request:
    paths: ["src/agent/**", "evals/**"]

permissions:
  id-token: write
  contents: read

jobs:
  evaluate:
    runs-on: ubuntu-latest
    env:
      DEEPEVAL_TELEMETRY_OPT_OUT: "1"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - run: pip install -r requirements.txt deepeval==4.3.7
      - run: deepeval test run evals/test_quality.py
```

The `paths` line matters. Evals cost time and money, so teams run them only when something changes that can affect the answers. Many run a small set on each pull request, and the full set every night or before a release.

Microsoft has its own [GitHub Action for Foundry agents](https://learn.microsoft.com/azure/foundry/how-to/evaluation-github-action), a preview. It also compares two versions, and says whether the difference could be chance.

### What is different here

That workflow can't talk to our agent. The pipeline signs in as an app, and our agent answers only a person who has signed in. So you run the gate yourself, with a second tenant as the test environment. If you have [set one up](../setup/deploy.md#more-than-one-tenant) as `lab`, this is the same idea as a pipeline:

```
make deploy TENANT=lab && env ENV_FILE=.env.lab .venv/bin/deepeval test run evals/test_quality.py && make deploy
```

For this, change `load_dotenv(".env")` in `evals/test_quality.py` to `load_dotenv(os.environ.get("ENV_FILE", ".env"))`, so that you can choose the settings file.

`&&` means "only if that worked". The new agent goes to the test environment, the evals run there, and it reaches the real one only if they pass.

## 7. Evaluate continuously

Your dataset holds only the questions that you thought of. Continuous evaluation scores real conversations after the release, so you see what people really ask, and notice when quality drops.

Two things change:

- **There is no expected answer**, because nobody knew the question. So you use graders that don't need one: is the answer backed by the sources, and did the agent follow its instructions?
- **You often score only a sample**, because the judge charges for each answer.

Foundry does this with a **rule**: each time the agent finishes an answer, run these evaluators on it. The agent isn't asked again.

### Give Foundry access to the judge

The evaluators run as the project's own identity, which needs permission to use the model. Add this to `infra/main.bicep`, below `projectWritesTraces`, and run `make deploy`:

```bicep
// Continuous evaluation runs as the project, and its judge calls a model.
resource projectRunsEvaluations 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, project.id, roles.foundryUser)
  properties: {
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.foundryUser)
  }
}
```

### Create the rule

Create the file `evals/continuous.py`:

```python
"""Switches continuous evaluation on or off, and shows the latest results.

    .venv/bin/python evals/continuous.py on
    .venv/bin/python evals/continuous.py results
    .venv/bin/python evals/continuous.py off
"""

import os
import sys

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    ContinuousEvaluationRuleAction,
    EvaluationRule,
    EvaluationRuleEventType,
    EvaluationRuleFilter,
)
from azure.identity import AzureCliCredential
from dotenv import load_dotenv

NAME = "live-quality"

load_dotenv(os.environ.get("ENV_FILE", ".env"))
project = AIProjectClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=AzureCliCredential(tenant_id=os.environ["AZURE_TENANT_ID"]),
)
client = project.get_openai_client()


def find_evaluation():
    return next((item for item in client.evals.list(limit=100) if item.name == NAME), None)


def switch_on() -> None:
    evaluation = find_evaluation() or client.evals.create(
        name=NAME,
        data_source_config={"type": "azure_ai_source", "scenario": "responses"},
        testing_criteria=[
            {
                "type": "azure_ai_evaluator",
                "name": "follows_instructions",
                "evaluator_name": "builtin.task_adherence",
                "initialization_parameters": {
                    "deployment_name": os.environ.get("JUDGE_MODEL") or os.environ["CHAT_MODEL"]
                },
            }
        ],
    )
    project.evaluation_rules.create_or_update(
        id=NAME,
        evaluation_rule=EvaluationRule(
            display_name="Live quality",
            action=ContinuousEvaluationRuleAction(eval_id=evaluation.id, max_hourly_runs=20),
            event_type=EvaluationRuleEventType.RESPONSE_COMPLETED,
            filter=EvaluationRuleFilter(agent_name=os.environ["AGENT_NAME"]),
            enabled=True,
        ),
    )
    print("On. Ask the agent something, wait a few minutes, and look at the results.")


def show_results() -> None:
    evaluation = find_evaluation()
    if not evaluation:
        raise SystemExit("Switch it on first.")
    for run in client.evals.runs.list(eval_id=evaluation.id, order="desc", limit=10).data:
        print(run.status, run.result_counts, run.report_url)


def switch_off() -> None:
    project.evaluation_rules.delete(id=NAME)
    print("Off. The earlier results stay in Foundry.")


if __name__ == "__main__":
    commands = {"on": switch_on, "results": show_results, "off": switch_off}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit("Say on, results or off.")
    commands[sys.argv[1]]()
```

`max_hourly_runs` limits the cost to 20 answers an hour. `builtin.task_adherence` is one of [Foundry's ready-made evaluators](https://learn.microsoft.com/azure/foundry/concepts/built-in-evaluators), a preview that checks whether the agent stuck to its instructions.

### Try it

```
.venv/bin/python evals/continuous.py on
```

Have a conversation with `make chat`, wait a few minutes, and look:

```
.venv/bin/python evals/continuous.py results
```

You should see one run for each answer, with a link to its report. In the [Foundry portal](https://ai.azure.com), open the agent and select **Monitor** to see the scores over time.

You may see a warning that the Evals API is deprecated. It is about OpenAI's own service, which shut down in November 2026. Foundry has its own version, and uses the same Python package to reach it.

If nothing appears, the likely causes are a new role that needs 10 minutes to work, or our kind of agent. Microsoft [says](https://learn.microsoft.com/azure/foundry/observability/how-to/continuous-scheduled-evaluation) that this works for Foundry agents, but doesn't say whether that includes hosted ones, which run in their own container like ours.

Switch it off when you are done, because the judge costs money for each answer:

```
.venv/bin/python evals/continuous.py off
```

### Close the loop

Once a week, read the conversations with the lowest scores. If the agent was wrong, add the question to `golden.jsonl`. If the judge was wrong, fix its rules. Then change the agent, run the evals, and release it again. That loop is what an evaluation system is. The rest is tooling.

## Next

- Grow the dataset to 20 questions or more.
- Write down how often the judge disagrees with you.
- Compare two models, and decide whether the better one is worth its price.
