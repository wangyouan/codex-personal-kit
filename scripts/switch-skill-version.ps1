#Requires -Version 7.0
# Switch the two local installations captured during the v1.1.0 migration.
param(
    [Parameter(Mandatory)][ValidateSet('v1.0.0','v1.1.0')][string]$Version,
    [string]$CodexHome = (Join-Path $env:USERPROFILE '.codex'),
    [switch]$Apply,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'sync.ps1')
if ($Apply -and $DryRun) { throw 'Use either -Apply or -DryRun, not both.' }
$repoRoot = Split-Path -Parent $PSScriptRoot
$CodexHome = Resolve-PersonalKitHome $CodexHome $repoRoot
$manifest = @(Select-PersonalKitSkill $repoRoot)
$managed = @($manifest | Where-Object mode -eq 'vendor' | Select-Object -ExpandProperty install_name)
$legacy = @($manifest | Where-Object { $_.mode -eq 'archive' -and $_.install_name -like 'nsfc-*' } |
    Select-Object -ExpandProperty install_name)
$added = 'econ-fin-empirical','econ-fin-grants','econ-fin-research-design'
$previous = @($managed | Where-Object { $_ -notin $added }) + $legacy

function Test-KitFileMap($Actual, $Expected) {
    if ($Actual.Count -ne $Expected.Count) { return $false }
    foreach ($key in $Actual.Keys) {
        if ($key -cnotin $Expected.Keys -or $Actual[$key] -ne $Expected[$key]) { return $false }
    }
    return $true
}

function Read-KitSnapshot([string]$Tag, [string[]]$Names) {
    $base = Join-Path $CodexHome "archive/personal-kit/$Tag"
    $receipt = Join-Path $base 'SHA256.json'
    Assert-PersonalKitPath $receipt
    if (![IO.File]::Exists($receipt)) { throw "Missing local snapshot receipt: $receipt" }
    $record = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json -AsHashtable
    $source = Join-Path $base 'skills'
    $files = Get-PersonalKitFiles -Path $source -CheckPortable
    if ($record.Version -cne $Tag -or $record.Files -isnot [Collections.IDictionary] -or
        !(Test-KitFileMap $files $record.Files)) { throw "Snapshot verification failed: $Tag" }

    # Only names in this release's manifest can become install targets.
    $packages = @{}
    foreach ($name in $Names) { $packages[$name] = @{} }
    foreach ($key in $files.Keys) {
        $name, $relative = $key -split '/', 2
        if ($name -cnotin $Names -or !$relative) { throw "Unexpected snapshot file: $Tag/$key" }
        $packages[$name][$relative] = $files[$key]
    }
    foreach ($name in $Names) {
        if ('SKILL.md' -cnotin $packages[$name].Keys -or
            !(Get-Item -LiteralPath (Join-Path $source "$name/SKILL.md")).Length) {
            throw "Missing or empty entry: $Tag/$name"
        }
    }
    return [pscustomobject]@{ Source = $source; Packages = $packages }
}

if (!$Apply) { Write-Host "Preview $Version (pass -Apply to write)" }
$old = Read-KitSnapshot 'v1.0.0' $previous
$new = Read-KitSnapshot 'v1.1.0' $managed
$from, $to = if ($Version -eq 'v1.0.0') { $new, $old } else { $old, $new }
$changes = @(
    foreach ($name in ($managed + $legacy)) {
        $dir = Join-Path $CodexHome "skills/$name"
        $current = Get-PersonalKitFiles -Path $dir
        $before = $from.Packages[$name] ?? @{}
        $after = $to.Packages[$name] ?? @{}
        if (Test-KitFileMap $current $after) { continue }
        if (!(Test-KitFileMap $current $before)) {
            throw "Local edits or incomplete installation in $dir. Compare both snapshots before switching."
        }
        # Use the hashes we just checked, including for backup and rollback.
        $paths = [Collections.Generic.SortedSet[string]]::new([StringComparer]::Ordinal)
        foreach ($key in $before.Keys) { [void]$paths.Add($key) }
        foreach ($key in $after.Keys) {
            if ($before.ContainsKey($key) -and !$paths.Contains($key)) { throw "Path case mismatch: $name/$key" }
            [void]$paths.Add($key)
        }
        foreach ($key in $paths) {
            if ($before[$key] -eq $after[$key]) { continue }
            $action = if (!$before[$key]) { 'add' } elseif (!$after[$key]) { 'delete' } else { 'modify' }
            Write-Host "[$action] skills/$name/$key"
            [pscustomobject]@{
                Relative = "skills/$name/$key"
                Source = Join-Path $to.Source "$name/$key"
                Target = Join-Path $dir $key
                Old = $before[$key]
                New = $after[$key]
            }
        }
    }
)
Invoke-PersonalKitChanges -Root $CodexHome -Changes $changes -Apply:$Apply
