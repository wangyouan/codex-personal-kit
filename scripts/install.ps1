#Requires -Version 7.0
param(
    [string]$CodexHome = (Join-Path $env:USERPROFILE '.codex'),
    [switch]$Apply,
    [switch]$DryRun,
    [switch]$SkipExternal,
    [switch]$RefreshExternal,
    [ValidateNotNullOrEmpty()][string[]]$SkillName,
    [ValidateSet('20261230-v1')][string]$ResearchProfile,
    [string]$ResearchPython
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'sync.ps1')
if ($Apply -and $DryRun) { throw 'Use either -Apply or -DryRun, not both.' }
if ($SkipExternal -and $RefreshExternal) { throw 'Use either -SkipExternal or -RefreshExternal.' }
$repoRoot = Split-Path -Parent $PSScriptRoot
$CodexHome = Resolve-PersonalKitHome $CodexHome $repoRoot
$manifest = @(Select-PersonalKitSkill $repoRoot $SkillName)
if ($ResearchProfile) {
    if ($manifest.Count -ne 1 -or $manifest[0].name -ne 'research-orchestrator') {
        throw 'Use -ResearchProfile with -SkillName research-orchestrator only.'
    }
    if (!$ResearchPython) {
        $ResearchPython = Join-Path $HOME 'anaconda3/envs/codex/python.exe'
        if (![IO.File]::Exists($ResearchPython)) { $ResearchPython = 'python' }
    }
    . (Join-Path $PSScriptRoot 'research-profile.ps1')
}
if (!$Apply) { Write-Host 'Install preview (pass -Apply to write)' }

function Get-PersonalKitCheckout {
    param($Entry, [string]$Directory)
    Assert-PersonalKitGitEnvironment
    $url = "https://github.com/$($Entry.source_repo).git"
    $checkout = Join-Path $Directory $Entry.install_name
    & git clone --quiet --filter=blob:none --no-checkout -- $url $checkout
    if ($LASTEXITCODE -ne 0) { throw "Could not clone $url" }
    & git -C $checkout fetch --quiet --depth 1 origin $Entry.source_ref
    if ($LASTEXITCODE -ne 0) { throw "Could not fetch $($Entry.source_ref) for $url" }
    & git -C $checkout checkout --quiet --detach FETCH_HEAD
    if ($LASTEXITCODE -ne 0) { throw "Could not check out $($Entry.source_ref) for $url" }
    $commit = & git -C $checkout rev-parse --verify HEAD
    if ($LASTEXITCODE -ne 0 -or !$commit -or
        ($Entry.source_ref -match '^[0-9a-f]{40}$' -and $commit -ne $Entry.source_ref)) {
        throw "Could not verify checkout of $url"
    }
    $source = [IO.Path]::GetFullPath((Join-Path $checkout $Entry.source_path))
    $skillFile = Join-Path $source 'SKILL.md'
    Assert-PersonalKitPath $skillFile
    # Check identity without requiring an upstream skill to use our metadata schema.
    $header = (Get-Content -LiteralPath $skillFile -Raw -Force) -split '(?m)^---\s*$', 3
    if ($header.Count -lt 3 -or $header[0].Trim() -or
        $header[1] -notmatch '(?m)^name:\s*["'']?([\w.-]+)["'']?\s*$' -or $Matches[1] -cne $Entry.name) {
        throw "Unexpected skill identity for $($Entry.name) in $skillFile"
    }
    Write-Host "[fetched] $($Entry.name) $commit"
    return $source
}

$downloadRoot = $null
try {
    $changes = @(
        foreach ($entry in $manifest) {
            $relative = "skills/$($entry.install_name)"
            if ($entry.mode -eq 'archive') {
                Write-Host "[archive] $($entry.name) (skipped)"
                continue
            }
            if ($entry.mode -eq 'external') {
                if ($SkipExternal) { continue }
                $target = Join-Path $CodexHome $relative
                Assert-PersonalKitPath $target
                if ((Test-Path -LiteralPath $target) -and !$RefreshExternal) {
                    $skillFile = Join-Path $target 'SKILL.md'
                    Assert-PersonalKitPath $skillFile
                    if (![IO.File]::Exists($skillFile) -or !(Get-Item -LiteralPath $skillFile -Force).Length) {
                        throw "Incomplete external skill: $target. Inspect it before using -RefreshExternal."
                    }
                    Write-Host "[present] $($entry.name) (installed ref unverified)"
                    continue
                }
                Write-Host "[external] $($entry.name) from $($entry.source_repo)@$($entry.source_ref)"
                if (!$Apply) {
                    Write-Host '  Offline preview. Exact file changes require fetching the source.'
                    continue
                }
                if (!$downloadRoot) {
                    $folder = 'personal-kit-' + [guid]::NewGuid().ToString('N')
                    $downloadRoot = Join-Path ([IO.Path]::GetTempPath()) $folder
                    [void][IO.Directory]::CreateDirectory($downloadRoot)
                }
                $source = Get-PersonalKitCheckout $entry $downloadRoot
            } else {
                $source = Join-Path $repoRoot $entry.source_path
            }
            Get-PersonalKitChanges -Source $source -Root $CodexHome -Relative $relative
        }
        if ($ResearchProfile) {
            if ($Apply) {
                $folder = 'personal-kit-' + [guid]::NewGuid().ToString('N')
                $downloadRoot = Join-Path ([IO.Path]::GetTempPath()) $folder
                Assert-PersonalKitPath $downloadRoot
                [void][IO.Directory]::CreateDirectory($downloadRoot)
            }
            Get-ResearchProfileChanges -Root $CodexHome -Version $ResearchProfile -Stage $downloadRoot -Python $ResearchPython
        }
        if (!$SkillName) {
            foreach ($relative in 'rules','memories/global') {
                $source = Join-Path $repoRoot $relative
                Get-PersonalKitChanges -Source $source -Root $CodexHome -Relative $relative -Merge
            }
        }
    )
    Invoke-PersonalKitChanges -Root $CodexHome -Changes $changes -Apply:$Apply
} finally {
    if ($downloadRoot -and [IO.Directory]::Exists($downloadRoot)) {
        Assert-PersonalKitPath $downloadRoot
        $resolved = (Resolve-Path -LiteralPath $downloadRoot).ProviderPath
        if ($resolved -ne (Join-Path ([IO.Path]::GetTempPath()) $folder)) { throw "Unexpected download path: $resolved" }
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}

foreach ($entry in $manifest) {
    if ($entry.mode -ne 'archive' -and !($SkipExternal -and $entry.mode -eq 'external') -and
        $entry.post_install -and $entry.post_install -ne 'none') {
        Write-Host "- $($entry.name): $($entry.post_install)"
    }
}
