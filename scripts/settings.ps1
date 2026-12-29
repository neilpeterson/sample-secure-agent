# Small helpers that the other scripts share: settings in .env, and Azure CLI calls.

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path $PSScriptRoot -Parent
# One settings file for each tenant. The Makefile sets ENV_FILE when you add TENANT=name.
$EnvFile = Join-Path $RepoRoot ($env:ENV_FILE ? $env:ENV_FILE : '.env')
$Python = Join-Path $RepoRoot '.venv/bin/python'
$ProjectTag = 'sample-secure-agent'

function Read-Settings {
    # Returns the values in .env as a hashtable.
    if (-not (Test-Path $EnvFile)) {
        $name = Split-Path $EnvFile -Leaf
        throw "There is no $name file yet. Run ""cp -n .env.example $name"" first."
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

function Save-Outputs($Deployment) {
    # Saves the results of a Bicep deployment. Azure changes the case of their names, so put it back.
    foreach ($output in $Deployment.properties.outputs.PSObject.Properties) {
        Save-Setting $output.Name.ToUpper() $output.Value.value
    }
}

function Get-TokenRoles([string]$Token) {
    # Reads the app roles in an Entra token. This never prints the token.
    $body = $Token.Split('.')[1].Replace('-', '+').Replace('_', '/')
    $body = $body.PadRight($body.Length + (4 - $body.Length % 4) % 4, '=')
    return @(([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($body)) | ConvertFrom-Json).roles)
}

function Invoke-Az {
    # Runs the Azure CLI, stops on an error, and returns the JSON result as objects.
    $output = & az @args --only-show-errors --output json
    if ($LASTEXITCODE -ne 0) { throw "This command failed: az $($args[0..2] -join ' ')" }
    if ($output) { return $output | ConvertFrom-Json }
}

function Confirm-Tenant($Settings, $Account) {
    # Stops if you are signed in to another tenant than the one these settings were deployed to.
    if ($Settings.AZURE_TENANT_ID -and $Settings.AZURE_TENANT_ID -ne $Account.tenantId) {
        throw "$(Split-Path $EnvFile -Leaf) belongs to tenant $($Settings.AZURE_TENANT_ID), but you are signed in to $($Account.tenantId). Run ""az login --tenant $($Settings.AZURE_TENANT_ID)"", or choose another settings file with TENANT=name."
    }
}

function Test-PythonVersion([string]$Command) {
    # Is this a Python that works, and is it 3.11 or later?
    if (-not (Get-Command $Command -ErrorAction Ignore)) { return $false }
    & $Command -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>$null
    return $LASTEXITCODE -eq 0
}

function Find-Python {
    # Keep the one in .venv if it is new enough. The python3 that comes with macOS
    # is too old, so look for newer ones by name first.
    foreach ($command in $Python, 'python3.13', 'python3.12', 'python3.11', 'python3.14', 'python3') {
        if (Test-PythonVersion $command) { return $command }
    }
    throw 'This project needs Python 3.11 or later, and the python3 that comes with macOS is older. Run "brew install python@3.13", or get it from python.org. Then run this again.'
}

function Invoke-Python {
    # Runs a Python script and stops on an error.
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "This script failed: $($args[0])" }
}

function Write-Step([string]$Text) { Write-Host "`n==> $Text" -ForegroundColor Cyan }
