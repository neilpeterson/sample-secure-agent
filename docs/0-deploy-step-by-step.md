# 0. Deploy, step by step

Read this before you deploy for the first time. It shows every step that `make deploy` takes, with the commands.

You can use it in two ways: read it and then run `make deploy`, or run the commands yourself. Both give the same result, and it is safe to run `make deploy` afterwards. The commands are for the macOS Terminal. Run them in one window, from the top folder of the project.

## Before you start

You need:

- An Azure subscription where you are Owner
- The [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli-macos)
- Python 3.11 or later. The one that comes with macOS is older, so install one with `brew install python@3.13` or from [python.org](https://www.python.org/downloads/macos/)
- [PowerShell 7](https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-macos), but only for the `make` commands

You don't need Docker, because Azure builds the container.

## 1. Sign in and choose your settings

Sign in, and check that the right tenant and subscription are shown. A tenant is an organization's own directory of people.

```
az login
az account show --query "{user:user.name, tenant:tenantDefaultDomain, tenantId:tenantId, subscription:name}" --output table
```

To use another tenant, run `az login --tenant` with its domain name or ID.

Create your settings file, `.env`. The values in it work as they are. Open it if you want another region or name.

```
make settings
```

Load the settings into this window.

```
set -a; source .env; set +a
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

Your subscription also needs free quota for them. `limit` minus `used` should be at least the two `CAPACITY` values in `.env`. If the list is empty, run `make check`, which looks up the exact quota names.

```
az cognitiveservices usage list --location "$AZURE_LOCATION" --query "[?contains(name.value, '$CHAT_MODEL') || contains(name.value, '$EMBEDDING_MODEL')].{quota:name.value, used:currentValue, limit:limit}" --output table
```

## 4. Create the resource group

Everything goes in one resource group. The tag tells `make destroy` that this project made the group.

```
az group create --name "$AZURE_RESOURCE_GROUP" --location "$AZURE_LOCATION" --tags project=sample-secure-agent --output none
```

## 5. Create the Azure resources

`infra/main.bicep` describes everything: the Foundry account, project and models, search, storage, the container registry, tracing, and who may use what. Put its settings in one place first.

```
PARAMETERS=(
  "location=$AZURE_LOCATION"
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

## 9. Build the agent's container

Azure builds the image from `src/agent` and keeps it in your registry. Each build gets a new tag.

```
IMAGE="agent:$(date -u +%Y%m%d%H%M%S)"
az acr build --registry "$REGISTRY" --image "$IMAGE" --platform linux/amd64 src/agent
```

## 10. Publish the agent to Foundry

This tells Foundry to run your image as a hosted agent, and waits until it is running. Foundry gives the agent its own Entra identity, and the script saves the ID in `.env`.

```
.venv/bin/python scripts/publish_agent.py "$REGISTRY.azurecr.io/$IMAGE"
set -a; source .env; set +a
```

## 11. Give the agent access

The agent's identity needs two roles: one to search the guides, and one to write traces. This comes last because the identity doesn't exist until the agent is published.

```
az role assignment create --role "Search Index Data Reader" --scope "$SEARCH_ID" --assignee-object-id "$AGENT_PRINCIPAL_ID" --assignee-principal-type ServicePrincipal --output none
az role assignment create --role "Monitoring Metrics Publisher" --scope "$INSIGHTS_ID" --assignee-object-id "$AGENT_PRINCIPAL_ID" --assignee-principal-type ServicePrincipal --output none
```

`make deploy` ends with one more check: whether a policy limits where Foundry can connect. Nothing in this stage depends on it, but the tools in stage 2 will.

## Look at the result

In the [Azure portal](https://portal.azure.com), open your resource group.

- **Storage account:** the containers `shared` and `restricted` hold the guides.
- **Search service:** under **Agentic retrieval**, you should see two knowledge sources and the knowledge base `compliance-guides`.

In the [Foundry portal](https://ai.azure.com), open the project `agents`. Your agent is under **Build > Agents**.

Next, [ask the agent something](1-ask-the-agent.md).
