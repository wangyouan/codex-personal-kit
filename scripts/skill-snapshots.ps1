#Requires -Version 7.0
. (Join-Path $PSScriptRoot 'sync.ps1')

function Assert-KitSnapshotLayout([string]$Archive) {
    $release = Join-Path $Archive 'v1.2.0'
    $old = Join-Path $Archive 'output-budget'
    Assert-PersonalKitPath $old
    Assert-PersonalKitPath $release
    if ((Test-Path -LiteralPath $old) -or
        ((Test-Path -LiteralPath $release) -and !(Test-Path -LiteralPath "$release/skills/formal-econ-lean"))) {
        throw 'Legacy snapshot names. Run scripts/migrate-v120-snapshots.ps1 for this Codex home before saving or switching.'
    }
}

function Test-KitFileMap($Actual, $Expected) {
    if ($Actual.psbase.Count -ne $Expected.psbase.Count) { return $false }
    foreach ($key in $Actual.psbase.Keys) {
        if ($key -cnotin $Expected.psbase.Keys -or $Expected[$key] -isnot [string] -or
            $Actual[$key] -ne $Expected[$key]) { return $false }
    }
    return $true
}

function Read-KitSnapshot([string]$Base, [string]$Tag, [string[]]$Names) {
    $receipt = Join-Path $Base 'SHA256.json'
    Assert-PersonalKitPath $receipt
    if (![IO.File]::Exists($receipt)) { throw "Missing local snapshot receipt: $receipt" }
    $record = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json -AsHashtable -NoEnumerate
    $source = Join-Path $Base 'skills'
    $files = Get-PersonalKitFiles -Path $source -CheckPortable
    if ($record -isnot [Collections.IDictionary] -or $record.Version -isnot [string] -or
        $record.Version -cne $Tag -or $record.Files -isnot [Collections.IDictionary] -or
        !(Test-KitFileMap $files $record.Files)) { throw "Snapshot verification failed: $Tag" }

    # The manifest limits install targets even if the receipt lists extra files.
    foreach ($key in $files.psbase.Keys) {
        $name, $relative = $key -split '/', 2
        if ($name -cnotin $Names -or !$relative) { throw "Unexpected snapshot file: $Tag/$key" }
    }
    foreach ($name in $Names) {
        if ("$name/SKILL.md" -cnotin $files.psbase.Keys -or
            !(Get-Item -LiteralPath (Join-Path $source "$name/SKILL.md") -Force).Length) {
            throw "Missing or empty entry: $Tag/$name"
        }
    }
    return [pscustomobject]@{ Source = $source; Files = $files }
}
