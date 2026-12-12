#Requires -Version 7.0
. (Join-Path $PSScriptRoot 'manifest.ps1')
. (Join-Path $PSScriptRoot 'portable-files.ps1')

function Resolve-PersonalKitHome {
    param([string]$CodexHome, [string]$RepoRoot)
    if ([string]::IsNullOrWhiteSpace($CodexHome)) { throw 'CodexHome is empty.' }
    $root = [IO.Path]::TrimEndingDirectorySeparator($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($CodexHome))
    Assert-PersonalKitPath $root
    Assert-PersonalKitPath $RepoRoot
    if ($root -eq $RepoRoot -or $root -eq [IO.Path]::GetPathRoot($root)) {
        throw "Invalid Codex home: $root"
    }
    # A nested destination must never become part of the next source scan.
    foreach ($dir in 'skills', 'rules', 'memories', 'backups') {
        foreach ($pair in @(@($root, $RepoRoot), @($RepoRoot, $root))) {
            $base = Join-Path $pair[0] $dir
            if ($pair[1] -eq $base -or $pair[1].StartsWith($base + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
                throw "Overlapping sync roots: $root and $RepoRoot"
            }
        }
    }
    return $root
}

function Get-PersonalKitChanges {
    param([string]$Source, [string]$Root, [string]$Relative, [switch]$Merge)
    $target = Join-Path $Root $Relative
    $rules = $Relative -eq 'rules'
    $incoming = Get-PersonalKitFiles -Path $Source -CheckPortable -Rules:$rules
    if (!$Merge -and ('SKILL.md' -cnotin $incoming.Keys -or !(Get-Item -LiteralPath (Join-Path $Source 'SKILL.md') -Force).Length)) {
        throw "Missing or empty SKILL.md: $Source"
    }

    $current = Get-PersonalKitFiles -Path $target -Rules:$rules
    # Keep the exact spellings. A case-only rename can evade a case-sensitive
    # Git pathspec on a case-insensitive file system.
    $keys = [Collections.Generic.SortedSet[string]]::new([StringComparer]::Ordinal)
    foreach ($key in $incoming.Keys) { [void]$keys.Add($key) }
    foreach ($key in $current.Keys) {
        if ($incoming.ContainsKey($key) -and !$keys.Contains($key)) { throw "Path case mismatch: $Relative/$key" }
        if (!$Merge) { [void]$keys.Add($key) }
    }
    $count = 0
    foreach ($key in $keys) {
        $old = $current[$key]
        $new = $incoming[$key]
        if ($old -eq $new) { continue }
        $path = Join-Path $target $key
        if (!$old) { Assert-PersonalKitPath $path }
        if ([IO.Directory]::Exists($path)) { throw "Directory in the way of a file: $path" }
        if ($old) {
            # Never move an existing credential or machine-only file into a backup.
            Assert-PersonalKitPortableFile ([IO.FileInfo]::new($path))
        }
        $action = if (!$old) { 'add' } elseif (!$new) { 'delete' } else { 'modify' }
        $count++
        Write-Host "[$action] $Relative/$key"
        [pscustomobject]@{
            Relative = "$Relative/$key"
            Source = Join-Path $Source $key
            Target = $path
            Old = $old
            New = $new
        }
    }
    if (!$count) { Write-Host "[unchanged] $Relative" }
}

function Assert-PersonalKitGitEnvironment {
    foreach ($key in 'GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_COMMON_DIR','GIT_LITERAL_PATHSPECS') {
        if ([Environment]::GetEnvironmentVariable($key)) { throw "Cannot isolate Git with $key set." }
    }
}

function Assert-PersonalKitClean {
    param([string]$RepoRoot, [object[]]$Changes)
    # Limit Git's pathspec to files the plan would touch. A dirty file elsewhere
    # must not block exporting an unrelated skill. Never refresh the user's index.
    Assert-PersonalKitGitEnvironment
    $top = & git --no-optional-locks -C $RepoRoot rev-parse --show-toplevel
    if ($LASTEXITCODE -ne 0 -or !$top -or [IO.Path]::GetFullPath($top) -ne $RepoRoot) {
        throw "Cannot verify the Git work tree at $RepoRoot"
    }
    # Keep native command lines short even on Windows. Treat status as opaque,
    # including quoted non-ASCII names, renames, deletions and ignored files.
    $paths = @(foreach ($change in $Changes) { ":(literal,icase)$($change.Relative)" })
    $blocked = for ($i = 0; $i -lt $paths.Count; $i += 50) {
        $batch = $paths[$i..([Math]::Min($i + 49, $paths.Count - 1))]
        & git --no-optional-locks -C $RepoRoot status --porcelain=v1 --no-renames --untracked-files=all --ignored=matching -- @batch
        if ($LASTEXITCODE -ne 0) { throw 'Could not verify Git status. Export cancelled.' }
    }
    if ($blocked) { throw "Export would overwrite uncommitted or ignored files: $($blocked -join ', ')" }
}

function Assert-PersonalKitFileState {
    param([string]$Path, [string]$Expected)
    if ($Expected) {
        if (![IO.File]::Exists($Path) -or (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Expected) {
            throw "File changed or verification failed: $Path"
        }
    } elseif (Test-Path -LiteralPath $Path) {
        throw "Unexpected file or directory: $Path"
    }
}

function Copy-PersonalKitVerified {
    param([string]$Source, [string]$Target, [string]$Hash)
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Target))
    [IO.File]::Copy($Source, $Target, $false)
    Assert-PersonalKitFileState $Target $Hash
}

