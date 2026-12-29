# Deletes everything that deploy.ps1 created. It asks first, and it can't be undone.
#
#   make destroy

. "$PSScriptRoot/settings.ps1"
$settings = Read-Settings
Confirm-Tenant $settings (Invoke-Az account show)
$group = $settings.AZURE_RESOURCE_GROUP

if (-not (Invoke-Az group exists --name $group)) {
    Write-Host "There is no resource group called $group."
    return
}
$existing = Invoke-Az group show --name $group
if ($existing.tags.project -ne $ProjectTag) {
    throw "The resource group $group wasn't made by this project, so nothing was deleted."
}

$resources = @(Invoke-Az resource list --resource-group $group)
Write-Host "This deletes the resource group $group and everything in it:"
$resources | ForEach-Object { Write-Host "  $($_.name)  ($($_.type))" }
if ((Read-Host "`nType the name of the resource group to delete it") -ne $group) {
    Write-Host 'Nothing was deleted.'
    return
}

# Azure keeps deleted workspaces and Foundry accounts for a while. Remove them
# fully, so that no traces are left and the names can be used again.
$resources | Where-Object type -eq 'Microsoft.OperationalInsights/workspaces' | ForEach-Object {
    Write-Step "Deleting the traces in $($_.name)"
    Invoke-Az monitor log-analytics workspace delete --resource-group $group --workspace-name $_.name --force --yes
}

Write-Step "Deleting $group (this takes a few minutes)"
Invoke-Az group delete --name $group --yes

$resources | Where-Object type -eq 'Microsoft.CognitiveServices/accounts' | ForEach-Object {
    Write-Step "Removing the deleted Foundry account $($_.name)"
    Invoke-Az cognitiveservices account purge --location $_.location --resource-group $group --name $_.name
}
Write-Host "`nDone." -ForegroundColor Green
