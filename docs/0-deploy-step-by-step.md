# 0. Deploy, step by step

Read this before you deploy for the first time. It shows every step that `make deploy` takes, with the commands.

You can use it in two ways: read it and then run `make deploy`, or run the commands yourself. Both give the same result, and it is safe to run `make deploy` afterwards. The commands are for the macOS Terminal. Run them in one window, from the top folder of the project.

## Before you start

You need:

- An Azure subscription where you are Owner
- The [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli-macos)
- Python 3.11 or later. The one that comes with macOS is older, so install one with `brew install python@3.13` or from [python.org](https://www.python.org/downloads/macos/)
- [PowerShell 7](https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-macos), but only for the `make` commands

- An app registration, so that the compliance tools know who you are. Make it first, with [Register the app](2a-register-the-app.md)

You don't need Docker, because Azure builds the containers.

## 1. Sign in and choose your settings

Sign in, and check that the right tenant and subscription are shown. A tenant is an organization's own directory of people.

```
az login
az account show --query "{user:user.name, tenant:tenantDefaultDomain, tenantId:tenantId, subscription:name}" --output table
```

To use another tenant, run `az login --tenant` with its domain name or ID.

Create your settings file, `.env`. Open it and fill in `TOOLS_APP_ID`, the client ID of your app registration. The other values work as they are, unless you want another region or name.

```
cp -n .env.example .env
```

Load the settings into this window.

```
set -a; source .env; set +a
```

Check that you can get a token for your app registration. This prints the time it ends. If it fails, or if you don't have both roles yet, nothing in stage 2 will work.

```
az account get-access-token --scope "api://$TOOLS_APP_ID/.default" --query expiresOn --output tsv
```

## 2. Install the Python packages

The scripts, the client and the tests share one Python environment, in `.venv`. Use the name of the Python that you have, 3.11 or later. Plain `python3` is often the older one that comes with macOS.

```
python3.13 -m venv --clear .venv
.venv/bin/python -m pip install --quiet --requirement requirements.txt
```

This comes first because it is the step most likely to depend on your own machine. If your company has its own package feed, a package may be missing there. The error names it.

## 3. Check the models and quota

The agent uses a chat model to answer and an embedding model to search. Both must be offered in your region. The list should show the versions that are in `.env`.

```
az cognitiveservices model list --location "$AZURE_LOCATION" --query "[?model.name=='$CHAT_MODEL' || model.name=='$EMBEDDING_MODEL'].{model:model.name, version:model.version}" --output table
```

Your subscription also needs free quota for them. `limit` minus `used` should be at least the two `CAPACITY` values in `.env`. If the list is empty, run `pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly`, which looks up the exact quota names.

```
az cognitiveservices usage list --location "$AZURE_LOCATION" --query "[?contains(name.value, '$CHAT_MODEL') || contains(name.value, '$EMBEDDING_MODEL')].{quota:name.value, used:currentValue, limit:limit}" --output table
```

## 4. Create the resource group

Everything goes in one resource group. The tag tells `make destroy` that this project made the group.

```
az group create --name "$AZURE_RESOURCE_GROUP" --location "$AZURE_LOCATION" --tags project=sample-secure-agent --output none
```

## 5. Create the Azure resources

`infra/main.bicep` describes everything: the Foundry account, project and models, search, storage, the container registry, tracing, what the MCP server needs, and who may use what. Put its settings in one place first.

```
PARAMETERS=(
  "location=$AZURE_LOCATION"
  "toolsLocation=${TOOLS_LOCATION:-$AZURE_LOCATION}"
  "chatModel=$CHAT_MODEL"
  "chatModelVersion=$CHAT_MODEL_VERSION"
  "chatModelCapacity=$CHAT_MODEL_CAPACITY"
  "embeddingModel=$EMBEDDING_MODEL"
  "embeddingModelVersion=$EMBEDDING_MODEL_VERSION"
  "embeddingModelCapacity=$EMBEDDING_MODEL_CAPACITY"
  "modelSku=$MODEL_SKU"
)
```

Ask Azure whether it would accept the deployment. This also finds policies that would block it, and creates nothing.

```
az deployment group validate --resource-group "$AZURE_RESOURCE_GROUP" --template-file infra/main.bicep --parameters "${PARAMETERS[@]}" --output none
```

Deploy. This takes about 10 minutes, and the search service costs money from here on.

```
az deployment group create --name main --resource-group "$AZURE_RESOURCE_GROUP" --template-file infra/main.bicep --parameters "${PARAMETERS[@]}" --output none
```

## 6. Save the addresses

The scripts and the client need the addresses of what you just created. This adds them to `.env`, and loads them.

```
echo "AZURE_TENANT_ID=$(az account show --query tenantId --output tsv)" >> .env
az deployment group show --name main --resource-group "$AZURE_RESOURCE_GROUP" --query properties.outputs --output json | python3 -c 'import json, sys; [print(name.upper(), output["value"], sep="=") for name, output in json.load(sys.stdin).items()]' >> .env
set -a; source .env; set +a
```

## 7. Give yourself access to the restricted guides

You can read and upload the shared guides already. The restricted ones need a role of their own, on their own storage container. This role is what makes you part of the security team, and the next guide takes it away again to show the difference.

```
az role assignment create --role "Storage Blob Data Contributor" --scope "$STORAGE_ID/blobServices/default/containers/restricted" --assignee-object-id "$USER_ID" --assignee-principal-type User --output none
```

`make deploy` does the same with `src/client/switch.py`.

## 8. Load the guides into Foundry IQ

This uploads the files in `data/` to two storage containers, `shared` and `restricted`. It then creates a knowledge source for each one, and the knowledge base that the agent searches. For `restricted`, search also checks who is asking.

```
.venv/bin/python scripts/load_documents.py
```

New access can take up to 10 minutes to work, so the script tries again if Azure refuses it at first.

## 9. Build the containers, and start the MCP server

Azure builds two images and keeps them in your registry. Each build gets a new tag.

```
TAG="$(date -u +%Y%m%d%H%M%S)"
az acr build --registry "$REGISTRY" --image "tools:$TAG" --platform linux/amd64 src/mcp_server
az acr build --registry "$REGISTRY" --image "agent:$TAG" --platform linux/amd64 src/agent
```

The first image is the MCP server, which holds the compliance tools. Start it on Azure Container Apps, and save its address.

```
az deployment group create --name mcp-server --resource-group "$AZURE_RESOURCE_GROUP" --template-file infra/mcp-server.bicep --parameters "toolsLocation=${TOOLS_LOCATION:-$AZURE_LOCATION}" "image=tools:$TAG" "toolsAppId=$TOOLS_APP_ID" --output none
echo "TOOLS_URL=$(az deployment group show --name mcp-server --resource-group "$AZURE_RESOURCE_GROUP" --query 'properties.outputs.*.value | [0]' --output tsv)" >> .env
set -a; source .env; set +a
```

Anyone can reach that address, but the server refuses every call without a valid token. This should print `401`:

```
curl --silent --output /dev/null --write-out "%{http_code}\n" "$TOOLS_URL/requests"
```

## 10. Publish the agent to Foundry

This tells Foundry to run your image as a hosted agent, and waits until it is running. Foundry gives the agent its own Entra identity, and the script saves the ID in `.env`.

```
.venv/bin/python scripts/publish_agent.py "$REGISTRY.azurecr.io/agent:$TAG"
set -a; source .env; set +a
```

## 11. Give the agent access

The agent's identity needs two roles: one to search the guides, and one to write traces. This comes last because the identity doesn't exist until the agent is published.

```
az role assignment create --role "Search Index Data Reader" --scope "$SEARCH_ID" --assignee-object-id "$AGENT_PRINCIPAL_ID" --assignee-principal-type ServicePrincipal --output none
az role assignment create --role "Monitoring Metrics Publisher" --scope "$INSIGHTS_ID" --assignee-object-id "$AGENT_PRINCIPAL_ID" --assignee-principal-type ServicePrincipal --output none
```

## 12. Check that Foundry may call the MCP server

Some organizations limit where Foundry can connect. If this prints `true`, the agent may not reach the server until its address is allowed. Nothing, or `false`, means that there is no limit.

```
az cognitiveservices account list --resource-group "$AZURE_RESOURCE_GROUP" --query "[].properties.restrictOutboundNetworkAccess" --output tsv
```

## 13. Load the findings and logs

This fills the compliance table with made-up findings and one made-up request, and sends made-up log rows. It clears earlier requests and approvals.

```
.venv/bin/python scripts/load_compliance_data.py
```

Azure can need up to 30 minutes before it accepts the log rows the first time. The script keeps trying.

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

3. [Register the app](2a-register-the-app.md) in that tenant, and put its ID in `.env.lab`. Every tenant needs a registration of its own.
4. Deploy, and use it.

   ```
   make deploy TENANT=lab
   make chat TENANT=lab
   ```

`make deploy` and `make destroy` stop if you are signed in to another tenant than the one that the file was deployed to. The names of the resources differ for each subscription, so the two deployments don't clash.

To run the commands on this page by hand, first run `export ENV_FILE=.env.lab`, and write `.env.lab` wherever the page says `.env`.

`make evaluate` compares with the latest results in `evals/results/`, whichever tenant they came from. Move the files of one tenant away before you evaluate the other.

`make destroy` doesn't remove the app registration. Delete it in the Entra admin center.

## Look at the result

In the [Azure portal](https://portal.azure.com), open your resource group.

- **Storage account:** the containers `shared` and `restricted` hold the guides.
- **Storage browser > Tables:** the table `compliance` holds the findings and requests.
- **Container app:** `tools-...` is the MCP server.
- **Search service:** under **Agentic retrieval**, you should see two knowledge sources and the knowledge base `compliance-guides`.

In the [Foundry portal](https://ai.azure.com), open the project `agents`. Your agent is under **Build > Agents**.

Next, [ask the agent something](1-ask-the-agent.md).
