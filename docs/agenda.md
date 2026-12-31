# Agenda

This page is the plan for the whole project: a small agent, and one lab for each thing worth learning about it. The agent is only the thing to try them on, so it gets no new features.

## The labs

The first four are about the agent itself: what it does, what it records and how good it is.

| Lab | What you learn | Status |
| --- | --- | --- |
| [1. Ask the agent](lab-guides/01-ask-the-agent.md) | How it answers from the guides, limited to what you may read | Built, runs in Azure. `make test` hasn't been confirmed yet |
| [2. Findings, requests and approvals](lab-guides/02-findings-and-requests.md) | Tools that act, and approvals that the chat can't replace | Built, deployed in Azure. Only `list_findings` has been tried there. `run_saved_query`, `request_change` and `apply_change` haven't |
| [3. Traces](lab-guides/03-traces.md) | Following every step of a conversation, under one ID | Built, not confirmed in Azure |
| [4. Evaluations](lab-guides/04-evaluations.md) | Measuring how good the answers are, before a release and in live use | **Started.** Three questions run with two judges. Running them in CI/CD and continuously isn't set up |

The others each cover a Microsoft product that secures or governs agents. Lab 5 is started: its guide is ready, and its code, dashboard and alerts aren't built yet. **A lab gets its guide when you start it**, so that the guide follows from what you want to learn, and not from an old plan.

| Lab | Product | What you can show afterwards | What it needs |
| --- | --- | --- | --- |
| [5. Observability](lab-guides/05-observability.md) | Application Insights, Azure Monitor | Where the time goes, everything the agent touched, a dashboard, alerts, and one incident that you investigated | Any tenant |
| 6. Gateway | Azure API Management | Model and tool calls behind one gateway that can't be walked around | Any tenant. The gateway costs money while it exists |
| 7. Governance toolkit | Agent Governance Toolkit | A policy that stops a tool call before it happens | Any tenant |
| 8. Foundry | Red teaming, guardrails | The attack success rate, before and after | Any tenant |
| 9. Identity | Entra, Entra Agent ID | A permission matrix, and an agent that Entra blocks | Your lab tenant. Blocking an agent needs Agent 365 with Entra P1, or Microsoft 365 E7 |
| 10. Agent 365 | Agent 365 | An agent with an owner, and proof of what "block" really does | Your lab tenant, and an Agent 365 license |
| 11. Perception | Microsoft Perception | An attack path found by one agent, about another | Your lab tenant, and a Defender P2 product. It charges for use, and a budget doesn't stop it |

Do lab 5 first, because it shows you what the others change. The gateway comes right after it, so that you can compare what the agent records with what the gateway records, for the same trace ID. Labs 7 and 8 can come in any order. Do labs 9 to 11 in order. You have to be an administrator of the lab tenant, and the agent has to run there, so [deploy it to that tenant](setup/deploy.md#more-than-one-tenant) first.

**Memory is open.** The agent could remember your preferences, but that isn't built, and no lab waits for it.

## Everything is deployable

You must be able to move all of this to another tenant. So each product lab says how each part gets there:

| How | Used for |
| --- | --- |
| **Bicep** | Everything that Bicep can do. This is the first choice |
| **Script** | What only an API can do, such as sponsors in Entra. It can run twice without harm, and has a way to undo it |
| **By hand** | What Microsoft offers only in a portal. The guide lists each click, and a script checks the result where it can |

Three rules go with it:

- Each lab is off by default. `make deploy` without any lab gives the same agent as today.
- Each lab can be removed on its own, together with its costs.
- Nothing about a tenant is in the repo. It is all in a settings file that Git ignores.

## How each product lab works

Each lab is one pull request. The steps are always the same:

1. **Predict.** Write down what you think the product will do.
2. **Deploy** it with code.
3. **Try to break it**, or get around it.
4. **Write down** what it did, what it didn't, and what surprised you.

The last step is what you talk about in an interview. The [threat model](agent-spec/threat-model.md) says which risks are worth attacking.
