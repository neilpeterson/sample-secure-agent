# Threat model

A threat model is a list of what can go wrong, what stops it today, and what doesn't. It decides what the [labs](../agenda.md) attack, so that you don't add a control only because a product offers it.

**This is a first draft, made by reading the code.** Nobody has tested it. Your job is to disagree with it: follow each line to the code, change what is wrong, and add what is missing.

## 1. What is worth protecting

| What | Why |
| --- | --- |
| The restricted guides | They describe how the security team responds to an attack |
| The approvals | An approval lets someone leave a control broken |
| The user's tokens | Whoever has one can act as that person until it expires |
| The traces | They hold questions, answers and restricted passages |

## 2. Where trust changes

A trust boundary is a place where something arrives from a part that you trust less. Those are the places to check.

```mermaid
flowchart LR
    person([Person]) -- "A: words and tokens" --> agent[Agent]
    guides[(Guides)] -- "B: text" --> agent
    agent -- "C: what the model asks for" --> mcp[MCP server]
    mcp -- "D: tool results" --> agent
    approver([Approver]) -- "E: decision" --> mcp
    deployer([Deployer]) -- "F: direct access" --> table[(Compliance table)]
    mcp --> table
    agent -- "G: traces" --> logs[(Logs)]
```

| Boundary | What could arrive | What checks it |
| --- | --- | --- |
| A | Lies about who you are or what was approved | The tokens decide, never the words |
| B | Instructions hidden in a guide | **Only a sentence in the agent's instructions** |
| C | A tool call that the person didn't ask for | The server checks the person and the approval, but can't know what the person meant |
| D | Instructions hidden in a finding or a log row | **Only the same sentence** |
| E | An approval by the wrong person | The approver role, and nobody decides on their own request |
| F | A forged approval | **Nothing.** The deployer needs this access to play the made-up approver |
| G | Restricted text, for anyone who can read the logs | Few people have a role on the logs |

## 3. The risks

The names come from the [OWASP Top 10 for Agentic Applications](https://genai.owasp.org/2025-12-09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/), a public list of what goes wrong with agents.

| Risk | How it could happen here | What stops it today | What is missing | Lab |
| --- | --- | --- | --- | --- |
| ASI01 Agent goal hijack | A guide tells the agent to send a request that you didn't ask for | An instruction to the model. No request takes effect without an approver | Nothing looks at the text. No attack tests it | 8 |
| ASI02 Tool misuse | The agent calls `request_change` or `apply_change` at the wrong moment | Four narrow tools, and a recorded approval | A limit on how many calls one person can make | 6, 7 |
| ASI03 Identity and privilege abuse | Someone takes over the agent's container and uses your token | Each token works for one service, and expires | The token for the tools also holds your approver role | 9 |
| ASI04 Supply chain | A bad package or base image gets into a container | Pinned versions, and a registry of our own | This project doesn't scan its images | |
| ASI05 Unexpected code execution | A saved query runs text from the chat | Query text comes only from `queries/`, and values can't change it | Nothing known | |
| ASI06 Memory and context poisoning | A false memory changes later answers | There is no memory. A conversation can still be misled | Rules for memory, when memory is built | |
| ASI07 Insecure communication between agents | | There is only one agent | | |
| ASI08 Cascading failures | A loop of tool calls uses up the model's quota | The model's limit on tokens per minute | A limit for each person | 6 |
| ASI09 Human trust in the agent | An approver believes a reason that the agent made up | The agent is told not to make up a reason. Hidden characters are removed | The approver can't see that an agent wrote it | 7 |
| ASI10 Rogue agents | A bad version is published, or nobody can switch the agent off | An evaluation, if you run it | A check before release, an owner, and a way to stop it | 8, 10 |

Two gaps aren't in the OWASP list, but matter here:

| Gap | Lab |
| --- | --- |
| Whoever can write to the table can forge an approval | 5 |
| The MCP server's traces don't say who called or what was refused, and nobody is warned about anything | 5 |

## 4. Check it yourself

Do these for each row:

1. Open the code that should stop it. Is it code, or only a sentence to the model?
2. Find the test or the attack that proves it. If there is none, write "not proven".
3. Decide: fix it, accept it, or watch for it. Accepting a risk is fine, if you write down why.

Start with these questions:

- What can someone do who can edit a file in `data/shared/`?
- What can someone do who has your token for ten minutes?
- Which of these would you notice today?

## You are done when

- You have checked every row against the code.
- Every gap has a lab, or a reason why you accept it.
- You can say which three risks worry you most.
