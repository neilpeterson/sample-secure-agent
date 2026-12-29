# Creates or updates everything in Azure. It is safe to run again at any time.
#
#   make deploy
#   make deploy TENANT=lab    the same, with the settings in .env.lab
#   pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly
#       only checks that the deployment should work, and installs the Python packages

param([switch]$CheckOnly)

. "$PSScriptRoot/settings.ps1"
$settings = Read-Settings
$location = $settings.AZURE_LOCATION
$toolsLocation = $settings.TOOLS_LOCATION ? $settings.TOOLS_LOCATION : $location
$group = $settings.AZURE_RESOURCE_GROUP

# ------------------------------------------------------------------ Checks

Write-Step 'Checking Python'
$foundPython = Find-Python
Write-Host "Using $foundPython."

Write-Step 'Installing the Python packages in .venv'
if (-not (Test-PythonVersion $Python)) {
    # There is no .venv yet, or an older Python made it.
    & $foundPython -m venv --clear "$RepoRoot/.venv"
    if ($LASTEXITCODE -ne 0) { throw 'Python could not create the .venv folder.' }
}
Invoke-Python -m pip install --quiet --requirement "$RepoRoot/requirements.txt"

Write-Step 'Checking your sign-in'
$account = Invoke-Az account show
Confirm-Tenant $settings $account
Write-Host "Signed in as: $($account.user.name)"
Write-Host "Tenant:       $($account.tenantDisplayName) $($account.tenantDefaultDomain) ($($account.tenantId))"
Write-Host "Subscription: $($account.name)"

Write-Step 'Checking your app registration for the compliance tools'
$appId = $settings.TOOLS_APP_ID
if (-not $appId) {
    throw 'TOOLS_APP_ID is missing in .env. Follow docs/setup/register-the-app.md first.'
}
$roles = Get-TokenRoles (Invoke-Az account get-access-token --scope "api://$appId/.default").accessToken
foreach ($role in 'Tools.Use', 'Requests.Approve') {
    if ($role -notin $roles) {
        throw "You don't have the role $role in your app registration. Give it to yourself, run ""az login"" again, and then run this again."
    }
}
Write-Host 'You can sign in to it, and you have both roles.'

Write-Step "Checking the models in $location"
$available = Invoke-Az cognitiveservices model list --location $location
$usage = Invoke-Az cognitiveservices usage list --location $location
$groupExists = Invoke-Az group exists --name $group
$deployed = $groupExists ? @(Invoke-Az resource list --resource-group $group --resource-type Microsoft.CognitiveServices/accounts) : @()

foreach ($kind in 'CHAT_MODEL', 'EMBEDDING_MODEL') {
    $name = $settings[$kind]
    $version = $settings["${kind}_VERSION"]
    $needed = [int]$settings["${kind}_CAPACITY"]
    $sku = $available.model |
        Where-Object { $_.name -eq $name -and $_.version -eq $version } |
        ForEach-Object { $_.skus } |
        Where-Object { $_.name -eq $settings.MODEL_SKU } |
        Select-Object -First 1
    if (-not $sku) {
        throw "$name version $version isn't offered in $location as $($settings.MODEL_SKU). Choose another model, version or region in .env."
    }
    $quota = $usage | Where-Object { $_.name.value -eq $sku.usageName } | Select-Object -First 1
    $free = $quota ? $quota.limit - $quota.currentValue : 0
    # On a second run the models already hold their quota, so there is nothing to check.
    if (-not $deployed -and $free -lt $needed) {
        throw "$name needs a quota of $needed, but only $free is free in $location. Lower ${kind}_CAPACITY in .env, or ask for more quota."
    }
    Write-Host "$name is available."
}

Write-Step "Checking the resource group $group"
if ($groupExists) {
    $existing = Invoke-Az group show --name $group
    if ($existing.tags.project -ne $ProjectTag) {
        throw "The resource group $group already exists and wasn't made by this script. Choose another name in .env."
    }
} else {
    Invoke-Az group create --name $group --location $location --tags "project=$ProjectTag" | Out-Null
}

