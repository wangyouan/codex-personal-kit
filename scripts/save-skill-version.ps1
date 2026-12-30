#Requires -Version 7.0
# Capture the working tree, or the installed pre-formalecon baseline. Never overwrite a snapshot.
param(
    [ValidateSet('v1.2.1-rc10','v1.2.1-rc9','v1.2.1-rc8','v1.2.1-rc7','v1.2.1-rc6','v1.2.1-rc5','v1.2.1-rc4','v1.2.1-rc3','v1.2.1-rc2','v1.2.1-rc1','v1.2.0','v1.2.0-rc3','pre-formalecon','formalecon', IgnoreCase = $false)][string]$Version,
    [string]$CodexHome = (Join-Path $env:USERPROFILE '.codex'),
    [switch]$Apply,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'skill-snapshots.ps1')
if ($Apply -and $DryRun) { throw 'Use either -Apply or -DryRun, not both.' }
$repoRoot = Split-Path -Parent $PSScriptRoot
$CodexHome = Resolve-PersonalKitHome $CodexHome $repoRoot
Assert-PersonalKitPath (Join-Path $repoRoot 'skills-manifest.toml')
$vendor = @(Select-PersonalKitSkill $repoRoot | Where-Object mode -eq 'vendor')
$hasLean = 'formal-econ-lean' -cin $vendor.install_name
if (!$Version) { $Version = if ($hasLean) { 'v1.2.1-rc10' } else { 'v1.2.0-rc3' } }
if ($Version -eq 'pre-formalecon') {
    # Capture the actual installation, including local routing code revisions.
    $vendor = @($vendor | Where-Object install_name -ne 'formal-econ-lean')
    if ((Get-PersonalKitFiles -Path "$CodexHome/skills/formal-econ-lean").Count) {
        throw 'The Lean skill is already installed. Cannot capture a pre-upgrade baseline.'
    }
} elseif ($hasLean -ne ($Version -in 'formalecon','v1.2.0','v1.2.1-rc1','v1.2.1-rc2','v1.2.1-rc3','v1.2.1-rc4','v1.2.1-rc5','v1.2.1-rc6','v1.2.1-rc7','v1.2.1-rc8','v1.2.1-rc9','v1.2.1-rc10')) {
    throw 'Snapshot name does not match the skill set in this checkout.'
}
$archive = Join-Path $CodexHome 'archive/personal-kit'
Assert-KitSnapshotLayout $archive
$destination = Join-Path $archive $Version
Assert-PersonalKitPath $destination
if (Test-Path -LiteralPath $destination) { throw "Snapshot already exists: $destination" }
if ('research-orchestrator' -cnotin $vendor.install_name) { throw "Missing $Version research-orchestrator in manifest." }
if (!$Apply) { Write-Host "Preview $destination (pass -Apply to write)" }

# Stage beside the destination so a single directory rename publishes all files.
$id = '.pending-' + [guid]::NewGuid().ToString('N')
$stage = Join-Path $archive $id
$changes = @(
    foreach ($entry in $vendor) {
        $relative = "skills/$($entry.install_name)"
        $source = if ($Version -eq 'pre-formalecon') { Join-Path $CodexHome $relative } else { Join-Path $repoRoot $entry.source_path }
        Get-PersonalKitChanges -Source $source -Root $stage -Relative $relative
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
