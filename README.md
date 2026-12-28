# Compliance agent

## The process

Larkfield Systems, a made-up company, runs its software in Azure. Every service has to meet a set of compliance controls, such as "storage isn't public" or "secrets are replaced every 90 days". Each night the services are checked, and every broken control becomes a finding that the service's team has to fix. The control's troubleshooting guide explains the cause and the steps, and a saved query shows exactly what failed. A team that can't fix something in time asks for an exception, and someone decides.

## The agent

Engineers ask the agent a question in plain words, such as "Why is my service failing this control, and how do I fix it?" The agent finds the right guide, explains the cause and gives the steps, with the name of the guide it used. Later it will also look up a service's findings, run the saved query, and request an exception or a fix.

It is a small Python program built with Microsoft Agent Framework. It runs in a container that Microsoft Foundry hosts, and you talk to it from a command line.

## What works today

The project is built in four stages.

| Stage | What it adds | Guide |
| --- | --- | --- |
| **1. Ask the agent** | **Answers from the guides, with sources** | [docs/1-ask-the-agent.md](docs/1-ask-the-agent.md) |
| 2. Findings, requests and approvals | An MCP server with the compliance database and saved queries | Not built yet |
| 3. Memory | Remembers your preferences, and lets you see and delete them | Not built yet |
| 4. Traces | A guide to following one conversation from start to end | Not built yet |

## Start here

You need a Mac with [PowerShell 7](https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-macos), the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli-macos) and Python 3.11 or later. You also need an Azure subscription that you own, and a second user in your tenant.

```powershell
az login
Copy-Item .env.example .env      # then set ENGINEER_UPN in .env
./scripts/deploy.ps1 -CheckOnly  # checks your region, model quota and policies
./scripts/deploy.ps1             # creates everything
.venv/bin/python src/client/chat.py
```

The search service costs money for as long as it exists, even when nobody uses it. Run `./scripts/destroy.ps1` when you are done.

## Find your way around

| Folder | What is in it |
| --- | --- |
| `docs/` | How it works, and one short guide for each stage |
| `src/agent/` | The agent: its instructions, its search tool, and the check on who is asking |
| `src/client/` | The command-line chat |
| `data/shared/` | How compliance works, and the guides that every engineer can read |
| `data/restricted/` | The guides that only the security team can read |
| `infra/` | Everything in Azure, as Bicep |
| `scripts/` | Deploy, reset and destroy |
| `tests/` | Proof that the restricted guides stay hidden |

## Commands

| Command | What it does |
| --- | --- |
| `./scripts/deploy.ps1` | Creates or updates everything. Run it again after you change the agent. |
| `./scripts/reset.ps1` | Loads the documents again. Run it after you change a file in `data/`. |
| `./scripts/destroy.ps1` | Deletes everything, after asking you. |
| `.venv/bin/python -m pytest tests` | Runs the tests against your deployment. |
