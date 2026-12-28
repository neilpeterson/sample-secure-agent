# Puts the documents back to the ones in the data folder, and rebuilds the search index.
#
#   ./scripts/reset.ps1

. "$PSScriptRoot/settings.ps1"
Read-Settings | Out-Null

Write-Step 'Loading the documents again'
Invoke-Python "$PSScriptRoot/load_documents.py"
Write-Host "`nDone." -ForegroundColor Green
