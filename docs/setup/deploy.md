# Deploy

`make deploy` creates everything in Azure. This page says what you need, what the command does, and why. The work itself is in `scripts/deploy.ps1`, which is short enough to read next to this page.

## Before you start

You need:

- An Azure subscription where you are Owner
- The [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli-macos) and [PowerShell 7](https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-macos)
- Python 3.11 or later. The one that comes with macOS is older, so install one with `brew install python@3.13` or from [python.org](https://www.python.org/downloads/macos/)
- An app registration, so that the compliance tools know who you are. Make it first, with [Register the app](register-the-app.md)

You don't need Docker, because Azure builds the containers.

## Run it

1. Sign in. The result shows your tenant, which is your organization's directory of people, and your subscription. Check that both are the right ones.

   ```
   az login
   ```

2. Create your settings file. Open it and fill in `TOOLS_APP_ID`, the client ID of your app registration. The other values work as they are, unless you want another region or name.

   ```
   cp -n .env.example .env
   ```

3. Check that everything is ready. In Azure, this creates an empty resource group and nothing else.

   ```
   pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly
   ```

4. Deploy. The first time, creating the Azure resources alone takes about 10 minutes. The search service and the MCP server cost money from here on.

   ```
   make deploy
   ```

You can run it again at any time. It updates what is there, and clears all requests and approvals. Run it after every change to the agent.

## What it does

| Step | Why |
| --- | --- |
| 1. Installs the Python packages in `.venv` | The scripts, the client and the tests share them |
| 2. Checks your sign-in, your two app roles, the models and the quota | A missing one would stop the deployment halfway |
| 3. Creates the resource group, with a tag | The tag tells `make destroy` that this project made it |
| 4. Asks Azure whether it accepts the deployment | This finds policies that would block it, before anything is made |
| 5. Creates the Azure resources from `infra/main.bicep`, and saves their addresses in `.env` | Foundry and its models, search, storage, the container registry, the logs, and who may use what |
| 6. Gives you access to the restricted guides | You start as the security team. [Lab 1](../lab-guides/01-ask-the-agent.md) takes it away again to show the difference |
| 7. Uploads the guides, and builds the knowledge base | This is what the agent searches |
| 8. Builds the two containers, and starts the MCP server | It holds the compliance tools. Its address is public, but it refuses every call without a valid token |
| 9. Publishes the agent to Foundry | Foundry gives the agent an identity of its own |
| 10. Gives that identity two roles: search the guides, and write traces | This comes late because the identity doesn't exist before step 9 |
| 11. Checks whether Foundry may call the MCP server | Some organizations limit where Foundry can connect |
| 12. Loads the made-up findings and logs | The agent needs something to find |

## If something goes wrong

| What you see | What to do |
| --- | --- |
| A Python package can't be found | Your company may have its own package feed, and the package is missing there. The error names it |
| A model "isn't offered", or needs more quota | Choose another model, version or region in `.env`, or lower its `CAPACITY` |
| Azure refuses access, right after a deployment | New access can take 10 minutes to work. The scripts try again by themselves |
| It waits a long time at the logs | Azure can need up to 30 minutes before it accepts log rows the first time. Let it run |

## More than one tenant

Each tenant gets its own settings file. Add `TENANT=lab` to a `make` command, and it uses `.env.lab` instead of `.env`. Any name works, and Git ignores all of these files.

1. Sign in to the other tenant, and choose the subscription.

   ```
   az login --tenant YOUR-TENANT
   ```

2. Create its settings file.

   ```
   cp -n .env.example .env.lab
   ```

3. [Register the app](register-the-app.md) in that tenant, and put its ID in `.env.lab`. Every tenant needs a registration of its own.
4. Deploy, and use it.

   ```
   make deploy TENANT=lab
   make chat TENANT=lab
   ```

`make deploy` and `make destroy` stop if you are signed in to another tenant than the one that the file was deployed to. The names of the resources differ for each subscription, so the two deployments don't clash.

`make destroy` doesn't remove the app registration. Delete it in the Entra admin center.

## Look at the result

In the [Azure portal](https://portal.azure.com), open your resource group.

- **Storage account:** the containers `shared` and `restricted` hold the guides.
- **Storage browser > Tables:** the table `compliance` holds the findings and requests.
- **Container app:** `tools-...` is the MCP server.
- **Search service:** under **Agentic retrieval**, you should see two knowledge sources and the knowledge base `compliance-guides`.

In the [Foundry portal](https://ai.azure.com), open the project `agents`. Your agent is under **Build > Agents**.

Next, [ask the agent something](../lab-guides/01-ask-the-agent.md).
