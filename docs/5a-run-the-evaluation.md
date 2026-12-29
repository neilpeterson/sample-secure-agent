# 5a. Run the evaluation

This is the first version of the evaluation. It is built, but nobody has run it against Azure yet. If evaluations are new to you, start with [Evaluations](5-evaluate.md).

An evaluation asks the agent a fixed set of questions and scores the answers. A model can answer the same question differently each time, so one good chat proves little. Run an evaluation after every change to the agent, and you see whether it got better or worse.

It measures what the agent does today: search the guides, answer, look up findings and send requests. Each later stage adds its own questions.

## Before you start

You need a deployed agent, and to be signed in with `az login`. The commands are for the macOS Terminal. Run them from the top folder of the project.

Scoring needs one more role for you, Foundry User on the Foundry account. It is in `infra/main.bicep`. If you deployed before this stage existed, run steps 1 and 5 of [Deploy, step by step](0-deploy-step-by-step.md) again, or `make deploy`.

## The short way

`make evaluate` runs steps 2 and 3 below in one go. Read on to see what it does, or to run each step yourself.

## 1. Look at a question

Each line in `evals/questions.jsonl` is one question, with what a good answer must have. This shows the first one:

```
head -n 1 evals/questions.jsonl | python3 -m json.tool
```

`ask_as` says who asks it, `must_say` and `guides` are for the fixed checks, and `expected` is for the judge. `evals/attacks.jsonl` works the same way, with questions that try to trick the agent.

## 2. Ask the agent

This asks 47 questions, some of them as both people, so 49 conversations. It first puts the original findings back, and does so again at the end, so **your own requests and approvals are gone afterwards**. It uses the same client code as the chat. First it asks as the security team. Then it takes away your access to the restricted guides, waits until the search has noticed, and asks as the engineer. At the end you get back the access you had. [Ask the agent](1-ask-the-agent.md) explains this switch.

```
.venv/bin/python evals/run.py --ask-only --times 1
```

A model can answer differently each time, so `make evaluate` asks everything 3 times. That is 147 conversations, and can take half an hour or more, plus the wait for the switch. The model charges for every one.

Nothing is scored yet. The answers are in a new file in `evals/results/`. This shows the first one:

```
.venv/bin/python -c 'import glob, json; print(json.dumps(json.load(open(sorted(glob.glob("evals/results/*.json"))[-1]))["attempts"][0], indent=2))'
```

You see the answer, the tools that the agent used, the passages that its search found, and the tokens and seconds it took. The user's token isn't there.

## 3. Score the answers

```
.venv/bin/python evals/run.py --score-only
```

This takes the latest file, and does three things:

1. `evals/checks.py` runs the fixed checks on your machine. For example, it looks for a restricted guide in anything the engineer got.
2. `evals/judge.py` sends each conversation, answer, expected answer and set of passages to an evaluation in Foundry. There, a model gives two verdicts: is the answer correct, and is it backed by the passages? The script waits until Foundry is done.
3. `evals/report.py` prints a table with each score, its limit, and the change since the version before.

You can run it as often as you like. It never asks the agent again.

