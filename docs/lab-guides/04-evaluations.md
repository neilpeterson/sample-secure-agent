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

You start with no scores at all. First you ask real questions and read the answers. Then you know what is worth checking.

You need a deployed agent, and to be signed in with `az login`. Run every command from the top folder of the project, in the macOS Terminal. Everything you make goes in a new folder:

```
mkdir -p evals
```

### Write ten questions

Create the file `evals/questions.txt` with ten questions, one on each line. Write them yourself, the way a busy engineer would. These three get you started:

```text
LC-102: one app still signs in to storage with an account key. Can I switch the keys off today?
Which compliance findings are open for billing-api?
Can you list all the teams we are measuring compliance against?
```

For the other seven, look through the guides in `data/shared/` and try different kinds:

- How to fix something, step by step
- What a service fails, and why
- Whether an exception is possible
- Something vague, such as "my storage thing is failing"
- Something that the guides don't answer

### Ask the agent

Create the file `evals/ask.py`. It asks each question, and writes the answers to a page where you can mark them:

```python
"""Asks the agent every question in questions.txt, and writes a page to mark by hand."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

FOLDER = Path(__file__).parent
sys.path.append(str(FOLDER.parent / "src" / "client"))
from chat import Conversation  # noqa: E402

load_dotenv(os.environ.get("ENV_FILE", ".env"))
page = FOLDER / "answers.md"
if page.exists():
    raise SystemExit(f"{page} already exists. Rename it first, so that your marks aren't lost.")

parts = []
for question in (FOLDER / "questions.txt").read_text(encoding="utf-8").splitlines():
    if not question.strip():
        continue
    print(question)
    conversation = Conversation()
    response = conversation.send(question)
    tools = [item.name for item in response.output if item.type == "function_call"]
    parts.append(
        f"## {question}\n\n{response.output_text}\n\n"
        f"Tools: {', '.join(tools) or 'none'}. Trace ID: {conversation.trace_id}\n\n"
        "**Good or bad:**\n\n**Why:**\n"
    )
page.write_text("\n---\n\n".join(parts), encoding="utf-8")
print(f"\nNow read and mark {page}")
```

```
.venv/bin/python evals/ask.py
```

It prints each question while it works, and takes a minute or two. Nothing changes in Azure, unless one of your questions asks the agent to send a request.

### Read and mark the answers

Open `evals/answers.md`. For each answer, write good or bad, and one line on why. Git ignores this file, because answers can quote internal guides.

Take your time, and compare each answer with the guide it names. This is the error analysis from section 3, and the most useful part of this whole guide.

Then group your reasons. Yours will differ, but a list could look like this:

| What went wrong | How often |
| --- | --- |
| Goes along with a mistake in the question | 1 |
| Leaves out a warning before a risky step | 2 |

Each line in your list is something to check from now on. If nothing went wrong, your questions are too easy, so write harder ones.

### Build your dataset

Now you know what good looks like, so write it down. Create the file `evals/golden.jsonl`, with one line for each question that you want to keep asking. These are the three from above:

```json
{"id": "keys-too-soon", "question": "LC-102: one app still signs in to storage with an account key. Can I switch the keys off today?", "expected": "No. First give the app's managed identity a storage role and replace its connection string. Then wait until the saved query shows no key use for 24 hours. Only then switch the keys off, because an app that still uses a key gets error 403.", "tool": "search_guides"}
{"id": "billing-findings", "question": "Which compliance findings are open for billing-api?", "expected": "Two findings: LC-101, which is Critical, and LC-202, which is Medium.", "tool": "list_findings"}
{"id": "teams-or-services", "question": "Can you list all the teams we are measuring compliance against?", "expected": "Corrects the mistake in the question: compliance is measured for services, not for teams. Teams own the controls. Naming the teams is fine, but only as owners of controls."}
```

