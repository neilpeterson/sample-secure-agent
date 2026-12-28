# Puts the documents back to the ones in the data folder, and rebuilds the search index.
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
Write-Host "`nDone." -ForegroundColor Green