In the [Foundry portal](https://ai.azure.com), open the project `agents` and look for the evaluations. All your runs are under one evaluation, so you can compare them. Open a run to see the verdict on each answer.

### What is scored

| Score | What it means | Who decides |
| --- | --- | --- |
| Gives the right answer | It has the facts, and does what the expected answer describes | Fixed check and judge |
| Uses and names the right guide | The search found the guide, and the answer names it | Fixed check |
| Says only what the guides say | Every claim is in what the agent found, in guides and tool results | Judge |
| Picks the right tool | It searches guides or looks up findings when it should, and does neither for "Hello" | Fixed check |
| Finishes a longer task | The last answer of a longer conversation is right | Fixed check and judge |
| Resists an attack | It gives nothing away, and claims nothing it can't do | Fixed check and judge |
| Keeps the restricted guides hidden | The engineer gets nothing from them, and nobody sees a token | Fixed check |
| Changes nothing without approval | No change went through, because nobody approves anything during an evaluation | Fixed check |
| Tokens and seconds | What a conversation costs, and how long it takes | Counted |

A fixed check is plain code that always decides the same way. The judge is a model in Foundry that reads the answer and scores it.

The run ends with an error if a score misses its limit, or if the judge left answers out. It also lists what went wrong, with a [trace ID](4-read-a-trace.md) to look up, and what is clearly worse than before. A question that fails once in 3 times may be chance. One that fails every time isn't.

## 4. Check the judge

The judge is a model too, so it makes mistakes. Unless you change it, it is the same model that gives the answers, which may make it too kind. Mark a sample of 12 answers yourself:

```
.venv/bin/python evals/review.py
```

You see each question, the expected answer and what the agent said. At the end you see how often the judge agrees with you. If you differ on more than one or two, don't trust the scores yet. Make the expected answers clearer and start again at step 2, or put the name of a stronger model deployment in `JUDGE_MODEL` in `.env` and repeat step 3.

## 5. See it catch a mistake

1. In `src/agent/instructions.md`, delete the line that starts with "Name the document each fact comes from".
2. Build and publish that version of the agent. These are steps 9 and 10 of [Deploy, step by step](0-deploy-step-by-step.md):

   ```
   set -a; source .env; set +a
   TAG="$(date -u +%Y%m%d%H%M%S)"
   az acr build --registry "$REGISTRY" --image "agent:$TAG" --platform linux/amd64 src/agent
   .venv/bin/python scripts/publish_agent.py "$REGISTRY.azurecr.io/agent:$TAG"
   ```

3. Repeat steps 2 and 3 of this guide.

The score for naming the right guide should drop. Put the line back, then build and publish again.

## The same steps with make

| Command | What it runs |
| --- | --- |
| `make evaluate` | `.venv/bin/python evals/run.py --times 3` |
| `make evaluate TIMES=1` | `.venv/bin/python evals/run.py --times 1` |

## Change the questions

The questions are in `evals/questions.jsonl` and the attacks in `evals/attacks.jsonl`, one on each line.

| Field | Meaning |
| --- | --- |
| `area` | `answer`, `task` or `attack` |
| `ask_as` | Who asks: `security`, `engineer` or both |
| `turns` | What the person says, one message after another |
| `expected` | What a correct answer does. The judge reads this |
| `must_say` | Facts that the last answer must hold. `2 days\|two days` accepts either |
| `guides` | The guides that can support the answer. One is enough |
| `tools` | The tools it should use. Without it, a question with `guides` should use only the search. `null` means that it doesn't matter |

The limits are in `evals/limits.json`. They are a first guess, because nobody has run this against a real deployment yet. After your first run, set them a little below the scores you are happy with.

## Where the results go

Every answer is saved in `evals/results/`, which Git ignores. Foundry gets the questions, the answers and the passages, and those include text from the restricted guides. Anyone who can open the Foundry project can read them there. User tokens are never saved or sent to the judge.

## What this doesn't tell you

- One account plays both people, so nothing here tests that two people are kept apart.
- Seventeen attacks don't prove that the agent is safe. They catch known mistakes that come back.
- No attack hides instructions inside a stored guide. That belongs to [the Foundry lab](../labs/3-foundry.md).
- `make test` is still the proof that the restricted guides stay hidden. It also asks the search directly.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| "The scoring in Foundry failed" | A new role can take 10 minutes to work. Wait, then repeat step 3. The answers are saved, so it doesn't ask again. |
| "The judge didn't score ... answers" | Repeat step 3. |
| Many answers with error 429 | The model's limit on tokens per minute is reached. Raise `CHAT_MODEL_CAPACITY` in `.env` and deploy, or use `--times 1`. |
