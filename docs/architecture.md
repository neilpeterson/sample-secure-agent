# How it works

This page describes what is built today, which is stages 1, 2, 4 and 5.

```mermaid
flowchart LR
    person([Engineer]) --> client[Command-line client]
    client -- question and user token --> agent[Agent<br/>hosted in Foundry]
    agent -- conversation --> model[Chat model]
    agent -- search and user token --> iq[Foundry IQ<br/>knowledge base]
    iq --> shared[(Shared guides)]
    iq --> restricted[(Restricted guides)]
    agent -- tool call and user token --> mcp[MCP server<br/>on Container Apps]
    mcp --> table[(Findings, requests<br/>and approvals)]
    mcp -- saved queries --> logs[(Service logs)]
    approver([Approver]) --> decide[Approve command]
    decide -- decision and user token --> mcp
    agent -. traces .-> insights[Application Insights]
    mcp -. traces .-> insights
```

## What happens when you ask a question

1. The client gets three tokens from your Azure CLI sign-in. One lets you call the agent. One says who you are when documents are searched. The last one says who you are to the compliance tools. Each works in one place only.
2. Foundry checks that you may use the agent, and passes your question to its container.
3. `identity.py` takes your tokens from the request. Without them, the request stops here.
4. The model reads your question and asks for a search. It chooses the search words, and nothing else.
5. `knowledge.py` runs the search with the agent's own identity, and adds your token.
6. Foundry IQ leaves out every restricted document that you may not read.
7. The model writes an answer from the documents that are left.

## What happens when you ask for a change

1. The model chooses a tool, and fills in the service, the control, the kind of change and the reason. No tool has a field for who you are.
2. `compliance_tools.py` sends the call to the MCP server, with your token.
3. The server's `auth.py` checks the token, as [Register the app](2a-register-the-app.md) explains: Entra signed it, it is for this server and still valid, and you have the role `Tools.Use`. Your ID comes from the token.
4. `store.py` saves the request under your ID, as pending.
5. An approver runs `make approve`, which calls the server directly. The server checks the role `Requests.Approve`, and refuses if the request is the approver's own.
6. When you ask to apply the change, `store.py` looks for an approved request with your ID and the same service, control and change. It updates the request and the finding together, so an approval works once.

The chat never counts as an approval, because no code looks at it. The model can ask for `apply_change` as often as it likes.

Two limits are worth knowing. Whoever can write to the table can forge an approval, and the deployer can, to play the made-up approver. And the token that the agent passes on also holds your approver role, if you have one. The model can't reach the approval address, but someone who took over the agent's container could use it to decide on other people's requests.

The findings of LC-401 and LC-402 aren't in the tools at all, because every engineer can use those.

## Who can read what

Every document belongs to one of two storage containers.

| Container | Who can find its documents |
| --- | --- |
| `shared` | Everyone who can use the agent |
| `restricted` | People with a role on the container that lets them read it |

To give another person the restricted guides, give them the role Storage Blob Data Reader on the `restricted` container. Whoever runs `make deploy` gets the role Storage Blob Data Contributor there, because that person uploads the files.

You have one account and play both people. `src/client/switch.py` takes that role away to make you an engineer, and gives it back to make you the security team. The restricted guides follow the role, so the agent needs no list of who is on which team.

The model has no part in this. It can't see your tokens, and they aren't written to the traces. The passages are, so whoever can read the logs can read restricted text there. [Read a trace](4-read-a-trace.md) explains the choices.

The client also makes up a trace ID for each conversation and sends it along. Every step is recorded under that ID, and [Read a trace](4-read-a-trace.md) shows how to follow it.

## What happens when you evaluate

1. `evals/run.py` asks every question through the same client code as the chat, first as the security team and then as an engineer.
2. It saves each answer on your machine, with the tools that were used, the passages that were found and the tokens that were spent.
3. `checks.py` decides what plain code can decide, such as whether the engineer got anything from a restricted guide.
4. `judge.py` sends the recorded answers to an evaluation in Foundry, where a model scores the rest. It never sends a user token.
5. `report.py` compares the scores with the limits and with the version before.

## Where things are stored

| What | Where |
| --- | --- |
| Guides | Azure Storage, with a searchable copy in Azure AI Search |
| Chat history | Foundry, which gives the agent the earlier messages of a conversation |
| Findings, requests, approvals and changes | One table in Azure Storage |
| Made-up logs of the services | A Log Analytics workspace of their own, so that the MCP server can't read the traces |
| Traces | Application Insights, kept for 30 days |
| Evaluation results | `evals/results/` on your machine, and the Foundry project |
| Your settings | `.env` on your machine |

## Identities

There are no API keys. Each part signs in with Entra and has only the access it needs.

| Identity | What it may do |
| --- | --- |
| The agent | Search the knowledge base, use the models and write traces |
| The MCP server | Read and write the compliance table, read the service logs, pull its image and write traces. It can't read guides or traces |
| The search service | Read the documents and use the embedding model |
| The Foundry project | Pull the agent's image and write traces |
| You | Deploy, load documents, publish the agent, use it, run evaluations, load findings and read traces. Read the restricted guides only while you play the security team |
