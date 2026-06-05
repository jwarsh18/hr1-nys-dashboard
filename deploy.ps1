#!/usr/bin/env pwsh
# HR1 Dashboard — one-command Azure Static Web Apps deploy
# Run this once to create the site and get a URL.
# After that, re-run to push data updates.

param(
    [string]$SiteName = "hr1-nys-dashboard",
    [string]$ResourceGroup = "rg-hr1-dashboard",
    [string]$Location = "eastus2",
    [string]$DeploymentToken = ""
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# ── Step 1: regenerate data from Excel ──────────────────────────────────────
Write-Host "`n[1/4] Regenerating dashboard data from Excel tracker..." -ForegroundColor Cyan
python "$ScriptDir\scripts\parse-excel.py"
if ($LASTEXITCODE -ne 0) { Write-Error "parse-excel.py failed"; exit 1 }

# ── Step 2: if no token, create the Azure resource and get one ───────────────
if (-not $DeploymentToken) {
    Write-Host "`n[2/4] Creating Azure Static Web App (first run only)..." -ForegroundColor Cyan

    # Check for Azure CLI
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
        Write-Host "  Azure CLI not found. Installing via winget..." -ForegroundColor Yellow
        winget install --id Microsoft.AzureCLI --accept-source-agreements --accept-package-agreements
        # Refresh PATH
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    }

    # Login
    Write-Host "  Opening browser for Azure login..." -ForegroundColor Yellow
    az login --output none

    # Create resource group
    az group create --name $ResourceGroup --location $Location --output none
    Write-Host "  Resource group '$ResourceGroup' ready." -ForegroundColor Green

    # Create Static Web App
    Write-Host "  Creating Static Web App '$SiteName'..." -ForegroundColor Yellow
    az staticwebapp create `
        --name $SiteName `
        --resource-group $ResourceGroup `
        --location $Location `
        --sku Free `
        --output none

    # Get deployment token
    $DeploymentToken = az staticwebapp secrets list `
        --name $SiteName `
        --resource-group $ResourceGroup `
        --query "properties.apiKey" -o tsv

    # Get the URL
    $Url = az staticwebapp show `
        --name $SiteName `
        --resource-group $ResourceGroup `
        --query "defaultHostname" -o tsv

    Write-Host "`n  Site created!" -ForegroundColor Green
    Write-Host "  URL: https://$Url" -ForegroundColor White -BackgroundColor DarkGreen
    Write-Host "  Token saved to deploy-token.txt (keep private)" -ForegroundColor Yellow
    $DeploymentToken | Out-File -FilePath "$ScriptDir\deploy-token.txt" -Encoding utf8
    "https://$Url" | Out-File -FilePath "$ScriptDir\site-url.txt" -Encoding utf8
}

# ── Step 3: deploy the site ──────────────────────────────────────────────────
Write-Host "`n[3/4] Deploying site files..." -ForegroundColor Cyan
npx swa deploy "$ScriptDir" `
    --deployment-token $DeploymentToken `
    --app-location "." `
    --env production

# ── Step 4: show result ──────────────────────────────────────────────────────
Write-Host "`n[4/4] Done!" -ForegroundColor Green
if (Test-Path "$ScriptDir\site-url.txt") {
    $Url = Get-Content "$ScriptDir\site-url.txt"
    Write-Host "`n  CLIENT URL: $Url" -ForegroundColor White -BackgroundColor DarkBlue
    Write-Host "  Share this URL with your client stakeholders." -ForegroundColor Cyan
    Write-Host "`n  Next step: Enable auth in Azure Portal:"
    Write-Host "  portal.azure.com > Static Web Apps > $SiteName > Authentication"
}
