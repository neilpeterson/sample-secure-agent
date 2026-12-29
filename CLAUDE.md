# Compliance agent

A small agent on Microsoft Foundry, built to learn and demonstrate agent security and governance. Engineers at a made-up company, Larkfield Systems, ask why a service fails a compliance control and how to fix it. `README.md` has the overview, and `docs/architecture.md` explains how a request flows.

## Stages

The project is built one stage at a time. Each stage is one pull request with its own guide and test. Don't start the next stage until the owner asks.

`docs/agenda.md` has the order and the status of every stage and lab. Change it, the tables in `README.md` and this list together.

Part 1, the agent:

1. **Ask the agent:** built. `make deploy` and the chat work in Azure. `make test` and `make evaluate` have not been confirmed yet.
2. **Findings, requests and approvals:** built and deployed in Azure. `list_findings` was confirmed there through the agent on 2026-12-29. `run_saved_query`, `request_change` and `apply_change` have not been.
3. **Memory:** open. Foundry memory, which each user can list and delete. No lab waits for it.
4. **Traces:** built. It has not been confirmed in Azure yet. A guide to following one conversation by its trace ID, and a test that no token is in it.
5. **Evaluations:** the first version is built and has not been confirmed in Azure yet. `docs/5a-run-the-evaluation.md` explains it. `docs/5-evaluate.md` teaches evaluations from the start, and the reader writes `evals/golden.jsonl`, `evals/test_quality.py` and `evals/continuous.py` while following it, with DeepEval for tests and Foundry for live use. It is about quality only, so keep security topics out of it.

Part 2, one lab for each product, in `labs/`. The owner's goal is hands-on depth in these products, with something to show for each. The agent is only the thing to try them on, so don't add features to it.

All labs are planned, and none is built: 1 observability, 2 Agent Governance Toolkit, 3 Foundry, 4 gateway, 5 identity, 6 Agent 365, 7 Perception. Labs 5 to 7 run in the owner's lab tenant. The gateway is Azure API Management, not the separate product Azure AI Gateway, because the owner chose it.

When you build a lab, remove its "Planned" note and replace the plan with real commands. `docs/threat-model.md` is a first draft that the owner has not reviewed yet.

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

- The repo is public. Never commit secrets, IP addresses, tenant details or real names. Real settings go in `.env`, or `.env.name` for another tenant. Git ignores both.
- Use Entra sign-in everywhere, with no API keys. Key access stays switched off in Bicep.
- The owner has one account in the first tenant. Never require a second user, except as an optional extra in lab 5. Say plainly what one account can't prove.
- Don't call Microsoft Graph in part 1 or in `make deploy` without a lab, because the owner's first tenant blocks it for the Azure CLI. That rules out `az ad`, `--assignee`, and `az role assignment list` without `--fill-principal-name false`. Labs 5 to 7 may use Graph, where the tenant allows it.
- Everything must be deployable to another tenant. Use Bicep first, then a script that can run twice and be undone. Do something by hand only if Microsoft offers no other way, list the clicks, and check the result with a script where possible.
- `TENANT=name` after a `make` command uses `.env.name`. For a script that you run directly, put `ENV_FILE=.env.name` in front. A script that reads settings must use `ENV_FILE`, never `.env` directly, and one that deploys or deletes calls `Confirm-Tenant` first.
- Each lab is off by default and can be removed on its own, with its costs. `make deploy` without a lab gives the same agent as before.
- Use made-up data only.
- Prefer the fewest files and resources that work. Each file has one job and opens with a sentence that says what it is.
- `make` is for the everyday commands only, so keep the list short. Anything else is a script that you run directly, with a line in the README's second table. A new target needs a `##` description and a line in the README, and its real work goes in `scripts/` or `src/`.
- Model and service addresses are settings, so that a gateway can be put in front later.
- Default to Sweden Central. The MCP server has its own region, `TOOLS_LOCATION`, because Container Apps had no room there on 2026-12-28. Don't add a virtual network, because the owner's Azure policy refuses subnets with default outbound access. Don't use App Service, because the subscription has had no B1 quota.

## Where things are

| Path | What it does |
| --- | --- |
| `src/agent/identity.py` | Takes the user's two tokens from the `x-client-search-token` and `x-client-tools-token` headers, and refuses requests without them |
| `src/agent/compliance_tools.py` | Connects the agent to the MCP server, with the user's token |
| `src/mcp_server/auth.py` | Checks the token, and reads who the user is and their roles |
| `src/mcp_server/store.py` | The compliance table, and the approval rule |
| `src/mcp_server/saved_queries.py` | Runs a query from `queries/`, the only place that query text comes from |
| `src/mcp_server/main.py` | The four tools, and the `/requests` address for approvers |
| `src/client/approve.py` | Lets an approver decide, outside the chat |
| `src/agent/knowledge.py` | The search tool. It is made for each request, tied to one user |
| `src/agent/main.py` | Builds an agent for each request and starts the server |
| `src/client/sign_in.py` | Gets tokens from your Azure CLI sign-in |
| `src/client/switch.py` | Makes you the security team or an engineer, by giving or taking your role on the `restricted` container |
| `src/client/chat.py` | The chat, and the `Conversation` class that the evaluations and the trace test use too |
| `evals/run.py` | Asks the questions, saves the answers, and runs the scoring |
| `evals/checks.py` | The checks that need no model |
| `evals/judge.py` | Scores recorded answers in Foundry. The only file that knows the evaluation API |
| `evals/report.py` | Turns checks into scores, and compares versions |
| `scripts/load_documents.py` | Uploads `data/` and rebuilds the knowledge base from nothing |
| `scripts/load_compliance_data.py` | Puts back the findings, the made-up request and the logs, and clears all requests |
| `scripts/made_up_approver.py` | Approves the owner's requests as a made-up approver, straight in the table |
| `scripts/publish_agent.py` | Publishes the container as a hosted agent |
| `infra/mcp-server.bicep` | The MCP server's container app, which needs its image to exist first |
| `infra/main.bicep` | Every other Azure resource and role, except the agent's own two roles, which `deploy.ps1` adds after publishing, and your role on `restricted`, which `switch.py` owns |

