# Small helpers that the other scripts share: settings in .env, and Azure CLI calls.

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path $PSScriptRoot -Parent
$EnvFile = Join-Path $RepoRoot '.env'
$Python = Join-Path $RepoRoot '.venv/bin/python'
$ProjectTag = 'sample-secure-agent'

function Read-Settings {
    # Returns the values in .env as a hashtable.
    if (-not (Test-Path $EnvFile)) {
        throw 'There is no .env file yet. Copy .env.example to .env and fill in the first part.'
    }
    $settings = @{}
    foreach ($line in Get-Content $EnvFile) {
        if ($line -match '^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$') { $settings[$Matches[1]] = $Matches[2] }
    }
    return $settings
}

function Save-Setting([string]$Name, [string]$Value) {
    # Changes one value in .env, or adds it at the end.
    $lines = @(Get-Content $EnvFile | Where-Object { $_ -notmatch "^\s*$Name\s*=" })
    Set-Content $EnvFile ($lines + "$Name=$Value")
}

function Invoke-Az {
    # Runs the Azure CLI, stops on an error, and returns the JSON result as objects.
    $output = & az @args --only-show-errors --output json
    if ($LASTEXITCODE -ne 0) { throw "This command failed: az $($args[0..2] -join ' ')" }
    if ($output) { return $output | ConvertFrom-Json }
}

function Invoke-Python {
    # Runs a Python script and stops on an error.
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "This script failed: $($args[0])" }
}

function Write-Step([string]$Text) { Write-Host "`n==> $Text" -ForegroundColor Cyan }
