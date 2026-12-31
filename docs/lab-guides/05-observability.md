# 5. Observability

This guide teaches you how to find out what an AI agent did, how well, and why, from what it recorded. You need no experience with it. The compliance agent in this project is the example.

1. [What observability is](#1-what-observability-is)
2. [How it is used](#2-how-it-is-used)
3. [Common strategies](#3-common-strategies)
4. [Set it up in this project](#4-set-it-up-in-this-project)
5. [Run it locally](#5-run-it-locally)
6. [Run it in CI/CD](#6-run-it-in-cicd)
7. [Run it continuously](#7-run-it-continuously)

Two parts at the end are for later: [More queries](#more-queries) and [Send traces to Azure yourself](#send-traces-to-azure-yourself).

## 1. What observability is

Observability means that you can answer questions about a system from the outside, using only what it recorded. That includes questions you didn't think of when you built it.

Start with one. Have a short conversation, and copy the trace ID that it prints:

```
.venv/bin/python src/client/chat.py
```

Ask "Which controls does billing-api fail?", and press Enter on an empty line to stop. Wait about 5 minutes. Then open the [Azure portal](https://portal.azure.com), go to your resource group, open the Log Analytics workspace whose name doesn't contain `services`, select **Logs**, and choose **KQL mode**. KQL is the language for asking questions about logs. Paste this, with your trace ID:

```kql
let trace = "YOUR-TRACE-ID";
union AppRequests, AppDependencies
| where OperationId == trace
| project TimeGenerated, AppRoleName, Name, Milliseconds = round(DurationMs), Success
| order by TimeGenerated asc
```

One short question gives about 30 rows. Each row is a **span**: one step, with a start, a duration and details. All spans with the same ID form a **trace**, the story of one request. [Lab 3](03-traces.md) explains how to read one.

Now start a new chat, and ask about a service that doesn't exist: "Which controls does shop-api fail?" The agent answers that it can't find any findings for that service.

To find that out, the agent called `list_findings`, one of its **tools**: a function that it can use to look something up. The tool sent back "There is no service called 'shop-api' with findings" instead of a result.

Run the query again with the new trace ID, and look at the `Success` column. Every row says `true`, also the one for `list_findings`. The person didn't get what they asked for, but no program crashed, so the records show no problem.

That is why agents need more than ordinary monitoring:

| Ordinary software | An agent |
| --- | --- |
| Takes the same path for the same input | Chooses its own steps, and may choose others next time |
| Fails with an error | Fails with a polite, wrong answer |
| Costs about the same for each request | Costs more when it thinks longer or repeats itself |
| Does what its code says | Does what a model decided, with someone's access |

**Monitoring** tells you that something is wrong. **Observability** lets you find out why.

There are three kinds of record. **Traces** show the steps of one request, **metrics** are numbers over time, and **logs** are lines of text from a program.

**OpenTelemetry**, or OTel, is the open standard for all three. It fixes how a step is recorded, how the trace ID travels from one program to the next, and what the details are called. So you can change the tool that reads them without changing the program. The [names for generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/), which start with `gen_ai.`, aren't final yet. After you upgrade a package, check that your queries still find something.

## 2. How it is used

Developers use it to explain a bad answer, operations to keep the agent fast and available, and security to see what it touched. For an agent, eight topics are worth covering:

| Topic | What to watch |
| --- | --- |
| **Performance** | Time for the whole answer, for each step, and to start up |
| **Reliability** | Errors, refusals, missing steps, retries, limits that were reached |
| **Security** | Every tool, document, service and identity, and every refusal |
| **Cost** | Tokens for each question, cached tokens, and the price of the logs |
| **Behavior** | Steps for each question, loops, a sudden change in which tools it uses |
| **Quality** | Scores on live conversations. [Lab 4](04-evaluations.md) covers this |
| **Change** | The same numbers before and after a new version, model or prompt |
| **The telemetry itself** | Is it complete? Who can read it? What does it hold? |

## 3. Common strategies

**Get what is free, then add what is missing.** Platforms and packages record a lot by themselves. They can't know what matters to your business, such as "this was refused". You add that.

**Look at percentiles, not averages.** The p50 is the time that half of the requests stay under. The p95 is the time that 95% stay under. An average hides the one person in twenty who waits a long time.

**Decide what "good" is.** A **service level objective**, or SLO, is a target such as "95% of answers within 15 seconds, over 7 days". What you allow to go wrong is the **error budget**. Without a target, no number is good or bad.

**Alert on what people notice.** "Answers are slow" is worth waking up for. "The processor is at 80%" isn't. Every alert needs someone who acts on it.

**Sample with care.** Sampling keeps only part of the traces, to save money. Keep all errors and slow requests. Never sample records that you need as evidence.

**Traces aren't an audit log.** They help you investigate, but they can be sampled, delayed or lost, and they expire. For proof, use a record that is written with the action itself, such as our compliance table, and the logs that Azure keeps about its own services.

**Decide what not to record.** Full questions and answers are the best help with a bad answer, and the biggest risk if the wrong person reads them.

## 4. Set it up in this project

### The agent is already instrumented

You don't have to turn on tracing in our agent. It already records its steps, and you saw them in section 1. But if you search `src/agent/` for `agent_framework.observability`, you find nothing, because the packages do the work:

| Job | Who does it | What you see in our code |
| --- | --- | --- |
| Make the spans | Agent Framework, by default | Nothing |
| Collect and send them | Foundry's hosting package, when the agent starts | `ResponsesHostServer` in `src/agent/main.py` |
| Decide whether to record the text | A setting of the container | `TRACE_CONTENT`, which `scripts/publish_agent.py` passes on |

You import `agent_framework.observability` only to add a step of your own, or to run an agent without Foundry's hosting. You do both below: first in a small agent of your own, to see how the parts fit together, and then in the real one.

### Try it in a small agent

Here you write the smallest agent that shows its own trace. Foundry doesn't host it, so you do the collecting and sending yourself. It runs on your machine and touches nothing in the deployed agent, except that it uses the same model.

It gets Python packages of its own, the same versions as the real agent:

```
mkdir -p observability
.venv/bin/python -m venv observability/.venv
observability/.venv/bin/pip install -r src/agent/requirements.txt azure-monitor-opentelemetry==1.8.13
```

Create the file `observability/first_trace.py`:

```python
"""A tiny agent that prints its own trace. It uses the project's model, and a made-up tool."""

import asyncio
import os

from agent_framework import Agent, tool
from agent_framework.foundry import FoundryChatClient
from agent_framework.observability import configure_otel_providers
from azure.identity.aio import AzureCliCredential
from dotenv import load_dotenv
from opentelemetry.sdk.trace.export import ConsoleSpanExporter

load_dotenv(os.environ.get("ENV_FILE", ".env"))


def one_line(span) -> str:
    milliseconds = (span.end_time - span.start_time) // 1_000_000
    parent = f"{span.parent.span_id:016x}" if span.parent else "none"
    return f"{span.name:32} {milliseconds:6} ms   id {span.context.span_id:016x}   parent {parent}\n"


# 1. Say where the spans go. Do this once, before the agent runs.
configure_otel_providers(service_name="first-trace", exporters=[ConsoleSpanExporter(formatter=one_line)])


# 2. A tool, and an agent that may use it. Nothing here mentions telemetry.
@tool(approval_mode="never_require")
def count_findings(service: str) -> str:
    """Count the open findings of a service."""
    return f"{service} has 2 open findings."


async def main() -> None:
    async with AzureCliCredential() as credential:
        agent = Agent(
            client=FoundryChatClient(
                project_endpoint=os.environ["PROJECT_ENDPOINT"], model=os.environ["CHAT_MODEL"], credential=credential
            ),
            name="first-trace",
            instructions="Use the tool to answer. Answer in one sentence.",
            tools=[count_findings],
        )
        answer = await agent.run("How many open findings does billing-api have?")
        print(f"\nAnswer: {answer.text}\n")


asyncio.run(main())
```

```
observability/.venv/bin/python observability/first_trace.py
```

After a few seconds you see something like this. The answer can appear between the lines:

```text
chat gpt-5.4-mini                  3596 ms   id dadb0ba5acce46e2   parent 8388441348444161
execute_tool count_findings           0 ms   id f559c606c978da13   parent 8388441348444161
chat gpt-5.4-mini                  1144 ms   id 579b03a89d60c2dd   parent 8388441348444161
invoke_agent first-trace           4744 ms   id 8388441348444161   parent none
```

That is a whole trace. The model asked for the tool, the tool ran, and the model wrote the answer. All three have the same parent, `invoke_agent`, which comes last because a span is sent when it ends.

Three parts did this:

| Part | Its job | Here |
| --- | --- | --- |
| **Instrumentation** | Makes the spans | Built into Agent Framework, and on by default |
| **Provider** | Collects them, and adds the name of the program | `configure_otel_providers` makes it |
| **Exporter** | Sends them somewhere | `ConsoleSpanExporter` prints them |

Comment out `configure_otel_providers` and run it again. The agent works, but the spans go nowhere. **Recording and sending are separate**, and forgetting the second is the usual reason that a trace is missing.

### See the details

A span carries attributes. Replace the function `one_line` with this, to show four of them:

```python
SHOW = ("gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens", "gen_ai.tool.call.arguments", "gen_ai.tool.call.result")


def one_line(span) -> str:
    milliseconds = (span.end_time - span.start_time) // 1_000_000
    details = {name: str(value)[:80] for name, value in span.attributes.items() if name in SHOW}
    return f"{span.name:32} {milliseconds:6} ms   {span.status.status_code.name}   {details}\n"
```

Run it. You see the tokens, but nothing about what the tool got or gave back. Agent Framework leaves out all text unless you ask for it, because it can hold personal or secret data. Ask for it:

```python
configure_otel_providers(
    service_name="first-trace",
    exporters=[ConsoleSpanExporter(formatter=one_line)],
    enable_sensitive_data=True,
)
```

Now `execute_tool` shows the service it was asked about, and its result. In the deployed agent, `TRACE_CONTENT` is this switch.

### Add a step of your own

The framework knows that a tool ran, but not what happened inside. Import `get_tracer` next to `configure_otel_providers`:

```python
from agent_framework.observability import configure_otel_providers, get_tracer
```

Add `"findings.count"` to `SHOW`, and replace the tool:

```python
@tool(approval_mode="never_require")
def count_findings(service: str) -> str:
    """Count the open findings of a service."""
    with get_tracer().start_as_current_span("read_findings") as step:
        count = 2
        step.set_attribute("findings.count", count)
    return f"{service} has {count} open findings."
```

Run it. There is a new step, `read_findings`, with your own attribute. It started inside the tool, so the tool is its parent. You didn't have to say so: OTel keeps track of the current step.

Now break it. Put this line above `count = 2`:

```python
        raise RuntimeError("The table is away.")
```

`read_findings` and `execute_tool` say `ERROR`. But `invoke_agent` doesn't, and the agent politely says that it couldn't find out. **If you watch only the top of the trace, you miss this.** Take the line out again.

### Add a step to the real agent

In our agent, nothing records the call to the search service. Close that gap in `src/agent/knowledge.py`. Add the import:

```python
from agent_framework.observability import get_tracer
```

Then, in `search_guides`, replace the block that starts with `async with client:`

```python
        with get_tracer().start_as_current_span("search_knowledge_base") as step:
            async with client:
                result = await client.retrieve(
                    build_request(query, os.environ["KNOWLEDGE_SOURCES"].split(",")),
                    query_source_authorization=user_token,
                )
            documents = {document_name(getattr(found, "blob_url", None)) for found in result.references or []}
            step.set_attribute("search.documents", sorted(documents))
```

Two choices to notice. The names of the documents are recorded even when `TRACE_CONTENT` is `false`, so you can always tell who received a restricted guide, without storing its text. And `user_token` is right there, but never goes into an attribute. No package can check that for you.

Don't add `configure_otel_providers` here. Foundry's hosting package already sets up the provider and the exporter, and a second setup could get in its way. The new step appears in Azure after the next `make deploy`.

### What Foundry gives you, and what is instrumented

Five parts write to the same Application Insights, and none of them is code that we wrote to record a step:

| Who records it | How you recognize it | What you get | What switches it on |
| --- | --- | --- | --- |
| **The Foundry platform** | `AppRoleName` is `agentsv2` or `responsesapi` | The whole question, how long the container took to start, the model's side of each call, and the content filter's results | Connecting Application Insights to the project, in `infra/main.bicep` |
| **Foundry's hosting package**, inside our container | It writes no steps of its own here. It adds the agent's name, version and session to the others | The connection to Application Insights, and a level that keeps noisy logs out | `ResponsesHostServer` in `src/agent/main.py` |
| **Agent Framework**, inside our container | `compliance-agent`, with `invoke_agent`, `chat` and `execute_tool` | Tokens, which tool, its input and its result, and the token and duration metrics | On by default |
| **The MCP and HTTP packages**, on both sides | `tools/call`, `POST /mcp` | The call from the agent to the MCP server, and its arrival | They record by themselves, once a program has an exporter |
| **The Azure packages**, in the MCP server | `compliance-tools`, with `TableClient` | Calls to the table and the logs | `configure_azure_monitor` in `src/mcp_server/main.py` |

What we did ourselves is small: connect Application Insights, call `configure_azure_monitor` in the MCP server, make a trace ID in `chat.py`, and choose with `TRACE_CONTENT` whether the text is recorded.

A hosted agent gets most of this for free. An agent that you run elsewhere needs the exporter and the packages set up by you. The MCP server shows what that means: Foundry doesn't host it, so without our one line it would be silent.

See it for yourself. The last column tells who wrote the row: `aifoundry` is the platform, `mot` is the package in the agent's container, and `dst` is the one in the MCP server.

```kql
union AppRequests, AppDependencies
| where TimeGenerated > ago(7d)
| summarize Steps = count() by AppRoleName, Kind = tostring(split(Name, " ")[0]), SDKVersion
| order by AppRoleName asc, Steps desc
```

Foundry also has ready-made pages. In Application Insights, open **Investigate > Agents (Preview)** for tokens, errors and tool calls, and in the [Foundry portal](https://ai.azure.com) open the agent's **Traces** and **Monitor** tabs. Look at them first. Use KQL for what they don't show.

### What nobody records

| Missing | Why it matters |
| --- | --- |
| That a tool **refused** | It counts as a success |
| The call to the search service | You see `search_guides`, but not what happened inside, unless you added the step above |
| Which documents were **hidden** from the person | The search doesn't say |
| Who called, in the MCP server's own steps | You have to find it in the agent's steps |
| An approver's decision, as a named step | The approve command doesn't go through the agent |
| Someone who writes to the table without our server | No program of ours is involved, so a forged approval leaves no trace |

Knowing your blind spots is part of observability. You closed the one for the search. The next three steps record refusals, stop some waste, and make sure that no step is dropped.

### Record a refusal

In `src/mcp_server/main.py`, add this to the imports:

```python
from opentelemetry import trace
```

Then replace the function `answer`:

```python
async def answer(work: Awaitable[dict]) -> dict:
    """Return the result as JSON. A refusal is an answer too, so that the model can explain it."""
    # The MCP package already made a step for this call. Add what only we know.
    step = trace.get_current_span()
    step.set_attribute("user.id", caller().id)
    try:
        result = await work
    except Refused as reason:
        step.set_attribute("compliance.outcome", "refused")
        step.set_attribute("compliance.refusal", str(reason))
        return {"refused": str(reason)}
    step.set_attribute("compliance.outcome", "done")
    return result
```

- A refusal isn't an error. The rule worked. So it gets its own attribute, and `Success` stays true.
- `user.id` is the ID from the checked token. Never record the name or the token.

### Stop paying for noise

Telemetry costs money for each gigabyte. This shows what you store:

```kql
Usage
| where TimeGenerated > ago(7d)
| summarize Megabytes = round(sum(Quantity), 1) by DataType
| order by Megabytes desc
```

Look at `AppTraces`. The name is misleading: this table holds log lines, not traces. If it is far bigger than the rest, see which program writes it:

```kql
AppTraces
| where TimeGenerated > ago(1d)
| summarize Lines = count(), Megabytes = round(sum(_BilledSize) / 1000000.0, 1) by AppRoleName, Text = substring(Message, 0, 40)
| top 10 by Lines
```

The MCP server writes about 10,000 lines an hour, even when nobody uses it. The MCP package sets the log level to `INFO`. At that level, the exporter logs each upload. That log line is then uploaded, which is logged again. In `src/mcp_server/main.py`, put this just above `configure_azure_monitor`, and add `import logging` at the top:

```python
    # Without this, the exporter logs each upload, and then uploads that log line too.
    logging.getLogger("azure").setLevel(logging.WARNING)
```

The agent doesn't have this problem, because Foundry's hosting package does the same for you.

### Keep every step

The same package keeps only about 5 traces a second, and drops the rest without a warning. That saves money, but leaves holes in a record of who did what. To keep them all, add this to the `env` list in `infra/mcp-server.bicep`:

```bicep
            { name: 'OTEL_TRACES_SAMPLER', value: 'always_on' }
```

### Deploy

Run `make deploy`. It replaces the agent and the MCP server, so don't do it during an evaluation. After an hour, run the two queries about noise again.

## 5. Run it locally

You run these queries in the portal, as in section 1. These are the ones to know. [More queries](#more-queries) has the rest. Before you run one, write down what you expect. The difference is what you learn.

One rule for all of them: **pick one program before you add things up.** The model call is recorded twice, by the agent and by Foundry. If you add both, you count every token twice.

### Performance

**How long do people wait?** Foundry records the whole question as `agentsv2`:

```kql
AppRequests
| where TimeGenerated > ago(7d) and AppRoleName == "agentsv2"
| extend Start = tostring(Properties["hosted_agent.latency.start_type"])
| summarize Questions = count(), p50 = round(percentile(DurationMs, 50)), p95 = round(percentile(DurationMs, 95)) by Start
```

A **cold** start means that Foundry had to start a container first. A **warm** one was already running. With few questions, p95 is only the slowest one or two, so don't trust it below about 100.

**Where does the time go?** One line for each question:

```kql
let agent = AppDependencies
    | where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent" and Name startswith "invoke_agent"
    | project AgentStep = Id, Question = ParentId, Agent = DurationMs;
let steps = AppDependencies
    | where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent"
    | summarize
        Model = sumif(DurationMs, Name startswith "chat"),
        Tools = sumif(DurationMs, Name startswith "execute_tool"),
        ModelCalls = countif(Name startswith "chat")
        by AgentStep = ParentId;
AppRequests
| where TimeGenerated > ago(7d) and AppRoleName == "agentsv2"
| join kind=inner agent on $left.Id == $right.Question
| join kind=inner steps on AgentStep
| project TimeGenerated, OperationId, Total = round(DurationMs), Outside = round(DurationMs - Agent), Model = round(Model), Tools = round(Tools), ModelCalls
| order by Total desc
```

Every step knows its **parent**, the step that started it. The two joins follow that link, from the question to the agent, and from the agent to its steps.

`Outside` is the time before and after the agent itself worked: starting the container, and connecting to the MCP server. If it is the biggest number, a faster model won't help much. Tools can run at the same time, so `Model` and `Tools` can add up to more than the agent's time.

### Reliability

**Find a failure.** Start with what the system itself calls a failure:

```kql
union AppRequests, AppDependencies, AppExceptions
| where TimeGenerated > ago(7d) and (Success == false or Type == "AppExceptions")
| summarize Times = count(), Example = take_any(OperationId) by AppRoleName, Name, ResultCode, OuterMessage
| order by Times desc
```

A short list, or none, doesn't mean that all went well. Next, look for refusals:

```kql
AppDependencies
| where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent" and Name startswith "execute_tool"
| extend Refused = tostring(parse_json(tostring(Properties["gen_ai.tool.call.result"])).refused)
| where isnotempty(Refused)
| summarize Times = count(), Example = take_any(OperationId) by Tool = tostring(Properties["gen_ai.tool.name"]), Refused
| order by Times desc
```

This reads the text of the result, so it finds nothing if `TRACE_CONTENT` is `false`. With the attribute from section 4 it always works:

```kql
AppRequests
| where TimeGenerated > ago(7d) and AppRoleName == "compliance-tools" and Name startswith "tools/call"
| summarize Times = count() by Name, Outcome = tostring(Properties["compliance.outcome"]), Why = tostring(Properties["compliance.refusal"])
| order by Times desc
```

**Break it on purpose.** This is the best exercise in this lab. Ask someone, or a script, to break one of these without telling you which. Then find it using only the logs, and time yourself:

- Take away the agent's role `Search Index Data Reader` on the search service.
- Stop the MCP server's container app.
- Set `TOOLS_URL` to a wrong address, and publish the agent again.

`make deploy` puts the role and the address back. Start the container app again yourself. Don't do this while evaluations run, because they use the same agent.

### Security

**Everything the agent touched in one conversation:**

```kql
let trace = "YOUR-TRACE-ID";
let person = toscalar(AppDependencies
    | where OperationId == trace and AppRoleName == "compliance-agent" and isnotempty(Properties["user.id"])
    | project tostring(Properties["user.id"])
    | take 1);
AppDependencies
| where OperationId == trace
| extend Tool = tostring(Properties["gen_ai.tool.name"]), Input = tostring(Properties["gen_ai.tool.call.arguments"]), Result = tostring(Properties["gen_ai.tool.call.result"])
| extend Touched = case(
    AppRoleName == "compliance-agent" and Name startswith "execute_tool", "Tool",
    AppRoleName == "compliance-agent" and Name startswith "chat", "Model",
    DependencyType startswith "Azure", "Data",
    DependencyType == "HTTP", "Address", "")
| where isnotempty(Touched)
| extend Documents = iff(Tool == "search_guides", strcat_array(extract_all(@'"document": "([^"]+)"', Result), ", "), "")
| project TimeGenerated, Person = person, Touched, What = case(Touched == "Tool", Tool, Touched == "Model", Name, Target), Input, Documents
| order by TimeGenerated asc
```

This is the question that an investigator asks first. Compare the result with the list of blind spots in section 4. The query shows what the agent used, but not what the search left out.

`user.id` is an ID from Entra, and never a name. Be careful with it: on the agent's own steps it is the person, but on Foundry's `responsesapi` steps it is the **agent**, because the agent calls the model as itself. Two identities are at work, and a good audit keeps them apart.

**Who received restricted text?**

```kql
AppDependencies
| where TimeGenerated > ago(7d) and Name == "execute_tool search_guides"
| where tostring(Properties["gen_ai.tool.call.result"]) matches regex @'"document": "lc-40[12]-'
| project TimeGenerated, OperationId, Person = tostring(Properties["user.id"])
| order by TimeGenerated desc
```

It looks for the name of the document, and not just for "LC-401". A shared guide mentions that control too, so a simple search for the text would accuse almost everyone. Always test a security query on normal use first.

### Cost

**What does a question cost?**

```kql
AppDependencies
| where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent" and Name startswith "chat"
| summarize
    In = sum(tolong(Properties["gen_ai.usage.input_tokens"])),
    Cached = sum(tolong(Properties["gen_ai.usage.cache_read.input_tokens"])),
    Out = sum(tolong(Properties["gen_ai.usage.output_tokens"])),
    Calls = count()
    by OperationId
| summarize Conversations = count(), AvgIn = round(avg(In)), AvgCached = round(avg(Cached)), AvgOut = round(avg(Out)), MaxIn = max(In), AvgCalls = round(avg(Calls), 1)
```

Cached tokens are text that the model saw a moment ago. They cost less. Multiply the numbers by the [prices of your model](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/). A better number still is the cost of a question that was answered well, for which you need the scores of lab 4.

### Privacy

The traces hold questions, answers and passages. [Lab 3](03-traces.md#who-can-read-the-traces) lists your choices. Try the strictest one: set `TRACE_CONTENT=false` in `.env`, run `make deploy`, ask two questions, and see which queries of this section still work. That is the choice between privacy and evidence.

## 6. Run it in CI/CD

A test asks "is the answer right?" Telemetry adds "and what did it take?" Teams use it in three ways:

1. **Test that the telemetry works.** A trace that breaks is noticed only when you need it. `tests/test_traces.py` checks that every step arrives, and that no token is in there.
2. **Set a budget.** After the evaluations, fail the build if the p95 or the tokens rise by more than, for example, 20%.
3. **Compare versions.** Each step carries the agent's version. [More queries](#more-on-versions) has the query.

This project has no pipeline, because the tests need a person's sign-in. You run the tests, the evaluations and this query by hand after `make deploy`.

## 7. Run it continuously

After a release, nobody looks at queries all day. Three things take over.

### A dashboard

One page that answers "is it fine?" in ten seconds. In Azure it is called a **workbook**. Put the most important numbers at the top, and link each to the query that explains it:

| Row | Shows |
| --- | --- |
| 1. Is it fine? | Questions, questions without an answer, p95, tokens |
| 2. Where is the problem? | Time by step, refusals by tool |
| 3. Who and what? | Tools by person, restricted documents, new addresses |

### Alerts

An alert is a query that runs on a schedule, and tells someone when it finds something. Start with few:

| Alert | What it may mean | First thing to look at |
| --- | --- | --- |
| p95 above your SLO for 30 minutes | A slow model, or many cold starts | Where does the time go? |
| A question without an answer | A broken sign-in, or a crash | [Got no further than the door](#more-on-reliability) |
| One person refused 5 times in 10 minutes | Someone tries to get around the approval | Everything it touched |
| Tokens three times higher than usual | A loop, or misuse | [Does it go in circles?](#behavior) |
| No records at all while people use it | The telemetry is broken | [Is a trace complete?](#more-on-reliability) |
| Something else than the MCP server wrote to the compliance table | A forged approval | Azure Storage's own log |

The last one needs a record that our programs don't write: the **resource log** of Azure Storage, which says which identity wrote to the table. Your own scripts write there too, so `make test` and `make reset` set off this alert. Don't make an exception for yourself. That would hide the one risk it is for.

This is the query for the third alert. It uses the attributes from section 4:

```kql
AppRequests
| where TimeGenerated > ago(10m) and tostring(Properties["compliance.outcome"]) == "refused"
| summarize Refusals = count(), Example = take_any(OperationId) by Person = tostring(Properties["user.id"])
| where Refusals >= 5
```

The dashboard, the alerts and the storage log go in a Bicep file that this lab doesn't have yet.

### An incident review

When something happens, write one page: what happened, how you noticed, how long it took, which query found the cause, and what you couldn't see. The last answer is your next improvement. Try it with one of the failures from "Break it on purpose".

## If something goes wrong

| What you see | What to do |
| --- | --- |
| No rows | Wait 5 minutes, and check the time range above the query. |
| Your own program ran, but its spans aren't in Azure | Set `OTEL_TRACES_SAMPLER=always_on`, and check that you have the role Monitoring Metrics Publisher. |
| No rows for a query on tool results | `TRACE_CONTENT` is `false`, so the text isn't there. |
| An empty `Outcome` | The call is older than the change in section 4, or you didn't run `make deploy` after it. |
| Numbers that are twice too high | You added up two programs. Filter on one `AppRoleName`. |

## More queries

You don't need these to finish the lab. Pick one when you have the question.

### More on performance

**What takes long when it starts?**

```kql
AppRequests
| where TimeGenerated > ago(7d) and AppRoleName == "agentsv2"
| summarize
    Infrastructure = round(avg(todouble(Properties["hosted_agent.latency.infra_setup_ms"]))),
    ContainerReady = round(avg(todouble(Properties["hosted_agent.latency.container_readiness_ms"]))),
    ContainerAnswers = round(avg(todouble(Properties["hosted_agent.latency.container_response_ms"])))
    by Start = tostring(Properties["hosted_agent.latency.start_type"])
```

**Which step is slow?** Leave out `subscriptions/listen`. It is a connection that stays open while the agent works, not work that takes time.

```kql
AppDependencies
| where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent"
| where Name startswith "chat" or Name startswith "execute_tool"
| summarize Calls = count(), p50 = round(percentile(DurationMs, 50)), p95 = round(percentile(DurationMs, 95)) by Name
| order by p95 desc
```

For a chat in which the answer appears word by word, people also measure the **time to first token**: how long until the first word shows. Our client waits for the whole answer, so here the total is what counts.

### More on reliability

**Find a question that got no further than the door.** Make one: this sends a question without your tokens, which the agent must refuse.

```
set -a; source .env; set +a
PYTHONPATH=src/client .venv/bin/python -c 'from chat import Conversation; c = Conversation(); print(c.trace_id); print(c._agent.responses.create(input="hello", extra_headers={"traceparent": f"00-{c.trace_id}-0000000000000001-01"}).error.message)'
```

It prints a trace ID and "Sign in first". The person got no answer, but the platform's own step says `Success = true`. The hosting package did record an exception, so the first query under [Reliability](#reliability) finds it, if you wait a few minutes. The next query doesn't depend on anyone recording an error. It finds each question that the agent never started working on:

```kql
let answered = AppDependencies
    | where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent" and Name startswith "invoke_agent"
    | project Question = ParentId;
AppRequests
| where TimeGenerated > ago(7d) and AppRoleName == "agentsv2"
| join kind=leftanti answered on $left.Id == $right.Question
| project TimeGenerated, OperationId, Success, Milliseconds = round(DurationMs)
| order by TimeGenerated desc
```

A question from the last few minutes can show up here too, because its steps haven't arrived yet.

**Is a trace complete?** If the agent called a tool, the MCP server must have a step in the same trace. If it doesn't, the call never arrived, or the trace ID got lost:

```kql
let sent = AppDependencies
    | where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent" and Name startswith "tools/call"
    | summarize Sent = count() by OperationId;
let arrived = AppRequests
    | where TimeGenerated > ago(7d) and AppRoleName == "compliance-tools" and Name startswith "tools/call"
    | summarize Arrived = count() by OperationId;
sent
| join kind=leftouter arrived on OperationId
| project OperationId, Sent, Arrived = coalesce(Arrived, 0)
| summarize Conversations = count(), Broken = countif(Sent != Arrived)
```

### More on security

**Who used which tool?**

```kql
AppDependencies
| where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent" and Name startswith "execute_tool"
| extend Service = tostring(parse_json(tostring(Properties["gen_ai.tool.call.arguments"])).service)
| summarize Calls = count(), Last = max(TimeGenerated) by Person = tostring(Properties["user.id"]), Tool = tostring(Properties["gen_ai.tool.name"]), Service
| order by Calls desc
```

**Did it contact a new address?** This compares the last day with the 13 days before. On a new system, every address is new:

```kql
let known = AppDependencies
    | where TimeGenerated between (ago(14d) .. ago(1d)) and DependencyType == "HTTP"
    | distinct AppRoleName, Target;
AppDependencies
| where TimeGenerated > ago(1d) and DependencyType == "HTTP"
| summarize First = min(TimeGenerated), Calls = count() by AppRoleName, Target
| join kind=leftanti known on AppRoleName, Target
```

**Did the content filter find something?** Foundry checks each model call, and records what it saw:

```kql
AppDependencies
| where TimeGenerated > ago(7d) and AppRoleName == "responsesapi"
| mv-expand Check = parse_json(tostring(Properties["microsoft.foundry.content_filter.results"]))
| extend Found = Check.content_filter_results
| mv-expand Kind = bag_keys(Found) to typeof(string)
| summarize Checks = count(), Detected = countif(tobool(Found[Kind].detected)), Errors = countif(isnotnull(Found[Kind].details.error)) by Kind, Where = tostring(Check.source_type)
| order by Detected desc
```

Look at `Errors` too. A check that couldn't run also detects nothing.

### Behavior

**Does it go in circles?** The same tool with the same input, more than once in one conversation:

```kql
AppDependencies
| where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent" and Name startswith "execute_tool"
| summarize Times = count() by OperationId, Tool = tostring(Properties["gen_ai.tool.name"]), Input = tostring(Properties["gen_ai.tool.call.arguments"])
| where Times > 1
| order by Times desc
```

**Which path does it take?** Most agents have a few usual paths. A new one is worth a look:

```kql
AppDependencies
| where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent" and Name startswith "execute_tool"
| order by OperationId asc, TimeGenerated asc
| summarize Path = strcat_array(make_list(tostring(Properties["gen_ai.tool.name"])), " > ") by OperationId
| summarize Conversations = count() by Path
| order by Conversations desc
```

### Metrics

Everything so far reads spans. Agent Framework also records **metrics**: numbers that are already added up, each minute. They take little space however busy the agent is, they stay complete when traces are sampled, and an alert on them is quick. They can't tell you which conversation was slow. So use metrics to notice a problem, and traces to explain it.

```kql
AppMetrics
| where TimeGenerated > ago(7d) and AppRoleName == "compliance-agent"
| where Name startswith "gen_ai" or Name startswith "agent_framework"
| extend Detail = coalesce(tostring(Properties["gen_ai.token.type"]), tostring(Properties["gen_ai.tool.name"]))
| summarize Count = sum(ItemCount), Average = round(sum(Sum) / sum(ItemCount), 2), Highest = round(max(Max), 2) by Name, Detail
| order by Name asc
```

Durations are in seconds here, not in milliseconds. Compare the number of calls with the number of `chat` spans. They should be close.

### More on versions

Each step carries the agent's version, so you can put two next to each other:

```kql
AppDependencies
| where TimeGenerated > ago(30d) and AppRoleName == "compliance-agent" and Name startswith "invoke_agent"
| summarize Questions = count(), p50 = round(percentile(DurationMs, 50)), AvgIn = round(avg(todouble(Properties["gen_ai.usage.input_tokens"]))), AvgOut = round(avg(todouble(Properties["gen_ai.usage.output_tokens"])))
    by Version = tostring(Properties["gen_ai.agent.version"])
| order by Version asc
```

Compare only the same questions, or you measure the questions and not the version. An evaluation run is ideal for that.

### More on stored text

**How much personal and restricted text do you store?**

```kql
AppGenAIContent
| where TimeGenerated > ago(7d)
| summarize Rows = count(), WithQuestion = countif(isnotempty(InputMessages)), WithToolResult = countif(isnotempty(ToolCallResult)), Oldest = min(TimeGenerated)
```

## Send traces to Azure yourself

An agent that runs outside Foundry needs its own exporter to Application Insights. In `first_trace.py`, that takes other setup lines in place of `configure_otel_providers`:

```python
from agent_framework.observability import enable_instrumentation
from azure.identity import AzureCliCredential as SignIn
from azure.monitor.opentelemetry import configure_azure_monitor

configure_azure_monitor(connection_string=os.environ["INSIGHTS_CONNECTION"], credential=SignIn())
enable_instrumentation(enable_sensitive_data=True)
```

`configure_azure_monitor` makes the provider and the exporter, and `enable_instrumentation` is where you choose about the text. `FoundryChatClient` has a shortcut with the same name that looks up the address for you, but it works only for a connection with a key, and this project has none.

The address isn't a secret, because writing also needs a role. You don't have that role: here only the agent, the Foundry project and the MCP server may write traces. To try it, give it to yourself, and wait up to 10 minutes. You need to be an owner of the resource group for this:

```
set -a; source .env; set +a
az role assignment create --assignee-object-id "$USER_ID" --assignee-principal-type User --role "Monitoring Metrics Publisher" --scope "$INSIGHTS_ID"
export INSIGHTS_CONNECTION=$(az resource show --ids "$INSIGHTS_ID" --query properties.ConnectionString --output tsv)
export OTEL_SERVICE_NAME=first-trace
export OTEL_TRACES_SAMPLER=always_on
observability/.venv/bin/python observability/first_trace.py
```

**Don't leave out the last setting.** Azure's package keeps only about 5 traces a second unless you say otherwise. In a short program like this one, a small first step can use that up, and then the whole trace of the agent is dropped. Nothing warns you.

After 5 minutes, look for `AppRoleName == "first-trace"` in `AppDependencies`. Then take the role away again, so that nobody can write false traces as you:

```
az role assignment delete --assignee-object-id "$USER_ID" --role "Monitoring Metrics Publisher" --scope "$INSIGHTS_ID"
```

To send traces to another tool, such as Grafana or Datadog, use `configure_otel_providers()` and set the standard variable `OTEL_EXPORTER_OTLP_ENDPOINT` to its address. The agent's code stays the same. That is the point of a standard.