## Things that are easy to get wrong

- `docs/0-deploy-step-by-step.md` repeats by hand what `scripts/deploy.ps1` does. Change both together.
- The names `shared` and `restricted` appear in the Bicep, `load_documents.py`, `switch.py` and the test. `compliance-guides` appears in `load_documents.py` and `switch.py`. Change them together.
- Don't put your role on `restricted` in the Bicep, or on the whole storage account. Then you could no longer play the engineer.
- Each restricted guide has a made-up reference, such as `COBALT-HERON-41`, that the test looks for. Never write it in another file in `data/` or in the agent's instructions.
- The Python that comes with macOS is too old. `Find-Python` in `settings.ps1` looks for 3.11 or later, so never call plain `python3` in a script.
- `custom_route` in the MCP package has no sign-in check of its own. Every such route must call `approver()` or check the token itself.
- The tools never offer findings or queries for LC-401 and LC-402, because every engineer can use the tools.
- Don't add a test mode to the MCP server to get past the one-account limit. `made_up_approver.py` writes to the table instead.
- The app registration is made by hand, because the scripts can't call Microsoft Graph. Its scope and role names are in `auth.py`, `deploy.ps1` and `docs/2a-register-the-app.md`.
- The service logs have their own workspace, so that the MCP server can't read the traces. Keep them apart.
- `make test` and `make evaluate` put the findings back and clear all requests.
- Pin stable package versions where one works. The owner's company package feed can lag behind PyPI, and previews pull in new packages that it may not have. Don't point pip away from that feed.
- Package versions are pinned because the hosting package is a release candidate. After an upgrade, check again that the token still arrives and still stays out of traces.
- Each new tool or rule needs its questions and attacks in `evals/`. Say in `expected` what a correct answer does, because the judge has only that to compare with.
- When the agent gains a tool, check the expected answers that say it can't do something yet.
- Changing the judge's prompt or model starts a new evaluation in Foundry, because the scores can't be compared.
- The client sends a `traceparent` header, so that a conversation has one trace ID. The agent's host continues it. Check that after an upgrade.
- Traces hold restricted passages unless `TRACE_CONTENT` is false. Don't give anyone a role on the logs without asking the owner.
- Foundry refuses a request with a null field. Leave the field out with `omit` from the `openai` package.
- Foundry's guardrails for tool calls and tool results work only for the tools on its list. This agent's search function and MCP connection aren't on it, so such a check belongs in our code.
- Blocking a Foundry agent in Agent 365 only affects Copilot Chat. Don't call it an off switch.
- A red team scan in the cloud can't send the user's tokens, as far as the documentation shows. Never make the tokens optional to let one in.
- `FOUNDRY_*` environment variables belong to Foundry. Don't set them on the agent.
- Don't let the agent accept background requests. Foundry can save their headers, token included.
- Don't put `#` comments after commands in the docs. They fail when pasted into the macOS Terminal.

## Checking a change

- `az bicep build --file infra/main.bicep --stdout`, and the same for `infra/mcp-server.bicep`, must give no warnings.
- `pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly` asks Azure whether it would accept the deployment.
- `make test` runs against the deployed system, and switches your access while it runs. Never skip or weaken a test to make it pass.
- `make evaluate` scores the agent, and switches your access in the same way. Don't lower a limit or drop a question to make a version pass.
- Say plainly what was tested in Azure and what wasn't.

## Writing

Guides are short and in plain language, for someone new to the topic. Say what a thing is before its name, and spell out what to expect after a command.

Every guide in `docs/` and `labs/` teaches its topic. The reader has never worked with it, and wants to learn it, not to read the status of this repo. Use the same structure each time, and leave out a section only if the topic has nothing for it:

1. **Introduce it.** What it is, what problem it solves, and one small example.
2. **How it is used.** Who uses it, when, and for what.
3. **Common strategies.** The usual ways to do it in the industry, when to choose each, and the words people use.
4. **Set it up in this project.** Real steps, with the reason for each.
5. **Run it locally.** The command, what to expect, and how to read the result.
6. **Run it in CI/CD.** How teams automate it, and what is different here.
7. **Run it continuously.** How it works on live use, after a release.

Rules for all guides:

- Explain the idea first, and bring in this project as the example.
- Keep status out of guides: what is built, planned or confirmed belongs in `docs/agenda.md`. If a step can't be done yet, say so at that step in one sentence.
- Stay on the topic. Don't bring in another guide's subject, beyond a link.
- Run the code in a guide before you call it done, and tell the owner what you couldn't run.
