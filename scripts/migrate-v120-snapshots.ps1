#Requires -Version 7.0
# Rename old local snapshots only. No installation, checkout or Git tags are changed.
param(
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
$managed = @((Select-PersonalKitSkill $repoRoot | Where-Object mode -eq 'vendor').install_name)
if ('formal-econ-lean' -cnotin $managed) { throw 'Use the release manifest with formal-econ-lean.' }
$candidate = @($managed | Where-Object { $_ -ne 'formal-econ-lean' })
$moves = @()
foreach ($tag in 'v1.2.0-rc3','v1.2.0','output-budget') {
    $path = Join-Path $archive $tag
    Assert-PersonalKitPath $path
    if (!(Test-Path -LiteralPath $path)) { continue }
    $isCandidate = $tag -eq 'v1.2.0-rc3' -or
        ($tag -eq 'v1.2.0' -and !(Test-Path -LiteralPath "$path/skills/formal-econ-lean"))
    $names = if ($isCandidate) { $candidate } else { $managed }
    $source = Read-KitSnapshot $path $tag $names
    $target = if ($isCandidate) { 'v1.2.0-rc3' } else { 'v1.2.0' }
    if ($target -eq $tag) { continue }
    $dest = Join-Path $archive $target
    if ((Test-Path -LiteralPath $dest) -and $dest -notin $moves.Source) {
        throw "Snapshot name already occupied: $dest"
    }
    $moves += [pscustomobject]@{
        Old = $tag; New = $target; Source = $path; Destination = $dest
        Names = $names; Files = $source.Files; Receipt = (Get-FileHash -LiteralPath "$path/SHA256.json").Hash
    }
    Write-Host "$tag -> $target ($($source.Files.Count) files)"
}
Write-Host "Planned snapshot changes: $($moves.Count)"
if (!$Apply -or !$moves.Count) { return }

# Prepare both copies and verify them before vacating the shared v1.2.0 name.
$backup = Join-Path $CodexHome ('backups/personal-kit/v120-names-' + [guid]::NewGuid().ToString('N'))
Assert-PersonalKitPath $backup
if (Test-Path -LiteralPath $backup) { throw "Backup already exists: $backup" }
$stage = Join-Path $backup 'staging'
[void][IO.Directory]::CreateDirectory($stage)
Write-Host "Original snapshots: $backup"
foreach ($m in $moves) {
    $pending = Join-Path $stage $m.New
    foreach ($key in $m.Files.Keys) {
        $from = Join-Path $m.Source "skills/$key"
        $to = Join-Path $pending "skills/$key"
        Assert-PersonalKitPath $from
        Assert-PersonalKitPath $to
        Copy-PersonalKitVerified $from $to $m.Files[$key]
    }
    $record = Get-Content -LiteralPath "$($m.Source)/SHA256.json" -Raw | ConvertFrom-Json -AsHashtable
    $record.Version = $m.New
    $record | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath "$pending/SHA256.json" -Encoding utf8
    $check = Read-KitSnapshot $pending $m.New $m.Names
    if (!(Test-KitFileMap $check.Files $m.Files)) { throw "Staging mismatch: $pending" }
}

# Only move fixed snapshot names between verified directories under this Codex home.
function Move-KitSnapshotDirectory([string]$From, [string]$To) {
    foreach ($p in $From,$To) {
        Assert-PersonalKitPath $p
        $full = [IO.Path]::GetFullPath($p)
        if ([IO.Path]::GetDirectoryName($full) -notin $archive,$backup,$stage -or
            [IO.Path]::GetFileName($full) -notin 'v1.2.0','v1.2.0-rc3','output-budget') {
            throw "Unexpected snapshot path: $full"
        }
    }
    [IO.Directory]::Move($From, $To)
}
$undo = @()
try {
    foreach ($m in $moves) {
        $check = Read-KitSnapshot $m.Source $m.Old $m.Names
        Assert-PersonalKitFileState "$($m.Source)/SHA256.json" $m.Receipt
        if (!(Test-KitFileMap $check.Files $m.Files)) { throw "Snapshot changed: $($m.Old)" }
        $saved = Join-Path $backup $m.Old
        Move-KitSnapshotDirectory $m.Source $saved
        $undo = @(@{ From = $saved; To = $m.Source }) + $undo
    }
    foreach ($m in $moves) {
        $pending = Join-Path $stage $m.New
        Move-KitSnapshotDirectory $pending $m.Destination
        $undo = @(@{ From = $m.Destination; To = $pending }) + $undo
        $check = Read-KitSnapshot $m.Destination $m.New $m.Names
        if (!(Test-KitFileMap $check.Files $m.Files)) { throw "Final mismatch: $($m.New)" }
    }
} catch {
    foreach ($step in $undo) { Move-KitSnapshotDirectory @step }
    throw
}
