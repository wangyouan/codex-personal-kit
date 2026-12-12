#Requires -Version 7.0
param(
    [Parameter(Mandatory = $true)][string[]]$Path
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'portable-files.ps1')

foreach ($root in $Path) {
    $resolved = (Get-Item -LiteralPath $root -Force).FullName
    if ([IO.File]::Exists($resolved)) {
        Assert-PersonalKitPath $resolved
        Assert-PersonalKitPortableFile ([IO.FileInfo]::new($resolved))
    } else {
        $null = Get-PersonalKitFiles -Path $resolved -CheckPortable
    }
}
Write-Output "Portable-content check passed for $($Path.Count) path(s)."
