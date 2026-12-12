$ErrorActionPreference = 'Stop'
$tokens = $null
$parseErrors = $null
$path = Join-Path $PSScriptRoot 'run_stata.ps1'
$ast = [System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw 'Runner syntax errors' }
$patterns = @($ast.FindAll({ param($node) $node -is [System.Management.Automation.Language.BinaryExpressionAst] -and $node.Operator -eq 'Imatch' }, $true))
$namePattern = ($patterns | Where-Object { $_.Left.Extent.Text -eq '$_.Name' }).Right.Value
$errorPattern = ($patterns | Where-Object { $_.Left.Extent.Text -eq '$logText' }).Right.Value
foreach ($name in 'StataMP-64.exe','StataSE-64.exe','StataBE-64.exe','Stata.exe') {
    if ($name -notmatch $namePattern) { throw "Executable rejected: $name" }
}
foreach ($name in 'StataMP-64_old.exe','StataMP-64.exe.bak') {
    if ($name -match $namePattern) { throw "Backup executable accepted: $name" }
}
if ("r(199);`r`n" -notmatch $errorPattern) { throw 'Error not detected' }
if ('. display "r(199);"' -match $errorPattern) { throw 'Source text treated as an error' }
# Exercise batch execution without a Stata installation. Scope the process stub to this test.
& {
    $root = [IO.Directory]::CreateTempSubdirectory('stata-runner-test-').FullName
    try {
        $output = Join-Path $root 'run 结果'
        [void][IO.Directory]::CreateDirectory($output)
        $fixtureDo = Join-Path $root 'probe test.do'
        $fixtureExe = Join-Path $root 'StataMP-64.exe'
        $fixtureLog = Join-Path $output 'probe test.log'
        [IO.File]::WriteAllText($fixtureDo, 'display "DONE"')
        [IO.File]::WriteAllText($fixtureExe, 'stub')
        $options = @{ DoFile = $fixtureDo; StataExe = $fixtureExe; WorkingDirectory = $output }
        function Start-Process {
            param($FilePath, $ArgumentList, $WorkingDirectory, [switch]$Wait, [switch]$PassThru, $WindowStyle)
            if ($FilePath -ne $fixtureExe -or $ArgumentList -cne ('/e do "{0}"' -f $fixtureDo) -or
                $WorkingDirectory -ne $output -or !$Wait -or !$PassThru -or $WindowStyle -ne 'Hidden') {
                throw 'Unexpected process invocation'
            }
            if ($null -ne $fixtureText) {
                [IO.File]::WriteAllText($fixtureLog, $fixtureText)
            }
            [pscustomobject]@{ ExitCode = $fixtureExit }
        }
        function Assert-RunnerFailure([string]$Message) {
            try { & $path @options | Out-Null }
            catch {
                if (!$_.Exception.Message.Contains($Message)) { throw }
                return
            }
            throw "Expected failure containing $Message"
        }
        $fixtureText = $null
        $fixtureExit = 12
        Assert-RunnerFailure 'exited with code 12'
        $fixtureExit = 0
        Assert-RunnerFailure 'did not create'
        [IO.File]::WriteAllText($fixtureLog, 'DONE')
        Assert-RunnerFailure 'fresh batch log'
        $fixtureText = ''
        Assert-RunnerFailure 'fresh batch log'
        $fixtureText = "r(199);`r`nDONE"
        [IO.File]::SetLastWriteTimeUtc($fixtureLog, [datetime]::UtcNow.AddMinutes(-2))
        Assert-RunnerFailure 'r() error'
        $fixtureText = '. display "DONE"'
        $options.SuccessMarker = 'DONE'
        [IO.File]::SetLastWriteTimeUtc($fixtureLog, [datetime]::UtcNow.AddMinutes(-2))
        Assert-RunnerFailure 'success marker missing'
        $fixtureText = ". display `"r(199);`"`r`nr(0);`r`nDONE`r`n"
        [IO.File]::SetLastWriteTimeUtc($fixtureLog, [datetime]::UtcNow.AddMinutes(-2))
        & $path @options | Out-Null
        $options.WorkingDirectory = $fixtureDo
        Assert-RunnerFailure 'Expected a working directory'
        $options.DoFile = $output
        Assert-RunnerFailure 'Expected a .do file'
    } finally {
        $resolved = (Resolve-Path -LiteralPath $root).ProviderPath
        if ($resolved -ne $root -or [IO.Path]::GetDirectoryName($resolved) -ne [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -or
            [IO.Path]::GetFileName($resolved) -notlike 'stata-runner-test-*' -or (Get-Item -LiteralPath $resolved).LinkType) {
            throw 'Unexpected runner test directory'
        }
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
'Runner regression checks passed.'
