#Requires -Version 7.0
# Optional installation overlay. The regular skill snapshot and export exclude both files.
function Merge-ResearchPreferences([string]$Path, [hashtable]$Order, [string]$Python) {
    $helper = Join-Path $PSScriptRoot 'research_profile.py'
    Assert-PersonalKitPath $helper
    $lines = ConvertTo-Json -InputObject $Order -Compress | & $Python -I -B -S -X utf8 $helper $Path
    if ($LASTEXITCODE -ne 0 -or !$lines) { throw 'Research profile validation failed.' }
    return ($lines -join "`n") + "`n"
}

function Merge-ResearchGuidance([string]$Text, [string]$Guidance) {
    $newline = if ($Text.Contains("`r`n")) { "`r`n" } else { "`n" }
    $block = $Guidance -replace '\r?\n', $newline
    if ($Text.Contains($block)) { return $Text }
    if ($Text.Contains('## 研究项目近期分工（')) {
        throw 'Existing research guidance differs. Reconcile local edits before installing.'
    }
    # Remove only the known obsolete instruction. Keep all other device rules verbatim.
    $old = '- 其他获准委派优先 AGY，厦大可作备用、专用任务或跨平台复核。中文写作优先由 Codex 完成。按本机角色偏好派发，遵守项目、资料和模型限制，保留独立复核要求。'
    $Text = $Text -creplace ('(?m)^' + [regex]::Escape($old) + '(?:\r?\n|$)'), ''
    if ($Text -and !$Text.EndsWith("`n")) { $Text += $newline }
    if ($Text) { $Text += $newline }
    return $Text + $block + $newline
}

function Get-ResearchProfileChanges([string]$Root, [string]$Version, [string]$Stage, [string]$Python) {
    $file = Join-Path $PSScriptRoot "../config/research-$Version.psd1"
    Assert-PersonalKitPath $file
    Assert-PersonalKitPortableFile ([IO.FileInfo]::new($file))
    $profile = Import-PowerShellDataFile -LiteralPath $file
    $rulePath = Join-Path $PSScriptRoot '../rules/scnet-incidents.md'
    Assert-PersonalKitPath $rulePath
    Assert-PersonalKitPortableFile ([IO.FileInfo]::new($rulePath))
    $rule = [IO.File]::ReadAllText($rulePath).TrimEnd()
    if (!$rule.StartsWith('## SCNet 故障分流（')) { throw 'Missing SCNet incident rule.' }
    if (Test-Path -LiteralPath (Join-Path $Root 'AGENTS.override.md')) {
        throw 'Review AGENTS.override.md locally before installing this profile.'
    }
    Write-Host "[research profile] $Version"
    $utf8 = [Text.UTF8Encoding]::new($false, $true)
    foreach ($name in 'research-orchestrator.json','AGENTS.md') {
        $path = Join-Path $Root $name
        Assert-PersonalKitPath $path
        $old = $null
        $text = ''
        if (Test-Path -LiteralPath $path) {
            $old = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
            $text = [IO.File]::ReadAllText($path, $utf8)
            if ($name -like '*.json' -and !$text.Trim()) { throw "Empty preferences: $path" }
        }
        $updated = if ($name -eq 'AGENTS.md') {
            $merged = Merge-ResearchGuidance $text $profile.Guidance
            $newline = if ($merged.Contains("`r`n")) { "`r`n" } else { "`n" }
            $block = $rule -replace '\r?\n', $newline
            if ($merged.Contains($block)) {
                $merged
            } elseif ($merged.Contains('## SCNet 故障分流（')) {
                throw 'Review local SCNet incident guidance before installing.'
            } else {
                $merged + $newline + $block + $newline
            }
        } else {
            Merge-ResearchPreferences $path $profile.Public $Python
        }
        Assert-PersonalKitFileState $path $old
        if ($updated -ceq $text) { Write-Host "[unchanged] $name"; continue }
        $action = if ($old) { 'modify' } else { 'add' }
        Write-Host "[$action] $name"
        $source = $null
        $hash = $null
        if ($Stage) {
            $source = Join-Path $Stage $name
            [IO.File]::WriteAllText($source, $updated, $utf8)
            $hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        }
        [pscustomobject]@{ Relative = $name; Source = $source; Target = $path; Old = $old; New = $hash }
    }
}
