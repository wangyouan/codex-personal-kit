function Get-PersonalKitManifest {
    param([Parameter(Mandatory = $true)][string]$Path)

    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Manifest not found: $Path"
    }

    $entries = @()
    $current = $null
    foreach ($rawLine in Get-Content -LiteralPath $Path) {
        $line = $rawLine.Trim()
        if (-not $line -or $line.StartsWith("#")) { continue }
        if ($line -eq "[[skill]]") {
            if ($null -ne $current) { $entries += [PSCustomObject]$current }
            $current = @{}
            continue
        }
        if ($null -eq $current) { continue }
        if ($line -match '^(?<key>[A-Za-z_]+)\s*=\s*"(?<value>.*)"\s*$') {
            if ($current.ContainsKey($Matches.key)) { throw "Duplicate manifest field: $($Matches.key)" }
            $current[$Matches.key] = $Matches.value
            continue
        }
        if ($line -match '^(?<key>[A-Za-z_]+)\s*=\s*(?<value>true|false)\s*$') {
            if ($current.ContainsKey($Matches.key)) { throw "Duplicate manifest field: $($Matches.key)" }
            $current[$Matches.key] = [System.Convert]::ToBoolean($Matches.value)
            continue
        }
        throw "Unsupported manifest line: $rawLine"
    }
    if ($null -ne $current) { $entries += [PSCustomObject]$current }
    # Both endpoints are case insensitive on Windows.
    $names = @{}
    $destinations = @{}
    $sources = @{}
    foreach ($entry in $entries) {
        foreach ($id in $entry.name, $entry.install_name) {
            if (!$id -or $id -notmatch '^[a-z0-9]([a-z0-9._-]*[a-z0-9])?$') {
                throw "Invalid skill name in manifest: $id"
            }
        }
        if ($names[$entry.name] -or $destinations[$entry.install_name]) {
            throw "Duplicate skill or installation name: $($entry.name)"
        }
        $names[$entry.name] = $true
        $destinations[$entry.install_name] = $true
        switch ($entry.mode) {
            'vendor' {
                if (!$entry.source_path -or $entry.source_path -notmatch '^skills/[a-z0-9][a-z0-9_-]*$' -or $sources[$entry.source_path]) {
                    throw "Invalid or duplicate vendor source: $($entry.source_path)"
                }
                $sources[$entry.source_path] = $true
            }
            'external' {
                if ($entry.source_repo -notmatch '^[\w-]+/[\w-][\w.-]*$' -or
                    $entry.source_ref -notmatch '^([0-9a-f]{40}|v?\d+(\.\d+)+([+-][\w.-]+)?)$' -or
                    $entry.source_path -notmatch '^(\.|[\w-]+(/[\w-]+)*)$') {
                    throw "Invalid external source or unpinned ref: $($entry.name)"
                }
            }
            'archive' { }
            default { throw "Invalid mode for $($entry.name)" }
        }
    }
    if (!$entries.Count) { throw "No skills found in $Path" }
    return $entries
}

function Select-PersonalKitSkill {
    param([string]$RepoRoot, [string[]]$SkillName)
    $entries = @(Get-PersonalKitManifest -Path (Join-Path $RepoRoot 'skills-manifest.toml'))
    if (!$SkillName) { return $entries }
    foreach ($name in $SkillName) {
        if ($name -notin $entries.name) { throw "Unknown skill name: $name" }
    }
    $entries | Where-Object { $_.name -in $SkillName }
}
