# Register the app

The MCP server can request and apply changes in your name. So before it does anything, it must know for certain who is calling. This guide sets that up in Entra, Microsoft's sign-in service, and explains why each step is there. It takes about 10 minutes, and you do it once.

You do it by hand in the browser, because some organizations block the command line from changing Entra.

## The idea

When you sign in, Entra can give your computer a **token**. A token is a short text that says who you are, which service it is for and when it ends. Entra signs it, so any change to it shows.

Each token is made for one service. Your chat uses three: one for Foundry, one for the search and one for the MCP server. Entra already knows the first two, because they are Microsoft services. Registering the app tells it about ours.

```mermaid
sequenceDiagram
    participant You as Chat on your Mac
    participant Entra
    participant Agent
    participant Server as MCP server
    You->>Entra: A token for the MCP server, please
    Entra-->>You: Signed token: who, for what, which roles
    You->>Agent: Question, with the token in a header
    Agent->>Server: Tool call, with the same token
    Server->>Server: Checks the token, reads your ID from it
    Server-->>Agent: Result
```

The model never sees the token, and no tool asks who you are. So nothing that anyone types in the chat can change who the server thinks is calling.

## The steps

Open the [Entra admin center](https://entra.microsoft.com), then **Entra ID > App registrations**.

### 1. Register it

Select **New registration**. Name it `compliance-tools`, choose accounts in this organization only (**single tenant**), leave the redirect address empty, and register it. Any other name works too, because the code uses only the ID. Some organizations ask for more here, such as the ID of an internal service that the app belongs to.

Then copy the **Application (client) ID** from the overview page. The **Object ID** next to it looks the same, but is something else.

**What it does:** gives the server an identity of its own in your organization. The client ID isn't a secret. It is a name, not a password.

**Why it matters:** the server refuses tokens from any other organization. Nobody is sent back to this app after signing in, so there is no redirect address that an attacker could misuse.

### 2. Give it an address

Open **Expose an API**. Next to **Application ID URI**, select **Add**, and keep the suggestion, which is `api://` and your client ID.

**What it does:** this is the address that the Azure CLI uses when it asks Entra for a token. Entra writes it, or the client ID, in the token as the **audience**: the service that the token is for.

**Why it matters:** the server refuses a token with another audience. Without that check, anyone who got hold of your search token could use it to apply changes. The same check works the other way: the server can't use your token to search the restricted guides.

### 3. Add a scope

On the same page, select **Add a scope**. Name it `use_tools`, let admins and users consent, fill in any name and description for admins, and leave it enabled.

**What it does:** a scope says what a program may do on behalf of the person who is signed in.

**Why it matters:** only a token that belongs to a signed-in person has a scope. A program that signs in as itself doesn't get one, so the server refuses it. There is always a person behind a request.

### 4. Allow the Azure CLI

On the same page, select **Add a client application**. Enter the ID below, **tick the scope**, and save. It is the ID of the Azure CLI, the same in every organization.

```
04b07795-8ddb-461a-bbee-02f9e1bf7b46
```

**What it does:** normally Entra asks a person for consent before a program may act for them. Here you approve one program in advance, for one scope.

**Why it matters:** this decides which programs can get a token without a question. Keep the list short. It also has a price: any program on your computer that can use your Azure CLI sign-in can now get this token too.

### 5. Create two roles

Open **App roles** and create two. Both are for **Users/Groups**. The values must match exactly, capitals included.

| Display name | Value | Who should have it |
| --- | --- | --- |
| Use the tools | `Tools.Use` | Engineers |
| Approve requests | `Requests.Approve` | The security team |

**What it does:** a role says what a person may do. Compare that with a scope, which is about the program.

**Why it matters:** using the tools and approving changes are separate rights, so that asking and deciding can be separate people.

### 6. Give yourself the roles

Open **Entra ID > Enterprise apps > compliance-tools > Users and groups**, and select **Add user/group**. Choose yourself with the first role. Do it again for the second.

**What it does:** Entra puts your roles in your token. The app registration describes the app. The enterprise app is where your organization decides who may do what with it.

**Why it matters:** Entra may give a token to anyone in your organization, but without `Tools.Use` in it, the server refuses. The list of who may do what is in Entra, where an administrator can see and change it, and not in our code.

You get both roles because this project has one account. The server still refuses to let you approve your own request.

### 7. Tell the project

Add the client ID to `.env`:

```
TOOLS_APP_ID=your-client-id
```

There was no password, key or certificate to make, so there is no secret that could leak.

## Look inside your token

Sign in again first, because an old token keeps its old roles.

```
az login
set -a; source .env; set +a
```

This shows the parts that the server looks at, without the token itself. The output has your name and IDs, so don't post it anywhere.

```
az account get-access-token --scope "api://$TOOLS_APP_ID/.default" --query accessToken --output tsv | .venv/bin/python -c 'import jwt, sys; token = jwt.decode(sys.stdin.read().strip(), options={"verify_signature": False}); [print(name, token[name], sep=": ") for name in ("aud", "iss", "oid", "name", "scp", "roles", "exp") if name in token]'
```

| Part | What it says | Set in step | What the server does with it |
| --- | --- | --- | --- |
| `aud` | Which service it is for | 2 | Refuses anything but its own ID |
| `iss` | Which organization's Entra made it | 1 | Refuses every other organization |
| `oid` | Your permanent ID | | Matches requests and approvals on it |
| `name` | Your name | | Shows it to the approver, and decides nothing with it |
| `scp` | What the program may do for you | 3 and 4 | Refuses a token without `use_tools` |
| `roles` | What you may do | 5 and 6 | Checks it for the tools, and for approving |
| `exp` | When it ends | | Refuses it after that |

This command only reads the token. The server also checks the signature, with Entra's public keys. That check is what makes the rest worth believing. It is all in `src/mcp_server/auth.py`.

## See it refuse

Do this after `make deploy`. First, call the server with your search token. It is real and it is yours, but it was made for another service. This should print `401`:

```
printf 'Authorization: Bearer %s' "$(az account get-access-token --scope https://search.azure.com/.default --query accessToken --output tsv)" | curl --silent --output /dev/null --write-out "%{http_code}\n" --header @- "$TOOLS_URL/requests"
```

Now use the token that was made for the server. This should print `200`:

```
printf 'Authorization: Bearer %s' "$(az account get-access-token --scope "api://$TOOLS_APP_ID/.default" --query accessToken --output tsv)" | curl --silent --output /dev/null --write-out "%{http_code}\n" --header @- "$TOOLS_URL/requests"
```

If you remove your `Requests.Approve` role and sign in again, the second command should print `403`: the server knows who you are, but you may not do this. It can take a while before Entra leaves the role out.

## What this doesn't protect against

- **A stolen token.** Whoever has it can act as you until it ends, usually after an hour or a little more. That is why tokens never go into the model's input, the traces or the logs.
- **Someone who takes over the agent's container.** Your token passes through it, with all your roles in it. A stricter design has the agent exchange your token for one with fewer rights, which Entra calls the on-behalf-of flow. It needs more setup, so this project leaves it out.
- **A person who is fooled.** The server knows that you asked. It can't know whether you were tricked into asking. The approval by a second person is there for that.

## If something goes wrong

| What you see | What it means | What to do |
| --- | --- | --- |
| `AADSTS500011` | Entra doesn't know the address | Check the client ID in `.env`, and step 2 |
| `AADSTS65001` | The Azure CLI isn't approved | Repeat step 4, and check that the scope is ticked. Then wait a few minutes |
| "You don't have the role" | The role isn't in your token | Repeat steps 5 and 6, then run `az login` again |
| Your organization refuses a step | It has its own rules for apps | Ask an administrator. Lab 2 can't work without the registration |

Next, go back to [Findings, requests and approvals](../lab-guides/02-findings-and-requests.md).
