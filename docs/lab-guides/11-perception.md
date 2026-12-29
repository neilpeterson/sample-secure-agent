# 11. Perception

> **Planned.** Nothing here is built yet. It needs the agent in [your lab tenant](../setup/deploy-step-by-step.md#more-than-one-tenant).

Microsoft Perception is a team of security agents inside Microsoft Defender. Red agents look for ways in, blue agents investigate alerts, and green agents suggest what to fix. In this lab they look at the tenant where our agent runs.

It isn't a tool for testing agents. Nothing in the docs says that it looks at Foundry agents. So this lab has two questions: what does it find **around** our agent, and how does Microsoft **govern** agents of its own that have this much access?

## What you need

| What | Why |
| --- | --- |
| [A Defender P2 product](https://learn.microsoft.com/security/agentic-security/agentic-security-get-started), which Microsoft 365 E5 includes | Without one it doesn't appear |
| Security Administrator, and Owner of the subscription | The setup |
| A subscription with normal billing. Dev/Test isn't supported | It charges for what its agents do |

Check these before anything else. The docs don't say whether a trial or developer tenant is enough.

## What to build

| Part | How |
| --- | --- |
| Setup, billing and connecting Defender | By hand, in the Defender portal |
| Access for the Recon Agent, which looks for attack paths | [Microsoft's own script](https://learn.microsoft.com/security/agentic-security/recon-agent-setup) |
| Removing that access again | Script. The docs don't have one |
| Something to find: a few weak settings, in a resource group of their own | Bicep |

I found no way to set up Perception itself with code. So for a new tenant this is a checklist, and only the parts around it are deployable.

## Know this first

- **A budget doesn't stop it.** Perception [keeps running](https://learn.microsoft.com/security/agentic-security/agentic-security-manage-costs) after the budget is used up, and costs can show up a day late. The docs give no prices, so use their cost estimator first.
- **The Recon Agent can read a lot:** users, groups, apps, policies and sign-in logs in the whole tenant, and every resource in the subscription. Use a tenant with nothing real in it.
- Setup creates agent identities. A Conditional Access policy from [lab 9](09-identity.md) that blocks all agents breaks them.

## Try this

1. **Run the Recon Agent.** Does it find a path to the compliance table, or to the restricted guides? Compare it with our [threat model](../agent-spec/threat-model.md).
2. **Give it something to find.** Deploy the weak settings, and run it again.
3. **Give a blue agent an alert** from [lab 10](10-agent-365.md), and check its conclusion against the traces.
4. **Govern the security agents.** Put Perception's identities in the matrix of lab 9. Who is their sponsor? What can they reach? Would you approve them?

## What you can show

- An attack path that it found, and what you changed.
- One page: what Microsoft's security agents may do in your tenant, and how you limit them.
- The real cost of a few runs.

## Remove it

Delete the pay-as-you-go setup in the Defender portal, remove the Recon Agent's access, and delete the weak settings. Check the bill two days later.
