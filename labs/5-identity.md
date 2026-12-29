# Lab 5. Identity

> **Planned.** Nothing here is built yet. It needs the agent in [your lab tenant](../docs/0-deploy-step-by-step.md#more-than-one-tenant).

Entra gives agents an identity of their own, called an agent ID. Our agent already has one, because Foundry made it when the agent was published. In this lab you find out what it can do, take away what it doesn't need, and let Entra block it.

## What you need

| What | For |
| --- | --- |
| Agent ID Administrator, or Cloud Application Administrator | Managing agent identities |
| Conditional Access Administrator | Policies for agents |
| Agent 365 with Entra P1, or Microsoft 365 E7 | [Conditional Access for agents](https://learn.microsoft.com/entra/identity/conditional-access/agent-id) |

## What to build

| Part | How |
| --- | --- |
| The app registration that [you made by hand](../docs/2a-register-the-app.md), and a second one only for approvals | Bicep, with the [Graph extension](https://learn.microsoft.com/graph/templates/bicep/overview-bicep-templates-for-graph) |
| A list of what every identity can really do | Script |
| A sponsor for the agent: the person who answers for it | Script |
| A Conditional Access policy for the agent, first in report-only mode | Script if Graph allows it. The docs show only the portal |

[Bicep has no types](https://learn.microsoft.com/graph/templates/bicep/reference/overview) for agent identities or Conditional Access, so those need Microsoft Graph.

## The gap to close

When you ask a question, the agent gets a token to use the tools as you. If you are also an approver, that token holds the approver role too. Someone who took over the agent's container could use it to decide on other people's requests.

With a second registration, `make approve` uses a token that the agent never gets. Write the test first: today, the token that the agent receives is accepted at the approval address. Afterwards it must be refused.

## Know this first

- The Graph extension needs a tenant that allows Microsoft Graph. Keep the way by hand for a tenant that doesn't.
- The app's address is `api://` with its own ID, which exists only after the app does. The docs don't show how to set that in one template, so try it first.
- For an agent identity, Conditional Access can [only block](https://learn.microsoft.com/entra/identity/conditional-access/policy-autonomous-agents). There is nothing in between, such as asking for a second factor.
- Our agent uses **two** kinds of access: its own identity for the model and the search, and your token for the tools. A policy for the agent's identity can't affect the second.
- Start in report-only mode. A policy for "all agents" also hits agents that Microsoft made, such as those of Perception.

## Try this

1. **Fill in the matrix.** For each identity: what it can do, what it needs, and the difference.
2. **Block the agent** with Conditional Access. Which parts stop, and which still work?
3. **Disable the agent's identity.** Entra then gives it no new tokens. How long does the agent keep working with the old one?
4. **Remove the sponsor's account.** What happens to the agent?
5. **Use two real people.** You are an administrator here, so you can make a second test user. That proves what one account never could: that two people are kept apart. The rest of the project must still work with one.

## What you can show

- The matrix, made by a script.
- The approver gap: the test that failed, the change, and the test that passes.
- How many minutes it takes to cut off an agent, measured.

## Remove it

A script removes the policy, the sponsor and the registrations that Bicep made. `make destroy` removes only the resource group, so it leaves them behind. Remove the policy first, or it may block the next deployment.
