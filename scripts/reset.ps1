# Puts everything back to what is in the data folder: the documents and the search index,
# and the findings and logs. All requests, approvals and changes are gone afterwards.
# You play the security team afterwards.
#
#   make reset

. "$PSScriptRoot/settings.ps1"
Read-Settings | Out-Null

# Only the security team can replace the restricted guides.
Write-Step 'Giving you access to the restricted guides'
Invoke-Python "$RepoRoot/src/client/switch.py" security --no-wait

Write-Step 'Loading the documents again'
Invoke-Python "$PSScriptRoot/load_documents.py"

Write-Step 'Loading the findings and logs again'
Invoke-Python "$PSScriptRoot/load_compliance_data.py"
Write-Host "`nDone." -ForegroundColor Green
