#Requires -Version 7.0
# Capture the current working tree. Never install or overwrite a local snapshot.
param(
    [ValidateSet('v1.2.0', IgnoreCase = $false)][string]$Version = 'v1.2.0',
    [string]$CodexHome = (Join-Path $env:USERPROFILE '.codex'),
    [switch]$Apply,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'skill-snapshots.ps1')
if ($Apply -and $DryRun) { throw 'Use either -Apply or -DryRun, not both.' }
$repoRoot = Split-Path -Parent $PSScriptRoot
$CodexHome = Resolve-PersonalKitHome $CodexHome $repoRoot
$archive = Join-Path $CodexHome 'archive/personal-kit'
$destination = Join-Path $archive $Version
Assert-PersonalKitPath $destination
if (Test-Path -LiteralPath $destination) { throw "Snapshot already exists: $destination" }
Assert-PersonalKitPath (Join-Path $repoRoot 'skills-manifest.toml')
$vendor = @(Select-PersonalKitSkill $repoRoot | Where-Object mode -eq 'vendor')
if ('research-orchestrator' -cnotin $vendor.install_name) { throw "Missing $Version research-orchestrator in manifest." }
if (!$Apply) { Write-Host "Preview $destination (pass -Apply to write)" }

# Stage beside the destination so a single directory rename publishes all files.
$id = '.pending-' + [guid]::NewGuid().ToString('N')
$stage = Join-Path $archive $id
$changes = @(
    foreach ($entry in $vendor) {
        Get-PersonalKitChanges -Source (Join-Path $repoRoot $entry.source_path) -Root $stage -Relative "skills/$($entry.install_name)"
    }
)
Write-Host "$Version snapshot: $($vendor.Count) skills, $($changes.Count) portable files"
if (!$Apply) { return }
Assert-PersonalKitPath $stage
if (Test-Path -LiteralPath $stage) { throw "Unexpected staging path: $stage" }
try {
    $files = @{}
    foreach ($item in $changes) {
        Assert-PersonalKitPath $item.Source
        Assert-PersonalKitPath $item.Target
        Copy-PersonalKitVerified $item.Source $item.Target $item.New
        $files[$item.Relative.Substring('skills/'.Length)] = $item.New
    }
    $receipt = Join-Path $stage 'SHA256.json'
    Assert-PersonalKitPath $receipt
    [IO.File]::WriteAllText($receipt, (@{Version = $Version; Files = $files} | ConvertTo-Json -Depth 3))
    $null = Read-KitSnapshot $stage $Version $vendor.install_name
    Assert-PersonalKitPath $destination
    [IO.Directory]::Move($stage, $destination)
    Write-Host "Saved: $destination"
} finally {
    if ([IO.Directory]::Exists($stage)) {
        Assert-PersonalKitPath $stage
        $resolved = (Resolve-Path -LiteralPath $stage).ProviderPath
        if ($resolved -ne (Join-Path $archive $id)) { throw "Unexpected staging path: $resolved" }
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
