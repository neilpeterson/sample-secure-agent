# 6. Agent Governance Toolkit

> **Planned.** Nothing here is built yet.

The [Agent Governance Toolkit](https://github.com/microsoft/agent-governance-toolkit) is Microsoft's open-source library that checks what an agent is about to do, before it does it. You write the rules in a policy file. It runs inside the agent's own program and needs no Azure service or license.

## Why it is interesting here

This project already has a strong rule: `apply_change` needs a recorded approval, and the MCP server checks it. The toolkit adds a second check, in a different place. So the real question of this lab is: **which rule belongs where?**

| | A check in the MCP server | A check in the agent |
| --- | --- | --- |
| Covers | Every caller, also one that skips the agent | Only this agent, but all its tools |
| Someone took over the agent's container | Still works | Can be switched off |
| Knows about the conversation | No | Yes |

## What to build

| Part | How |
| --- | --- |
| The toolkit in the agent's container | Code in `src/agent/`, in its image |
| A policy file: which tools are allowed, which need a person, and how many calls per question | A file in the repo |
| The toolkit's record of each decision, in the traces | Code |

## Know this first

- It is a beta. The main package and its core have different version numbers, and the class names differ between Microsoft's own pages. Pin the versions, and follow the [tutorial for Agent Framework](https://microsoft.github.io/agent-governance-toolkit/tutorials/34-maf-integration/).
- **The docs don't say whether it sees calls to MCP tools**, only that it checks tool calls. Four of our five tools are MCP tools, so test that first. If it doesn't, that is a finding worth writing about.
- This agent uses fixed versions of Agent Framework packages. Check that the toolkit accepts them before you change anything.
- The owner's package feed can lag behind, so the packages may be missing there.

## Try this

1. **A policy that blocks one tool.** Ask for that tool. Is it stopped, and what does the person see?
2. **Allow only what is listed.** Add a harmless tool to the MCP server and forget to list it. Is it refused?
3. **A limit** on calls for each question. Ask something that makes the agent loop.
4. **A broken policy file.** Does the agent refuse everything, or allow everything?
5. **Its own red team scan**, `agt red-team scan`. Compare it with Foundry's in [lab 7](07-foundry.md).
6. **The claim that it covers all ten OWASP risks.** Compare it with our [threat model](../agent-spec/threat-model.md). What does "covers" mean?

Run your [evaluations](04-evaluations.md) before and after. The toolkit says that it adds less than a millisecond. Measure it.

## What you can show

- A policy file, and a trace of a call that it stopped.
- One page: when you would check in the agent, in the tool, or in the gateway of [lab 8](08-gateway.md).

## Remove it

Publish the agent without it. It costs nothing.
