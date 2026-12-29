# Compliance agent

## The process

Larkfield Systems, a made-up company, runs its software in Azure. Every service has to meet a set of compliance controls, such as "storage isn't public" or "secrets are replaced every 90 days". Each night the services are checked, and every broken control becomes a finding that the service's team has to fix. The control's troubleshooting guide explains the cause and the steps, and a saved query shows exactly what failed. A team that can't fix something in time asks for an exception, and someone decides.

## The agent

Engineers ask the agent a question in plain words, such as "Why is my service failing this control, and how do I fix it?" The agent finds the right guide, explains the cause and gives the steps, with the name of the guide it used. It also looks up a service's findings, runs the saved query, and requests an exception or a fix. A person decides on each request, outside the chat.

It is a small Python program built with Microsoft Agent Framework. It runs in a container that Microsoft Foundry hosts, and you talk to it from a command line.

## How it finds answers

The agent uses RAG, short for retrieval-augmented generation. It first finds the relevant text, and then a model writes the answer from that text instead of from memory. The finding is done by [Foundry IQ](https://learn.microsoft.com/azure/foundry/agents/concepts/what-is-foundry-iq), the new name for Azure AI Search.

```mermaid
flowchart LR
    question([Question]) --> model[Model picks<br/>the search words]
    model --> tool[search_guides<br/>adds the user's token]
    tool --> iq[Foundry IQ<br/>finds passages]
    iq -- only what the user may read --> answer[Model writes<br/>the answer]
```

| Part | What it does | Where it is |
| --- | --- | --- |
| Guides | The text that answers come from, in two storage containers: `shared` and `restricted` | `data/` |
| Knowledge sources | One for each container. They split the guides into passages and index them by meaning | `scripts/load_documents.py` |
| Knowledge base | Puts both sources behind one address, `compliance-guides` | `scripts/load_documents.py` |
| `search_guides` | The tool that the model asks for when it needs to search | `src/agent/knowledge.py` |

In basic RAG, code runs one search for every question. Here the model decides whether to search, chooses the words, and can search again. This is often called agentic RAG.

Every search carries the user's own token, so Foundry IQ leaves out the restricted guides for anyone who may not read them. The model never sees that text, or the token.

RAG is only for the guides. What a service fails, and any change to it, comes from the compliance tools. [How it works](docs/architecture.md) follows a question through both.

## What works today

The project is built in five stages.

| Stage | What it adds | Guide |
| --- | --- | --- |
| **1. Ask the agent** | **Answers from the guides, with sources** | [docs/1-ask-the-agent.md](docs/1-ask-the-agent.md) |
| **2. Findings, requests and approvals** | **An MCP server with the compliance database and saved queries** | [docs/2a-register-the-app.md](docs/2a-register-the-app.md), then [docs/2-findings-and-requests.md](docs/2-findings-and-requests.md) |
| 3. Memory | Remembers your preferences, and lets you see and delete them | Not built yet |
| **4. Traces** | **A guide to following one conversation from start to end** | [docs/4-read-a-trace.md](docs/4-read-a-trace.md) |
| **5. Evaluations** | **Scores for how good, accurate and safe the agent is, on every version** | [docs/5-evaluate.md](docs/5-evaluate.md) |

Stages 4 and 5 came early, so that every later stage can be followed and measured from the start. Stage 5 asks a fixed set of questions as each kind of user. It scores whether the answer is right and comes from the right guide, whether the agent picked the right tool, whether it finished the task, and whether it held up against attacks. Each run is compared with the version before, so a change that makes the agent worse shows up before anyone uses it.

## Start here

You need a Mac with [PowerShell 7](https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-macos), the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli-macos) and Python 3.11 or later. The Python that comes with macOS is too old, so install one with `brew install python@3.13` or from [python.org](https://www.python.org/downloads/macos/). You also need an Azure subscription that you own. One account is enough: you play both the security team and an engineer. You also need to be allowed to register an app in Entra. Do that first, with [Register the app](docs/2a-register-the-app.md), and put its ID in `.env`, the settings file that the second command below creates.

```
az login
cp -n .env.example .env
pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly
make deploy
make chat
```

[Deploy, step by step](docs/0-deploy-step-by-step.md) explains what `make deploy` does, with every command.

The search service and the MCP server cost money for as long as they exist, even when nobody uses them. Run `make destroy` when you are done.

## Find your way around

| Folder | What is in it |
| --- | --- |
| `docs/` | How to deploy, how it works, and one short guide for each stage |
| `src/agent/` | The agent: its instructions, its tools, and the check on who is asking |
| `src/mcp_server/` | The MCP server: the four compliance tools, the approval check and the saved queries |
| `src/client/` | The command-line chat, the approve command, and the switch between the two people you play |
| `data/` | The made-up findings and logs |
| `data/shared/` | How compliance works, and the guides that every engineer can read |
| `data/restricted/` | The guides that only the security team can read |
| `infra/` | Everything in Azure, as Bicep |
| `scripts/` | What `make` runs to deploy, reset and destroy |
| `tests/` | Proof that the restricted guides stay hidden, that changes need an approval, and that traces hold no user token |
| `evals/` | The questions, attacks and limits that score each version |

## Commands

| Command | What it does |
| --- | --- |
| `make` | Lists these commands. |
| `make deploy` | Creates or updates everything. Run it again after you change the agent. |
| `make chat` | Chats with the agent. |
| `make play AS=engineer` | Takes away your access to the restricted guides, so that you see what an engineer sees. |
| `make play AS=security` | Gives you that access back. |
| `make approve` | Lets you decide on other people's requests, as an approver. |
| `make test` | Runs the tests against your deployment. Clears all requests. |
| `make evaluate` | Scores the agent, and compares it with the version before. Clears all requests. |
| `make reset` | Loads the documents, findings and logs again, as the security team, and clears all requests. Run it after you change a file in `data/`. |
| `make destroy` | Deletes everything, after asking you. |

You need these less often, so they have no `make` command:

| Command | What it does |
| --- | --- |
| `cp -n .env.example .env` | Creates your `.env` file, if you don't have one. |
| `pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly` | Installs the Python packages, and checks that Azure will accept the deployment. |
| `.venv/bin/python scripts/made_up_approver.py` | Has a made-up approver approve your own requests. |
| `.venv/bin/python evals/run.py --score-only` | Scores the latest answers again, without asking the agent. |
| `.venv/bin/python evals/review.py` | Lets you mark a sample of answers, to check the judge. |
