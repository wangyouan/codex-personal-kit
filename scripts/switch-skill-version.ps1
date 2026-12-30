#Requires -Version 7.0
# Only switch complete installations between verified local snapshots.
param(
    [Parameter(Mandatory)][ValidateSet('v1.0.0','v1.1.0','v1.2.0-rc3','v1.2.0','v1.2.1-rc1','v1.2.1-rc2','v1.2.1-rc3','v1.2.1-rc4','v1.2.1-rc5','v1.2.1-rc6','v1.2.1-rc7','v1.2.1-rc8','v1.2.1-rc9','v1.2.1-rc10','pre-formalecon','formalecon','output-budget', IgnoreCase = $false)][string]$Version,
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
$manifest = @(Select-PersonalKitSkill $repoRoot)
$managed = @($manifest | Where-Object mode -eq 'vendor' | Select-Object -ExpandProperty install_name)
$legacy = @($manifest | Where-Object { $_.mode -eq 'archive' -and $_.install_name -like 'nsfc-*' } |
    Select-Object -ExpandProperty install_name)
$added = 'econ-fin-empirical','econ-fin-grants','econ-fin-research-design'
$candidate = @($managed | Where-Object { $_ -ne 'formal-econ-lean' })
$v11 = @($candidate | Where-Object { $_ -ne 'research-orchestrator' })
$releases = [ordered]@{
    'v1.0.0' = @($v11 | Where-Object { $_ -notin $added }) + $legacy
    'v1.1.0' = $v11
    'v1.2.0-rc3' = $candidate
    'pre-formalecon' = $candidate
    'formalecon' = $managed
    'v1.2.0' = $managed
    'v1.2.1-rc1' = $managed
    'v1.2.1-rc2' = $managed
    'v1.2.1-rc3' = $managed
    'v1.2.1-rc4' = $managed
    'v1.2.1-rc5' = $managed
    'v1.2.1-rc6' = $managed
    'v1.2.1-rc7' = $managed
    'v1.2.1-rc8' = $managed
    'v1.2.1-rc9' = $managed
    'v1.2.1-rc10' = $managed
}

Assert-KitSnapshotLayout (Join-Path $CodexHome 'archive/personal-kit')
# Keep commands in existing backup receipts usable without a second snapshot.
if ($Version -eq 'output-budget') { $Version = 'v1.2.0' }
if (!$Apply) { Write-Host "Preview $Version (pass -Apply to write)" }
$snapshots = @{}
foreach ($tag in $releases.Keys) {
    $base = Join-Path $CodexHome "archive/personal-kit/$tag"
    Assert-PersonalKitPath $base
    if ($tag -ne $Version -and !(Test-Path -LiteralPath $base)) { continue }
    $snapshots[$tag] = Read-KitSnapshot $base $tag $releases[$tag]
}

# Match the entire installation. A missing skill can look like an old release
# if each package is compared independently.
$current = @{}
foreach ($name in ($managed + $legacy)) {
    $files = Get-PersonalKitFiles -Path (Join-Path $CodexHome "skills/$name")
    foreach ($key in $files.psbase.Keys) { $current["$name/$key"] = $files[$key] }
}
$matchesRelease = @($snapshots.Keys | Where-Object { Test-KitFileMap $current $snapshots[$_].Files })
if (!$current.psbase.Count -and $Version -in 'v1.2.0-rc3','formalecon','v1.2.0','v1.2.1-rc1','v1.2.1-rc2','v1.2.1-rc3','v1.2.1-rc4','v1.2.1-rc5','v1.2.1-rc6','v1.2.1-rc7','v1.2.1-rc8','v1.2.1-rc9','v1.2.1-rc10') {
    $matchesRelease = @('empty')
} elseif (!$matchesRelease.Count) {
    throw "Local edits, mixed installation or missing source snapshot in $CodexHome. No changes made."
}
Write-Host "Installed: $($matchesRelease -join ', ') -> $Version"
if ($Version -notin 'v1.2.1-rc2','v1.2.1-rc3','v1.2.1-rc4','v1.2.1-rc5','v1.2.1-rc6','v1.2.1-rc7','v1.2.1-rc8','v1.2.1-rc9','v1.2.1-rc10') {
    Write-Warning ("Local configuration stays unchanged. If $Version does not support newer models or role lists, " +
        'restore the matching local backups of research-orchestrator.routine.json and research-orchestrator.json ' +
        'before delegating. Do not expand permissions.')
}
$to = $snapshots[$Version]
$paths = [Collections.Generic.SortedSet[string]]::new([StringComparer]::Ordinal)
foreach ($key in $current.psbase.Keys) { [void]$paths.Add($key) }
foreach ($key in $to.Files.psbase.Keys) {
    if ($current.ContainsKey($key) -and !$paths.Contains($key)) { throw "Path case mismatch: $key" }
    [void]$paths.Add($key)
}
$changes = @(
    foreach ($key in $paths) {
        $old = $current[$key]
        $new = $to.Files[$key]
        if ($old -eq $new) { continue }
        $target = Join-Path $CodexHome "skills/$key"
        Assert-PersonalKitPath $target
        if ([IO.Directory]::Exists($target)) { throw "Directory in the way of a file: $target" }
        $action = if (!$old) { 'add' } elseif (!$new) { 'delete' } else { 'modify' }
        Write-Host "[$action] skills/$key"
        [pscustomobject]@{
            Relative = "skills/$key"
            Source = Join-Path $to.Source $key
            Target = $target
            Old = $old
            New = $new
        }
    }
)
Invoke-PersonalKitChanges -Root $CodexHome -Changes $changes -Apply:$Apply
