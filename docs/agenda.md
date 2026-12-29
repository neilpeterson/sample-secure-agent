# Agenda

This page is the plan for the whole project. Part 1 is a small agent, and how to tell whether it does its job well. Part 2 is one hands-on lab for each Microsoft product that secures or governs agents. The agent is only the thing to try them on, so it gets no new features.

**Next: stage 5, evaluations.**

## Part 1: The agent

| Stage | What it does | Status |
| --- | --- | --- |
| [1. Ask the agent](1-ask-the-agent.md) | Answers from the guides, limited to what you may read | Built, runs in Azure |
| [2. Findings, requests and approvals](2-findings-and-requests.md) | Tools that act, and approvals that the chat can't replace | Built, deployed in Azure. Only `list_findings` has been tried there |
| 3. Memory | Remembers your preferences | **Open.** Not built, and no lab waits for it |
| [4. Traces](4-read-a-trace.md) | Every step of a conversation, under one ID | Built, not confirmed in Azure |
| [5. Evaluations](5-evaluate.md) | How good the answers are, before a release and in live use | First version [built](5a-run-the-evaluation.md), not confirmed in Azure. The guide teaches evaluations with DeepEval and Foundry's continuous evaluation, and you write that code as you go |

## Part 2: The labs

| Lab | Product | What you can show afterwards | Tenant |
| --- | --- | --- | --- |
| [1. Observability](../labs/1-observability.md) | Application Insights, Azure Monitor | A dashboard, alerts, and one incident that you investigated | Any |
| [2. Governance toolkit](../labs/2-governance-toolkit.md) | Agent Governance Toolkit | A policy that stops a tool call before it happens | Any |
| [3. Foundry](../labs/3-foundry.md) | Red teaming, guardrails | The attack success rate, before and after | Any |
| [4. Gateway](../labs/4-gateway.md) | Azure API Management | Model and tool calls behind one gateway that can't be walked around | Any |
| [5. Identity](../labs/5-identity.md) | Entra, Entra Agent ID | A permission matrix, and an agent that Entra blocks | Lab |
| [6. Agent 365](../labs/6-agent-365.md) | Agent 365 | An agent with an owner, and proof of what "block" really does | Lab |
| [7. Perception](../labs/7-perception.md) | Microsoft Perception | An attack path found by one agent, about another | Lab |

**Every lab is planned, and none is built.** Each guide says what to build, how it is deployed, and how to prove it. When a lab is built, its plan becomes real commands.

Labs 1 to 4 can come in any order, but lab 1 helps you see what the others do. Labs 5 to 7 need a tenant where you are an administrator: the lab tenant. Do them in order. The agent has to run there too, so [deploy it to that tenant](0-deploy-step-by-step.md#more-than-one-tenant) first.

## Everything is deployable

You must be able to move all of this to another tenant. So each lab says how each part gets there:

| How | Used for |
| --- | --- |
| **Bicep** | Everything that Bicep can do. This is the first choice |
| **Script** | What only an API can do, such as sponsors in Entra. It can run twice without harm, and has a way to undo it |
| **By hand** | What Microsoft offers only in a portal. The guide lists each click, and a script checks the result where it can |

Three rules go with it:

- Each lab is off by default. `make deploy` without any lab gives the same agent as today.
- Each lab can be removed on its own, together with its costs.
- Nothing about a tenant is in the repo. It is all in a settings file that Git ignores.

## How each lab works

Each lab is one pull request. The steps are always the same:

1. **Predict.** Write down what you think the product will do.
2. **Deploy** it with code.
3. **Try to break it**, or get around it.
4. **Write down** what it did, what it didn't, and what surprised you.

The last step is what you talk about in an interview. The [threat model](threat-model.md) says which risks are worth attacking.
