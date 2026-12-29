# 4. Read a trace

A trace is the record of everything that happened to answer a question: each call to the model, each search, how long it took and what came back. In this guide you ask the agent something, and then follow that conversation step by step.

Traces were switched on in stage 1. This stage gives each conversation a number that you can look up.

## Before you start

You need a deployed agent. If you deployed before this stage existed, deploy again with `make deploy`, or with steps 1, 5, 6, 9 and 10 of [Deploy, step by step](0-deploy-step-by-step.md). It saves the address of your logs in `.env`.

The commands are for the macOS Terminal. Run them from the top folder of the project.

## 1. Have a conversation

```
.venv/bin/python src/client/chat.py
```

`make chat` runs the same command. The first lines show a trace ID, which is 32 letters and digits. Ask these questions, then press Enter on an empty line to stop:

- Why does my service fail LC-101, and how do I fix it?
- How do I fix LC-401?
- Which controls does billing-api fail?

Copy the trace ID. The client made it up and sends it with every question, so the whole conversation is recorded under it. It says nothing about who you are.

Wait about 5 minutes. Traces don't arrive at once.

## 2. See it in the portal

In the [Foundry portal](https://ai.azure.com), open the project `agents`, then your agent under **Build > Agents**, and then the **Traces** tab. Search for your trace ID, and select a step to see its details.

You can see the same thing in the [Azure portal](https://portal.azure.com). Open your resource group, then the Application Insights resource, and then **Agents (Preview)**.

Each question looks like this:

```
invoke_agent                     The whole question, from start to end
├── chat                         The model reads the question and asks for a search
├── execute_tool search_guides   The agent searches, with the user's token
└── chat                         The model writes the answer
```

A question about findings has a step such as `execute_tool list_findings` instead. Below it are the steps of the MCP server, which is a separate program. They are in the same trace because the agent passes the trace ID along.

There can be more searches, and Foundry adds steps of its own around these.

## 3. Ask the logs yourself

The portal shows one trace nicely. A query can answer your own questions. In the Azure portal, open the Log Analytics workspace in your resource group and select **Logs**. If you see a list of ready-made queries, close it, and choose **KQL mode**. Put your trace ID in the first line of each query.

**What happened, in order?** Every step, with its time and its tokens:

```
let trace = "YOUR-TRACE-ID";
union AppRequests, AppDependencies
| where OperationId == trace
| project TimeGenerated, Name, Milliseconds = round(DurationMs), Success,
    TokensIn = toint(Properties["gen_ai.usage.input_tokens"]),
    TokensOut = toint(Properties["gen_ai.usage.output_tokens"])
| order by TimeGenerated asc
```

Don't add up all the tokens. `invoke_agent` already holds the total of the `chat` steps below it.

**What did the agent search for, and what did it find?**

```
let trace = "YOUR-TRACE-ID";
AppDependencies
| where OperationId == trace and Name startswith "execute_tool"
| project TimeGenerated,
    Asked = tostring(Properties["gen_ai.tool.call.arguments"]),
    Found = tostring(Properties["gen_ai.tool.call.result"])
| order by TimeGenerated asc
```

If `Asked` and `Found` hold a short reference instead of text, Azure keeps the text in a table of its own. Use this query instead:

```
let trace = "YOUR-TRACE-ID";
AppGenAIContent
| where TraceId == trace and isnotempty(ToolCallResult)
| project TimeGenerated, Asked = ToolCallArguments, Found = ToolCallResult
| order by TimeGenerated asc
```

Look at what was found for LC-401. If you played the security team, there is a passage from `lc-401-emergency-access.md`. After `make play AS=engineer`, the same question finds none.

**What did the MCP server do?** Its own record, under its own name:

```
let trace = "YOUR-TRACE-ID";
union AppRequests, AppDependencies
| where OperationId == trace and AppRoleName == "compliance-tools"
| project TimeGenerated, Name, Milliseconds = round(DurationMs), Success
| order by TimeGenerated asc
```

**Did anything fail?** Every failed step of the last day, from all conversations:

```
union AppRequests, AppDependencies, AppExceptions
| where TimeGenerated > ago(1d) and (Success == false or Type == "AppExceptions")
| project TimeGenerated, OperationId, Name, ResultCode, OuterMessage
| order by TimeGenerated desc
```

**What does it cost?** Tokens for each hour of the last day:

```
AppDependencies
| where TimeGenerated > ago(1d) and Name startswith "chat"
| summarize Calls = count(),
    TokensIn = sum(toint(Properties["gen_ai.usage.input_tokens"])),
    TokensOut = sum(toint(Properties["gen_ai.usage.output_tokens"]))
    by bin(TimeGenerated, 1h)
| order by TimeGenerated asc
```

To run a query from the Terminal, put it between the single quotes. The Azure CLI may ask to install an extension first.

```
set -a; source .env; set +a
az monitor log-analytics query --workspace "$WORKSPACE_ID" --analytics-query 'AppDependencies | where TimeGenerated > ago(1h) | summarize count() by Name' --output table
```

## 4. Follow a bad answer from an evaluation

The evaluation in [stage 5](5a-run-the-evaluation.md) shows a trace ID with each question that went wrong. Look it up in the same way. If the right guide isn't in `Found`, the search is the problem. If it is there but the answer is wrong, look at the instructions or the model.

## 5. Check that no token is in there

```
.venv/bin/python -m pytest tests/test_traces.py
```

`make test` runs this too, with the other tests. It asks a question, waits for the trace, and checks that every step arrived. Then it looks through every table for a user token. It can take up to 15 minutes.

## Who can read the traces?

The traces hold the full questions, the answers and the passages. When someone from the security team asks about LC-401, the text of that restricted guide is in the trace. **Anyone who can read the logs can read it there**, whatever the search allows.

In this project, that is you and anyone who manages your subscription. Playing the engineer doesn't change that, so you can still read older traces that hold restricted text. A real engineer would have no role on the logs. In a real company you have three choices:

- Give few people access to the logs.
- Keep the text out. Set `TRACE_CONTENT=false` in `.env`, then build and publish the agent again with steps 9 and 10 of [Deploy, step by step](0-deploy-step-by-step.md). You still see the steps, times and tokens. This changes only new traces, and only what the agent itself records.
- Protect the text with [a table of its own](https://learn.microsoft.com/azure/azure-monitor/app/protect-sensitive-content), which needs an extra role to read.

Traces are deleted after 30 days.

## What a trace doesn't tell you

- **Who asked.** Neither the agent nor the MCP server records the user's name. The compliance table does, for each request and decision.
- **What was hidden.** The search leaves out restricted guides without saying so. You see what was found, not what was held back.
- **What the search service did inside.** You see the question and the result, not the steps between.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| Nothing under your trace ID | Wait another 5 minutes. In the portal, also check that the time range covers your conversation. |
| "WORKSPACE_ID" is missing | Deploy again, as in "Before you start". |
| No access to the logs | A new role can take 10 minutes to work. |
