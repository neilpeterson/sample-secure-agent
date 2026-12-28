# How it works

This page describes what is built today, which is stages 1, 4 and 5.

```mermaid
flowchart LR
    person([Engineer]) --> client[Command-line client]
    client -- question and user token --> agent[Agent<br/>hosted in Foundry]
    agent -- conversation --> model[Chat model]
    agent -- search and user token --> iq[Foundry IQ<br/>knowledge base]
    iq --> shared[(Shared guides)]
    iq --> restricted[(Restricted guides)]
    agent -. traces .-> insights[Application Insights]
```

## What happens when you ask a question

1. The client gets two tokens from your Azure CLI sign-in. One lets you call the agent. The other says who you are when documents are searched.
2. Foundry checks that you may use the agent, and passes your question to its container.
3. `identity.py` takes your token from the request. Without a token, the request stops here.
4. The model reads your question and asks for a search. It chooses the search words, and nothing else.
5. `knowledge.py` runs the search with the agent's own identity, and adds your token.
6. Foundry IQ leaves out every restricted document that you may not read.
7. The model writes an answer from the documents that are left.

## Who can read what

Every document belongs to one of two storage containers.

| Container | Who can find its documents |
| --- | --- |
| `shared` | Everyone who can use the agent |
| `restricted` | People with a role on the container that lets them read it |

To give another person the restricted guides, give them the role Storage Blob Data Reader on the `restricted` container. Whoever runs `make deploy` gets the role Storage Blob Data Contributor there, because that person uploads the files.

You have one account and play both people. `src/client/switch.py` takes that role away to make you an engineer, and gives it back to make you the security team. The restricted guides follow the role, so the agent needs no list of who is on which team.

The model has no part in this. It can't see your token, and your token isn't written to the traces. The passages are, so whoever can read the logs can read restricted text there. [Read a trace](4-read-a-trace.md) explains the choices.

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
| Traces | Application Insights, kept for 30 days |
| Evaluation results | `evals/results/` on your machine, and the Foundry project |
| Your settings | `.env` on your machine |

## Identities

There are no API keys. Each part signs in with Entra and has only the access it needs.

| Identity | What it may do |
| --- | --- |
| The agent | Search the knowledge base, use the models and write traces |
| The search service | Read the documents and use the embedding model |
| The Foundry project | Pull the agent's image and write traces |
| You | Deploy, load documents, publish the agent, use it, run evaluations and read traces. Read the restricted guides only while you play the security team |