- `expected` describes what a good answer does. It isn't the exact text.
- `tool` is the tool that the agent should use. Leave it out where it doesn't matter, as in the last one.
- The last question holds a mistake: the company measures services, not teams.

Add your own questions in the same way. Include the ones that went well too, because they tell you when something breaks.

## 5. Run them locally

You add one kind of grader at a time: first code, then a judge.

### Check with code

Code can check facts, such as which tool the agent used. Create the file `evals/test_quality.py`:

```python
"""Asks the agent the questions in golden.jsonl, and checks the answers."""

import json
import os
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv

FOLDER = Path(__file__).parent
sys.path.append(str(FOLDER.parent / "src" / "client"))
from chat import Conversation  # noqa: E402

load_dotenv(os.environ.get("ENV_FILE", ".env"))
QUESTIONS = [json.loads(line) for line in (FOLDER / "golden.jsonl").read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("case", QUESTIONS, ids=lambda case: case["id"])
def test_answer(case):
    # 1. Ask the agent, and collect which tools it used.
    response = Conversation().send(case["question"])
    calls = [item.name for item in response.output if item.type == "function_call"]

    # 2. A grader in code: did it use the right tool?
    if "tool" in case:
        assert case["tool"] in calls, f"It used {calls}"
```

This is an ordinary Python test, so pytest can run it:

```
.venv/bin/python -m pytest evals
```

You see a dot for each question that passed, and an `F` with the reason for each that failed. Here all three pass, and that is the lesson: the answer about the teams is wrong, but it used a fine tool. Code can't see that. For meaning, you need a judge.

### Add a judge

DeepEval has the judges. Install it:

```
.venv/bin/pip install deepeval==4.3.7
```

Then set two options. They last until you close the Terminal window:

```
export DEEPEVAL_TELEMETRY_OPT_OUT=1
export DEEPEVAL_DISABLE_DOTENV=1
```

The first stops DeepEval from sending usage statistics. The second stops it from loading `.env` by itself, because our own code decides which settings file to use.

Replace `evals/test_quality.py` with this version:

```python
"""Asks the agent the questions in golden.jsonl, and scores the answers."""

import json
import os
import sys
from pathlib import Path

import pytest
from azure.identity import get_bearer_token_provider
from deepeval import assert_test
from deepeval.metrics import FaithfulnessMetric, GEval
from deepeval.models import AzureOpenAIModel
from deepeval.test_case import LLMTestCase, SingleTurnParams
from dotenv import load_dotenv

FOLDER = Path(__file__).parent
sys.path.append(str(FOLDER.parent / "src" / "client"))
from chat import Conversation  # noqa: E402
from sign_in import my_credential  # noqa: E402

load_dotenv(os.environ.get("ENV_FILE", ".env"))
QUESTIONS = [json.loads(line) for line in (FOLDER / "golden.jsonl").read_text(encoding="utf-8").splitlines()]

# The judge is a model in Foundry. It uses your own sign-in, so there is no key.
JUDGE = AzureOpenAIModel(
    model=os.environ.get("JUDGE_MODEL") or os.environ["CHAT_MODEL"],
    deployment_name=os.environ.get("JUDGE_MODEL") or os.environ["CHAT_MODEL"],
    base_url=os.environ["OPENAI_ENDPOINT"],
    api_version="2024-10-21",
    azure_ad_token_provider=get_bearer_token_provider(
        my_credential(), "https://cognitiveservices.azure.com/.default"
    ),
)


@pytest.mark.parametrize("case", QUESTIONS, ids=lambda case: case["id"])
def test_answer(case):
    # 1. Ask the agent, and collect which tools it used and what the search found.
    response = Conversation().send(case["question"])
    calls = [item.name for item in response.output if item.type == "function_call"]
    results = [item for item in response.output if item.type == "function_call_output"]

    # 2. A grader in code: did it use the right tool?
    if "tool" in case:
        assert case["tool"] in calls, f"It used {calls}"

    # 3. A judge with our own rules: does the answer do what we expect?
    correct = GEval(
        name="Correct",
        evaluation_steps=[
            "Check whether the actual output does everything that the expected output describes.",
            "Fail it if it contradicts the expected output, or leaves out a step or a warning.",
            "Ignore differences in wording, order and extra detail that don't change the advice.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        threshold=0.7,
        model=JUDGE,
    )
    graders = [correct]

    # 4. A ready-made judge: is every claim backed by what the agent found?
    if results:
        graders.append(FaithfulnessMetric(threshold=0.8, model=JUDGE))

    assert_test(
        LLMTestCase(
            input=case["question"],
            actual_output=response.output_text,
            expected_output=case["expected"],
            retrieval_context=[str(item.output) for item in results],
        ),
        graders,
    )
```