$template = @(
    '--resource-group', $group
    '--template-file', "$RepoRoot/infra/main.bicep"
    '--parameters'
    "location=$location"
    "toolsLocation=$toolsLocation"
    "chatModel=$($settings.CHAT_MODEL)"
    "chatModelVersion=$($settings.CHAT_MODEL_VERSION)"
    "chatModelCapacity=$($settings.CHAT_MODEL_CAPACITY)"
    "embeddingModel=$($settings.EMBEDDING_MODEL)"
    "embeddingModelVersion=$($settings.EMBEDDING_MODEL_VERSION)"
    "embeddingModelCapacity=$($settings.EMBEDDING_MODEL_CAPACITY)"
    "modelSku=$($settings.MODEL_SKU)"
)

Write-Step 'Asking Azure whether the deployment is allowed, including by your policies'
Invoke-Az deployment group validate @template | Out-Null
Write-Host 'Azure accepts the deployment.'
if ($CheckOnly) { return }

# ------------------------------------------------------------------ Deploy

Write-Step "Creating the Azure resources in $location, with the MCP server in $toolsLocation (about 10 minutes the first time)"
$deployment = Invoke-Az deployment group create --name main @template
Save-Setting AZURE_TENANT_ID $account.tenantId
Save-Outputs $deployment
$settings = Read-Settings

Write-Step 'Giving you access to the restricted guides'
Invoke-Python "$RepoRoot/src/client/switch.py" security --no-wait

Write-Step 'Loading the documents into Foundry IQ'
Invoke-Python "$PSScriptRoot/load_documents.py"

Write-Step 'Building the two containers in Azure: the MCP server and the agent'
$tag = Get-Date -AsUTC -Format 'yyyyMMddHHmmss'
foreach ($container in @{ tools = 'mcp_server'; agent = 'agent' }.GetEnumerator()) {
    az acr build --registry $settings.REGISTRY --image "$($container.Key):$tag" --platform linux/amd64 "$RepoRoot/src/$($container.Value)" --only-show-errors
    if ($LASTEXITCODE -ne 0) { throw 'The container build failed.' }
}

Write-Step 'Starting the MCP server'
Save-Outputs (Invoke-Az deployment group create --name mcp-server --resource-group $group --template-file "$RepoRoot/infra/mcp-server.bicep" --parameters "toolsLocation=$toolsLocation" "image=tools:$tag" "toolsAppId=$appId")

Write-Step 'Publishing the agent'
Invoke-Python "$PSScriptRoot/publish_agent.py" "$($settings.REGISTRY).azurecr.io/agent:$tag"
$settings = Read-Settings

Write-Step "Giving the agent's own identity access to search and traces"
$agentAccess = @{
    'Search Index Data Reader'     = $settings.SEARCH_ID
    'Monitoring Metrics Publisher' = $settings.INSIGHTS_ID
}
foreach ($role in $agentAccess.Keys) {
    $assignment = @('--role', $role, '--scope', $agentAccess[$role], '--assignee-object-id', $settings.AGENT_PRINCIPAL_ID)
    # Creating a role that is already there makes the Azure CLI look up names in
    # Microsoft Graph, which some organizations block. So look first, without names.
    if (-not (Invoke-Az role assignment list @assignment --fill-principal-name false)) {
        Invoke-Az role assignment create @assignment --assignee-principal-type ServicePrincipal | Out-Null
    }
}

Write-Step 'Checking for a policy that limits where Foundry can connect'
$foundryName = ([uri]$settings.OPENAI_ENDPOINT).Host.Split('.')[0]
$foundry = Invoke-Az cognitiveservices account show --resource-group $group --name $foundryName
if ($foundry.properties.restrictOutboundNetworkAccess) {
    Write-Warning "Outbound access from Foundry is limited in your subscription, so the agent may not reach the MCP server at $($settings.TOOLS_URL)."
} else {
    Write-Host 'No limit found.'
}

Write-Step 'Loading the findings and logs'
Invoke-Python "$PSScriptRoot/load_compliance_data.py"

Write-Host "`nDone. New access can take up to 10 minutes to work. Then follow docs/lab-guides/01-ask-the-agent.md and docs/lab-guides/02-findings-and-requests.md." -ForegroundColor Green
