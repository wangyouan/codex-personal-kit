#Requires -Version 7.0
param(
    [string]$CodexHome = (Join-Path $env:USERPROFILE '.codex'),
    [switch]$Apply,
    [switch]$DryRun,
    [ValidateNotNullOrEmpty()][string[]]$SkillName
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'sync.ps1')
if ($Apply -and $DryRun) { throw 'Use either -Apply or -DryRun, not both.' }
$repoRoot = Split-Path -Parent $PSScriptRoot
$CodexHome = Resolve-PersonalKitHome $CodexHome $repoRoot
$manifest = @(Select-PersonalKitSkill $repoRoot $SkillName)
if (!$Apply) { Write-Host 'Export preview (pass -Apply to write)' }

$changes = @(
    foreach ($entry in $manifest) {
        if ($entry.mode -ne 'vendor' -or $entry.exportable -ne $true) {
            if ($SkillName) { throw "Not exportable: $($entry.name)" }
            continue
        }
        $source = Join-Path $CodexHome "skills/$($entry.install_name)"
        if (!(Test-Path -LiteralPath $source)) {
            Write-Host "[missing] $($entry.name) (skipped)"
            continue
        }
        Get-PersonalKitChanges -Source $source -Root $repoRoot -Relative $entry.source_path
    }
    if (!$SkillName) {
        foreach ($relative in 'rules','memories/global') {
            $source = Join-Path $CodexHome $relative
            Get-PersonalKitChanges -Source $source -Root $repoRoot -Relative $relative -Merge
        }
    }
)
Invoke-PersonalKitChanges -Root $repoRoot -Changes $changes -Export -Apply:$Apply
