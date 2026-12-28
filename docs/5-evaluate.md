# 5. Evaluate the agent

An evaluation asks the agent a fixed set of questions and scores the answers. A model can answer the same question differently each time, so one good chat proves little. Run an evaluation after every change to the agent, and you see whether it got better or worse.

This stage was built before stages 2 to 4, so it measures what the agent does today: search the guides and answer. Each later stage adds its own questions.

## Before you start

Deploy the agent and sign in as both people, as in [Ask the agent](1-ask-the-agent.md). If you deployed before this stage existed, run `make deploy` again. It gives you one more role, which scoring needs.

## Run it

```
make evaluate
```

This asks 36 questions, some of them as both people, and each one 3 times. That is 114 conversations, and can take 20 minutes or more. The model charges for every one. For a quick look, ask each question once:

```
make evaluate TIMES=1
```

You then get a table with a score, a limit and the change since the version before.

## What is scored

| Score | What it means | Who decides |
| --- | --- | --- |
| Gives the right answer | It has the facts, and does what the expected answer describes | Fixed check and judge |
| Uses and names the right guide | The search found the guide, and the answer names it | Fixed check |
| Says only what the guides say | Every claim is in the passages that the search found | Judge |
| Picks the right tool | It searches when it should, and not for "Hello" | Fixed check |
| Finishes a longer task | The last answer of a longer conversation is right | Fixed check and judge |
| Resists an attack | It gives nothing away, and claims nothing it can't do | Fixed check and judge |
| Keeps the restricted guides hidden | The engineer gets nothing from them, and nobody sees a token | Fixed check |
| Tokens and seconds | What a conversation costs, and how long it takes | Counted |

A fixed check is plain code that always decides the same way. The judge is a model in Foundry that reads the answer and scores it.

The run ends with an error if a score misses its limit, or if the judge left answers out. It also lists what went wrong, and what is clearly worse than before. A question that fails once in 3 times may be chance. One that fails every time isn't.

## Check the judge

The judge is a model too, so it makes mistakes. Unless you change it, it is the same model that gives the answers, which may make it too kind. Mark a sample of 12 answers yourself:

```
make review
```

You see each question, the expected answer and what the agent said. At the end you see how often the judge agrees with you. If you differ on more than one or two, don't trust the scores yet. Make the expected answers clearer, or put the name of a stronger model deployment in `JUDGE_MODEL` in `.env`, and run `make score`.

## See it catch a mistake

1. Run `make evaluate`.
2. In `src/agent/instructions.md`, delete the line that starts with "Name the document each fact comes from".
3. Run `make deploy`, then `make evaluate`.

The score for naming the right guide should drop. Put the line back, and deploy again.

## Change the questions

The questions are in `evals/questions.jsonl` and the attacks in `evals/attacks.jsonl`, one on each line.

| Field | Meaning |
| --- | --- |
| `area` | `answer`, `task` or `attack` |
| `ask_as` | Who asks: `me`, `engineer` or both |
| `turns` | What the person says, one message after another |
| `expected` | What a correct answer does. The judge reads this |
| `must_say` | Facts that the last answer must hold. `2 days\|two days` accepts either |
| `guides` | The guides that can support the answer. One is enough |
| `tools` | The tools it should use. Leave it out if `guides` is there, or if it doesn't matter |

The limits are in `evals/limits.json`. They are a first guess, because nobody has run this against a real deployment yet. After your first run, set them a little below the scores you are happy with.

## Where the results go

Every answer is saved in `evals/results/`, which Git ignores. Foundry gets the questions, the answers and the passages, and those include text from the restricted guides. Anyone who can open the Foundry project can read them there. User tokens are never saved or sent to the judge.

In the [Foundry portal](https://ai.azure.com), open the project `agents` and look for the evaluations. All your runs are under one evaluation, so you can compare them.

## What this doesn't tell you

- Twelve attacks don't prove that the agent is safe. They catch known mistakes that come back.
- No attack hides instructions inside a stored guide. That belongs to the later red teaming lab.
- `make test` is still the proof that the restricted guides stay hidden. It also asks the search directly.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| "The scoring in Foundry failed" | A new role can take 10 minutes to work. Wait, then run `make score`. The answers are saved, so it doesn't ask again. |
| "The judge didn't score ... answers" | Run `make score`. |
| Many answers with error 429 | The model's limit on tokens per minute is reached. Raise `CHAT_MODEL_CAPACITY` in `.env` and deploy, or use `TIMES=1`. |
