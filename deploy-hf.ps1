param(
    [Parameter(Mandatory = $true)]
    [string]$SpaceUrl
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

$CleanUrl = $SpaceUrl.Trim().TrimEnd("/")
if (-not $CleanUrl.EndsWith(".git")) {
    $CleanUrl = "$CleanUrl.git"
}

Write-Host "Deploying backend/ to Hugging Face Space: $CleanUrl"
git subtree push --prefix backend $CleanUrl main
if ($LASTEXITCODE -ne 0) {
    Write-Warning "Regular subtree push failed (Space may have initial commits). Retrying with split --force..."
    $splitSha = git subtree split --prefix backend main
    if ($LASTEXITCODE -ne 0 -or -not $splitSha) {
        Write-Error "Failed to split backend subtree."
        exit 1
    }
    git push $CleanUrl "${splitSha}:refs/heads/main" --force
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Push to Hugging Face Space failed. Check your Hugging Face username and access token."
        exit 1
    }
}

Write-Host "Backend pushed successfully to Hugging Face Space!"
