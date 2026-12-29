# Lab 6. Agent 365

> **Planned.** Nothing here is built yet. It needs the agent in [your lab tenant](../docs/0-deploy-step-by-step.md#more-than-one-tenant).

Agent 365 is Microsoft's control center for all the agents in an organization. It has a list of them, called the registry, and shows who owns each one, what it does and what it may use. In this lab you bring our agent into it, and test what its controls really do.

## What you need

| What | Why |
| --- | --- |
| An [Agent 365 license](https://www.microsoft.com/licensing/faqs/122) for at least one user. It builds on another license, such as Microsoft 365 E5 | The full features. Microsoft says that a basic registry comes without it |
| Global Administrator | Accepts the terms, once |
| AI Administrator | Daily work, such as approving agents |

## What to build

| Part | How |
| --- | --- |
| The license, and accepting the terms | By hand |
| Sending the agent's activity to Agent 365: `a365LoggingEnabled` on the Foundry account | Bicep, with a [preview API version](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-agent-365-data-collection) |
| Publishing the agent, so that it shows up in the registry | Find out how. Our agent runs, but Foundry reports it as "not published" |
| A list of the registry, to compare with what we deployed | Script, with a preview of Microsoft Graph that only reads |
| An owner, access rules and an access review | By hand |

A script should check the parts done by hand, so that a new tenant is ready only when it says so.

## Know this first

- **"Block" isn't an off switch.** For an agent from Foundry, it [only affects Copilot Chat](https://learn.microsoft.com/microsoft-agent-365/admin/agent-actions). Our chat calls Foundry directly.
- **Activity is sent by default** once the tenant has Agent 365. Our traces can hold restricted passages, so find out what is sent before you switch it on.
- Bicep doesn't know `a365LoggingEnabled` yet and gives a warning. The project allows no warnings, so that line needs an exception, with a reason.
- Defender's alerts for Foundry agents [need this license](https://learn.microsoft.com/defender-xdr/security-for-ai/transition-agent-security-to-agent-365) too.

## Try this

1. **Block the agent, then run `make chat`.** Predict the result first.
2. **Build a real off switch.** Compare four ways: block it here, stop its computing power (the same page offers that), disable its identity as in [lab 5](5-identity.md), and stop the MCP server. Which one stops everything, and how fast?
3. **Attack it** as in [lab 3](3-foundry.md). Does an alert show up in Defender? Compare it with your own from [lab 1](1-observability.md).
4. **Find an agent that nobody registered.** Deploy a second one, and see whether and when it appears.
5. **Review it as a manager would.** Can you say who owns the agent, what it can reach and when someone last checked, from the portal alone?

## What you can show

- A table of the four ways to stop an agent, with times.
- An operating model on one page: who approves a new agent, who reviews it, and who may stop it.
- What Agent 365 adds to a well-built agent, and what it doesn't.

## Remove it

Turn off the setting in Bicep, take the agent out of the registry, and cancel the license if you bought it for this.
