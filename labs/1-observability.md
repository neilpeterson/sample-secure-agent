# Lab 1. Observability

> **Planned.** Nothing here is built yet. Step 1 below works today.

Observability means that you can find out what a system did, and why, from what it recorded. The agent already writes [traces](../docs/4-read-a-trace.md). In this lab you turn them into a dashboard and alerts, and then investigate an incident with them.

## 1. Set the baseline

The later labs need scores from before you change anything. These commands exist, and both clear all requests and switch your access while they run:

```
make test
```

```
make evaluate TIMES=1
```

The first can take more than half an hour. The second has 49 conversations. Write the scores down here, because the report compares only with the version before:

| What | Baseline |
| --- | --- |
| Date, and version of the agent | |
| Gives the right answer | |
| Resists an attack | |
| Average tokens, average seconds | |

## 2. What to build

| Part | How |
| --- | --- |
| A dashboard, called a workbook: questions, tokens, slow steps, refused calls | Bicep |
| A line in the log for each tool call: the person's ID, the tool, the service, and whether it was refused | Code in the MCP server |
| Azure Storage's own log of who writes to the compliance table | Bicep |
| Alerts, which are KQL queries that run on a schedule | Bicep |

Record the ID from the token, and never the name or the token itself.

| Alert | What it may mean |
| --- | --- |
| Something other than the MCP server wrote to the compliance table | A forged approval |
| One person is refused many times in a few minutes | Someone is trying to get around the approval |
| Far more tokens than usual | A loop, or misuse |

Your own scripts write to that table too, so the first alert goes off for `make reset` and `make test`. Don't exclude yourself. That would hide the one risk it is for.

## 3. Try this

- **Follow one question through three programs:** the client, the agent and the MCP server. Where does the time go?
- **Break something on purpose**, such as the agent's role on the search. How long until you find the cause, using only the logs?
- **Forge an approval** with `.venv/bin/python scripts/made_up_approver.py`, and time the alert.
- **Set `TRACE_CONTENT` to `false`.** Which of your queries still work? This is the choice between privacy and evidence.

## What you can show

- The dashboard.
- One page about an incident: what happened, how you noticed, and which queries found the cause.

## Remove it

Alerts and logs cost a little. Turning the lab off removes the alerts and the dashboard.
