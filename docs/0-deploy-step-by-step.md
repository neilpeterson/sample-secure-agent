# 0. Deploy, step by step

Read this before you deploy for the first time. It shows every step that `make deploy` takes, with the commands.

You can use it in two ways: read it and then run `make deploy`, or run the commands yourself. Both give the same result, and it is safe to run `make deploy` afterwards. The commands are for the macOS Terminal. Run them in one window, from the top folder of the project.

## Before you start

You need:

- An Azure subscription where you are Owner
- A second user in the same tenant, to play the engineer
- The [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli-macos) and Python 3.11 or later
- [PowerShell 7](https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-macos), but only for the `make` commands

You don't need Docker, because Azure builds the container.

## 1. Sign in and choose your settings

Sign in, and check that the right tenant and subscription are shown. A tenant is an organization's own directory of people. Use one where you may create users, and later app registrations. A company's main tenant usually doesn't allow that.

```
az login
az account show --query "{user:user.name, tenant:tenantDefaultDomain, tenantId:tenantId, subscription:name}" --output table
```

To use another tenant, run `az login --tenant` with its domain name or ID.

Create your settings file. Then open `.env` and set `ENGINEER_UPN` to the sign-in name of your second user.

```
make settings
```

Load the settings into this window, and look up the engineer. Azure finds out by itself who you are.

```
set -a; source .env; set +a
ENGINEER_ID=${ENGINEER_ID:-$(az ad user show --id "$ENGINEER_UPN" --query id --output tsv)}
echo "Engineer: $ENGINEER_ID"
```

## 2. Check the models and quota

The agent uses a chat model to answer and an embedding model to search. Both must be offered in your region. The list should show the versions that are in `.env`.

```
az cognitiveservices model list --location "$AZURE_LOCATION" --query "[?model.name=='$CHAT_MODEL' || model.name=='$EMBEDDING_MODEL'].{model:model.name, version:model.version}" --output table
```

Your subscription also needs free quota for them. `limit` minus `used` should be at least the two `CAPACITY` values in `.env`. If the list is empty, run `make check`, which looks up the exact quota names.

```
az cognitiveservices usage list --location "$AZURE_LOCATION" --query "[?contains(name.value, '$CHAT_MODEL') || contains(name.value, '$EMBEDDING_MODEL')].{quota:name.value, used:currentValue, limit:limit}" --output table
```

## 3. Create the resource group

Everything goes in one resource group. The tag tells `make destroy` that this project made the group.

```
az group create --name "$AZURE_RESOURCE_GROUP" --location "$AZURE_LOCATION" --tags project=sample-secure-agent --output none
```

## 4. Create the Azure resources

`infra/main.bicep` describes everything: the Foundry account, project and models, search, storage, the container registry, tracing, and who may use what. Put its settings in one place first.

```
PARAMETERS=(
  "location=$AZURE_LOCATION"
  "engineerId=$ENGINEER_ID"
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

## 5. Save the addresses

The scripts and the client need the addresses of what you just created. This adds them to `.env`, and loads them.

```
echo "AZURE_TENANT_ID=$(az account show --query tenantId --output tsv)" >> .env
az deployment group show --name main --resource-group "$AZURE_RESOURCE_GROUP" --query properties.outputs --output json | python3 -c 'import json, sys; [print(name.upper(), output["value"], sep="=") for name, output in json.load(sys.stdin).items()]' >> .env
set -a; source .env; set +a
```

## 6. Install the Python packages

The scripts, the client and the tests share one Python environment, in `.venv`.

```
python3 -m venv .venv
.venv/bin/python -m pip install --quiet --requirement requirements.txt
```

## 7. Load the guides into Foundry IQ

This uploads the files in `data/` to two storage containers, `shared` and `restricted`. It then creates a knowledge source for each one, and the knowledge base that the agent searches. For `restricted`, search also checks who is asking.

```
.venv/bin/python scripts/load_documents.py
```

New access can take up to 10 minutes to work, so the script tries again if Azure refuses it at first.

## 8. Build the agent's container

Azure builds the image from `src/agent` and keeps it in your registry. Each build gets a new tag.

```
IMAGE="agent:$(date -u +%Y%m%d%H%M%S)"
az acr build --registry "$REGISTRY" --image "$IMAGE" --platform linux/amd64 src/agent
```

## 9. Publish the agent to Foundry

This tells Foundry to run your image as a hosted agent, and waits until it is running. Foundry gives the agent its own Entra identity, and the script saves the ID in `.env`.

```
.venv/bin/python scripts/publish_agent.py "$REGISTRY.azurecr.io/$IMAGE"
set -a; source .env; set +a
```

## 10. Give the agent access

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

## Your organization blocks the sign-in

You may see error `AADSTS530084`, "blocked by conditional access token protection policy". Some organizations accept a sign-in only if it is tied to a device they trust. The normal Azure CLI sign-in on a Mac isn't.

First check the tenant in step 1. If it is your company's main tenant, a test tenant of your own is the better place for this project. If it is the right one, you have two options:

- **Sign in through your Mac's own sign-in service.** This is Microsoft's supported way to tie the sign-in to your device. It is in preview, needs Azure CLI 2.91 or later, and works only on a Mac that your organization manages through its Company Portal app.

  ```
  az config set core.enable_broker_on_mac=true
  az account clear
  az login
  ```

- **Skip the lookup.** The deployment asks the directory for one thing: the ID of the engineer. Find it in the [Entra admin center](https://entra.microsoft.com) under **Users**, as **Object ID**, and put it in `.env` as `ENGINEER_ID`.

Your organization may block other steps too. The engineer has to sign in on your Mac, and stage 2 needs an app registration. If either isn't allowed, use another tenant.