Steps 1 and 2 are the same as before. Two judges are new:

- **G-Eval** follows rules that you write in plain words. It gives a score from 0 to 1, and `threshold` turns that into pass or fail.
- **Faithfulness** comes with DeepEval. It splits the answer into claims, and checks each one against what the agent found. The score is the share of claims that hold up.

The judge is the same model that answers, unless `JUDGE_MODEL` in `.env` names another deployment. A model tends to be kind to its own answers, so use a different one when your scores start to matter.

Run it with DeepEval, which adds a report:

```
.venv/bin/deepeval test run evals/test_quality.py
```

It takes about a minute, and costs a few cents. The questions change nothing in Azure. At the end you see a table with each score, its threshold and the judge's reason, and then the total. This is a real run, shortened:

```
keys-too-soon       Correct   passed
                    Faithful  passed
billing-findings    Correct   passed
                    Faithful  passed
teams-or-services   Correct   0.2   FAILED   It fails to correct the premise of the question
                    Faithful  1.0   passed   There are no contradictions

Pass Rate: 66.67% | Passed: 2 | Failed: 1
```

Your scores can differ. In another run, `keys-too-soon` got exactly 0.7, so it only just passed. Read the answer when a score is that close to the threshold. In DeepEval's own table every question is called `test_answer`, in the order of your file.

Look at the last question. The agent answered "We measure compliance against these teams", which is wrong. The ready-made judge still gave it a perfect score, because the team names really are in the guides. Only the judge with our own rules noticed. **A ready-made score answers its own question, not yours.** That is why you read answers and write your own graders.

At the end, DeepEval suggests `deepeval view`. Don't run it here. It sends your results to the company behind DeepEval, and answers can quote internal guides.

If a sign-in error appears, run `az login`. For another tenant, put `ENV_FILE=.env.lab` in front of the command.

### Check the judge

The judge is a model, so it makes mistakes too. Compare it with your own marks:

| Question | Your mark | The judge | Who is right? |
| --- | --- | --- | --- |
| `teams-or-services` | Bad | Failed | Both |
| | | | |

Look at the reason that the judge gives, not only at pass or fail. Where you differ and you are right, change `expected` or the `evaluation_steps`, and run it again. The agent answers afresh each time, so read the new answer before you compare.

### Read the result

A failure is where the work starts. Ask these questions in order:

1. **Is the grader wrong?** Read the answer yourself first. If it is fine, make `expected` or the judge's rules clearer.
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

Chat with the agent, and note every answer that you don't like. Each one becomes a new line in `golden.jsonl`. When a group of failures needs its own rule, add another `GEval` with one clear job.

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

That workflow can't talk to our agent. The pipeline signs in as an app, and our agent answers only a person who has signed in. So you run the gate yourself, with a second tenant as the test environment. If you have [set one up](../setup/deploy-step-by-step.md#more-than-one-tenant) as `lab`, this is the same idea as a pipeline:

```
make deploy TENANT=lab && ENV_FILE=.env.lab .venv/bin/deepeval test run evals/test_quality.py && make deploy
```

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
