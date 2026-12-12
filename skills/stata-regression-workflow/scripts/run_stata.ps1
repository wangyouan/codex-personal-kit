param(
    [Parameter(Mandatory = $true)][string]$DoFile,
    [string]$StataExe,
    [ValidateNotNullOrEmpty()][string]$WorkingDirectory = '.',
    [ValidateNotNullOrEmpty()][string]$SuccessMarker
)

$ErrorActionPreference = "Stop"

function Find-StataExe {
    if ($StataExe) { return $StataExe }
    if ($env:STATA_EXE) { return $env:STATA_EXE }

    foreach ($name in @("StataMP-64.exe", "StataSE-64.exe", "StataBE-64.exe", "stata-mp.exe", "stata-se.exe")) {
        $command = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue
        if ($command) { return $command.Source }
    }

    foreach ($root in @("C:\Program Files", "D:\Program Files", "C:\Stata", "D:\Stata")) {
        if (-not (Test-Path -LiteralPath $root)) { continue }
        $candidate = Get-ChildItem -LiteralPath $root -Depth 1 -File -Filter "Stata*.exe" -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^Stata(MP|SE|BE)?-?(64)?\.exe$' } |
            Select-Object -First 1
        if ($candidate) { return $candidate.FullName }
    }
    throw "Stata executable not found. Set STATA_EXE or pass -StataExe."
}

$driver = Get-Item -LiteralPath $DoFile
if ($driver -isnot [IO.FileInfo] -or $driver.Extension -ne '.do') { throw "Expected a .do file: $DoFile" }
$resolvedDo = $driver.FullName
$work = Get-Item -LiteralPath $WorkingDirectory
if ($work -isnot [IO.DirectoryInfo]) { throw "Expected a working directory: $WorkingDirectory" }
$workingDir = $work.FullName
$executable = Get-Item -LiteralPath (Find-StataExe)
if ($executable -isnot [IO.FileInfo] -or $executable.Extension -ne '.exe') { throw "Expected a Stata executable: $executable" }
$resolvedStata = $executable.FullName
if ($SuccessMarker -and ($SuccessMarker -match '[\r\n]' -or !$SuccessMarker.Trim())) {
    throw 'SuccessMarker must be a single non-blank line.'
}

$logPath = Join-Path $workingDir ([System.IO.Path]::GetFileNameWithoutExtension($resolvedDo) + ".log")
$previousLogWrite = if (Test-Path -LiteralPath $logPath -PathType Leaf) { (Get-Item -LiteralPath $logPath).LastWriteTimeUtc }

# Start-Process joins ArgumentList into one string; include literal quotes around the only do-file argument.
$batchArguments = '/e do "{0}"' -f $resolvedDo
$process = Start-Process -FilePath $resolvedStata -ArgumentList $batchArguments -WorkingDirectory $workingDir -Wait -PassThru -WindowStyle Hidden
if ($process.ExitCode -ne 0) { throw "Stata exited with code $($process.ExitCode). Check: $logPath" }
if (-not (Test-Path -LiteralPath $logPath -PathType Leaf)) { throw "Stata did not create the expected batch log: $logPath" }
$currentLog = Get-Item -LiteralPath $logPath
if ($currentLog.Length -eq 0 -or ($null -ne $previousLogWrite -and $currentLog.LastWriteTimeUtc -le $previousLogWrite)) {
    throw "Stata did not write a fresh batch log: $logPath"
}
$logText = Get-Content -LiteralPath $logPath -Raw
if ($logText -match '(?m)^\s*r\([1-9][0-9]*\);?\s*$') { throw "Stata log contains an r() error. Check: $logPath" }
# A logged command such as . display "DONE" does not establish that it ran.
if ($SuccessMarker -and ($logText -split "\n").Trim() -cnotcontains $SuccessMarker.Trim()) {
    throw "Stata success marker missing: $logPath"
}

Write-Output "Stata batch log checked: $logPath"
