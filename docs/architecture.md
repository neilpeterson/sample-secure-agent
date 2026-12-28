# How it works

This page describes what is built today, which is stage 1.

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

To give another person the restricted guides, give them the role Storage Blob Data Reader on the `restricted` container. Whoever runs `make deploy` can always read them, because that person uploads the files.

The model has no part in this. It can't see your token, and your token isn't written to the traces.

## Where things are stored

| What | Where |
| --- | --- |
| Guides | Azure Storage, with a searchable copy in Azure AI Search |
| Chat history | Foundry, which gives the agent the earlier messages of a conversation |
| Traces | Application Insights, kept for 30 days |
| Your settings | `.env` on your machine |

## Identities

There are no API keys. Each part signs in with Entra and has only the access it needs.

| Identity | What it may do |
| --- | --- |
| The engineer | Use the agent |
| The agent | Search the knowledge base, use the models and write traces |
| The search service | Read the documents and use the embedding model |
| The Foundry project | Pull the agent's image and write traces |
| You | Deploy, load documents, publish the agent and read traces |
