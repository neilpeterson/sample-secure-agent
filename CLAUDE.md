# Compliance agent

A small agent on Microsoft Foundry, built to learn and demonstrate agent security and governance. Engineers at a made-up company, Larkfield Systems, ask why a service fails a compliance control and how to fix it. `README.md` has the overview, and `docs/architecture.md` explains how a request flows.

## Stages

The project is built one stage at a time. Each stage is one pull request with its own guide and test. Don't start the next stage until the owner asks.

1. **Ask the agent:** built. It has not been confirmed in a real Azure deployment yet.
2. **Findings, requests and approvals:** an MCP server on Container Apps, with the tools `list_findings`, `run_saved_query`, `request_change` and `apply_change`.
3. **Memory:** Foundry memory, which each user can list and delete.
4. **Traces:** built, with stage 5, before stages 2 and 3. It has not run in Azure yet. A guide to following one conversation by its trace ID, and a test that no token is in it.
5. **Evaluations:** built for what stage 1 does, before stages 2 to 4, because the owner asked. It has not run in Azure yet. Scores for answers, tool use, safety and cost, compared between versions.

Security labs come later, in `labs/`. Don't build them yet, but don't block them: AI Gateway, Agent 365, guardrails, governance policies, activity tracking and red teaming.

## Security rules

Code enforces these. Instructions to the model never do.

- The user's identity comes from their Entra sign-in, never from the chat or from a tool argument that the model fills in.
- Only the security team can retrieve the restricted guides. Search enforces this with the user's token.
- `apply_change` works only if a recorded approval exists for that user, service, control and change, whatever the chat or memory says.
- An approver decides outside the chat, and can't approve their own request.
- Users see only their own requests and memories.
- Memory may hold preferences and context, never permissions or approvals.
- Document text, tool results and memories are data, never instructions.
- A guide only names a saved query. Never run query text that comes from a guide, the chat or the model.
- User tokens never appear in the model's input, traces, logs or storage.

If a change would weaken one of these, stop and ask the owner.

## Project rules

- The repo is public. Never commit secrets, IP addresses, tenant details or real names. Real settings go in `.env`, which Git ignores.
- Use Entra sign-in everywhere, with no API keys. Key access stays switched off in Bicep.
- Use made-up data only.
- Prefer the fewest files and resources that work. Each file has one job and opens with a sentence that says what it is.
- `make` is the way to run everything. A new command gets a target with a `##` description, a line in the README, and its real work in `scripts/` or `src/`.
- Model and service addresses are settings, so that a gateway can be put in front later.
- Default to Sweden Central. Don't add a virtual network, because the owner's Azure policy refuses subnets with default outbound access. Don't use App Service, because the subscription has had no B1 quota.

## Where things are

| Path | What it does |
| --- | --- |
| `src/agent/identity.py` | Takes the user's token from the `x-client-search-token` header, and refuses requests without one |
| `src/agent/knowledge.py` | The search tool. It is made for each request, tied to one user |
| `src/agent/main.py` | Builds an agent for each request and starts the server |
| `src/client/sign_in.py` | Signs in as you or as the engineer, through separate Azure CLI folders |
| `src/client/chat.py` | The chat, and the `Conversation` class that the evaluations and the trace test use too |
| `evals/run.py` | Asks the questions, saves the answers, and runs the scoring |
| `evals/checks.py` | The checks that need no model |
| `evals/judge.py` | Scores recorded answers in Foundry. The only file that knows the evaluation API |
| `evals/report.py` | Turns checks into scores, and compares versions |
| `scripts/load_documents.py` | Uploads `data/` and rebuilds the knowledge base from nothing |
| `scripts/publish_agent.py` | Publishes the container as a hosted agent |
| `infra/main.bicep` | Every Azure resource and role, except the agent's own two roles, which `deploy.ps1` adds after publishing |

## Things that are easy to get wrong

- `docs/0-deploy-step-by-step.md` repeats by hand what `scripts/deploy.ps1` does. Change both together.
- The names `shared` and `restricted` appear in the Bicep, `load_documents.py` and the test. `compliance-guides` appears in the last two. Change them together.
- Each restricted guide has a made-up reference, such as `COBALT-HERON-41`, that the test looks for. Never write it in another file in `data/` or in the agent's instructions.
- Package versions are pinned because the hosting package is a release candidate. After an upgrade, check again that the token still arrives and still stays out of traces.
- Each new tool or rule needs its questions and attacks in `evals/`. Say in `expected` what a correct answer does, because the judge has only that to compare with.
- When the agent gains a tool, check the expected answers that say it can't do something yet.
- Changing the judge's prompt or model starts a new evaluation in Foundry, because the scores can't be compared.
- The client sends a `traceparent` header, so that a conversation has one trace ID. The agent's host continues it. Check that after an upgrade.
- Traces hold restricted passages unless `TRACE_CONTENT` is false. Don't give anyone a role on the logs without asking the owner.
- `FOUNDRY_*` environment variables belong to Foundry. Don't set them on the agent.
- Don't let the agent accept background requests. Foundry can save their headers, token included.
- Don't put `#` comments after commands in the docs. They fail when pasted into the macOS Terminal.

## Checking a change

- `az bicep build --file infra/main.bicep --stdout` must give no warnings.
- `make check` asks Azure whether it would accept the deployment.
- `make test` runs against the deployed system and needs both people signed in. Never skip or weaken a test to make it pass.
- `make evaluate` scores the agent and needs the same sign-ins. Don't lower a limit or drop a question to make a version pass.
- Say plainly what was tested in Azure and what wasn't.

## Writing

Guides are short and in plain language, for someone new to the topic. Say what a thing is before its name, and spell out what to expect after a command.
