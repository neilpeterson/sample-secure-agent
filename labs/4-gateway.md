# Lab 4. Gateway

> **Planned.** Nothing here is built yet.

A gateway is one place that all calls go through. Here it is Azure API Management, in front of the model and the MCP server. This guide assumes that you know API Management, and covers what is different about agents.

Microsoft now also has a separate product called Azure AI Gateway. This lab uses API Management on purpose. Its features for AI [stay supported](https://learn.microsoft.com/azure/ai-gateway/compare-api-management-service).

## What to build

| Part | How |
| --- | --- |
| API Management, in a Bicep file of its own | Bicep |
| The MCP server behind it, as an API of the type `mcp` | Bicep, with a preview API version |
| The model behind it | Bicep, and a new setting for the agent |
| The policies | XML files that Bicep loads |

| Policy | What it does here |
| --- | --- |
| `validate-azure-ad-token` | Refuses a bad token before it reaches the MCP server |
| `rate-limit-by-key` | Limits tool calls for each person, using the ID in their token |
| `llm-token-limit`, `llm-emit-token-metric` | Limits and counts tokens |
| `llm-content-safety` | Checks prompts. It also works for MCP tools |

## Know this first

- **Consumption isn't on the list** of [tiers that support MCP servers](https://learn.microsoft.com/azure/api-management/mcp-server-overview). Developer and Basic v2 are.
- **Never read or log the response body** on the MCP API. That breaks streaming. If logging is on for all APIs, set the logged bytes of the response to 0.
- **The person's token must reach the MCP server**, because the server still decides. API Management doesn't always pass it on. If the server answers 401, look there first.
- **Connecting Foundry to a gateway doesn't send this agent through it.** Our code opens the connections. For the tools, change `TOOLS_URL`. The model's address comes from `FOUNDRY_PROJECT_ENDPOINT`, which Foundry sets, so it needs a setting of our own.
- **At the model, everyone looks the same.** The agent signs in there as itself. To count tokens for each person, the agent has to say who it is for, and the gateway has to be able to trust that.

## The hard part: no way around it

The MCP server has a public address, so a caller can skip the gateway. A virtual network isn't possible under the owner's Azure policy. One way without keys: the gateway adds a second token, from its own managed identity, and the server refuses calls that don't have it.

## Try this

1. **Go around it.** Call the MCP server directly with a valid token, before and after that change.
2. **Use up a limit.** What does the person see when the gateway answers 429?
3. **Poison a tool result**, as in [lab 3](3-foundry.md). Does `llm-content-safety` catch it here, and does streaming survive?
4. **Compare.** The same rule in the toolkit, in Foundry and in the gateway. Which would you use for one agent? For fifty?

`make test` and your [evaluations](../docs/5-evaluate.md) must give the same results through the gateway. The test that looks for tokens in the logs has to cover the gateway's logs too.

## What you can show

- The Bicep and the policies, which work in any tenant.
- A report of tokens for each person.
- One page: where to put each control when an agent uses tools.

## Remove it

API Management costs money for as long as it exists. Turning the lab off must remove it, and clear the deleted service, which otherwise keeps its name in use.