function Invoke-PersonalKitChanges {
    param([string]$Root, [object[]]$Changes, [switch]$Export, [switch]$Apply)
    Write-Host "Planned file changes: $($Changes.Count)"
    if (!$Changes.Count) { return }
    if ($Export) { Assert-PersonalKitClean $Root $Changes }
    if (!$Apply) { return }

    $id = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N')
    $backup = Join-Path $Root "backups/personal-kit/$id"
    $stage = Join-Path $Root ".personal-kit/$id"
    Assert-PersonalKitPath $backup
    Assert-PersonalKitPath $stage
    $done = [Collections.Generic.Stack[object]]::new()
    try {
        # All source and backup copies must match the preview hashes before
        # the first destination file changes. Never replace whole directories.
        foreach ($item in $Changes) {
            if ($item.New) {
                Assert-PersonalKitPath $item.Source
                Copy-PersonalKitVerified $item.Source (Join-Path $stage $item.Relative) $item.New
            }
            if ($item.Old) {
                Assert-PersonalKitPath $item.Target
                Copy-PersonalKitVerified $item.Target (Join-Path $backup $item.Relative) $item.Old
            }
        }
        if (Test-Path -LiteralPath $backup) { Write-Host "Original files: $backup" }
        if ($Export) { Assert-PersonalKitClean $Root $Changes }
        foreach ($item in $Changes) {
            Assert-PersonalKitPath $item.Target
            Assert-PersonalKitFileState $item.Target $item.Old
            if ($item.New) {
                [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($item.Target))
                [IO.File]::Move((Join-Path $stage $item.Relative), $item.Target, [bool]$item.Old)
            } else {
                [IO.File]::Delete($item.Target)
            }
            $done.Push($item)
            Assert-PersonalKitFileState $item.Target $item.New
        }
    } catch {
        $failure = $_
        while ($done.Count) {
            $item = $done.Pop()
            try {
                # Leave any concurrent edits in place for manual reconciliation.
                Assert-PersonalKitPath $item.Target
                Assert-PersonalKitFileState $item.Target $item.New
                if ($item.Old) {
                    $original = Join-Path $backup $item.Relative
                    Assert-PersonalKitFileState $original $item.Old
                    [IO.File]::Copy($original, $item.Target, [bool]$item.New)
                } else {
                    [IO.File]::Delete($item.Target)
                }
                Assert-PersonalKitFileState $item.Target $item.Old
            } catch {
                Write-Warning "Could not restore $($item.Target). Inspect $backup. $_"
            }
        }
        throw $failure
    } finally {
        if ([IO.Directory]::Exists($stage)) {
            Assert-PersonalKitPath $stage
            $resolved = (Resolve-Path -LiteralPath $stage).ProviderPath
            if ($resolved -ne (Join-Path $Root ".personal-kit/$id")) { throw "Unexpected staging path: $resolved" }
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
    }
}
