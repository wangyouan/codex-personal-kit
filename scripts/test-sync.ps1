#requires -Version 7.3
# Exercise the public commands against a disposable local clone and a fake Codex home.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$source = Split-Path -Parent $PSScriptRoot
foreach ($key in 'GIT_DIR', 'GIT_INDEX_FILE', 'GIT_WORK_TREE', 'GIT_COMMON_DIR') {
    if ([Environment]::GetEnvironmentVariable($key)) { throw "Unset $key before running the sync tests." }
}

function Assert-SyncTest([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Invoke-SyncTest([string]$Script, [string[]]$Options, [switch]$ExpectFailure) {
    $file = Join-Path $repo "scripts/$Script.ps1"
    $output = & pwsh -NoProfile -NonInteractive -File $file -CodexHome $fakeHome @Options 2>&1
    if (($LASTEXITCODE -ne 0) -ne $ExpectFailure.IsPresent) {
        throw "Unexpected exit $LASTEXITCODE from $Script $Options. $($output | Out-String)"
    }
}

function Set-SyncFixture([string]$Path, [string]$Value) {
    [void][IO.Directory]::CreateDirectory((Split-Path -Parent $Path))
    [IO.File]::WriteAllText($Path, $Value)
}

function Assert-SyncBackup([string]$Root, [string]$Relative, [string]$Original) {
    foreach ($run in Get-ChildItem -LiteralPath "$Root/backups/personal-kit" -Directory) {
        $path = Join-Path $run.FullName $Relative
        if ([IO.File]::Exists($path) -and [IO.File]::ReadAllText($path) -ceq $Original) { return }
    }
    throw "Missing original content in backup of $Relative"
}

$saved = @{}
foreach ($key in 'GIT_ALLOW_PROTOCOL', 'GIT_CONFIG_COUNT', 'GIT_CONFIG_KEY_0', 'GIT_CONFIG_VALUE_0',
                'CODEX_HOME', 'USERPROFILE', 'HOME', 'LOCALAPPDATA') {
    $saved[$key] = [Environment]::GetEnvironmentVariable($key)
}
$temp = [IO.Directory]::CreateTempSubdirectory('kit-sync-test-').FullName
try {
    $repo = Join-Path $temp 'test kit'
    $fakeHome = Join-Path $temp 'test profile/.codex'
    $env:GIT_ALLOW_PROTOCOL = 'file'
    & git clone --quiet --local --no-hardlinks -c "core.hooksPath=$temp/hooks" -- $source $repo
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create local fixture clone.' }
    $env:USERPROFILE = $env:HOME = Split-Path -Parent $fakeHome
    $env:CODEX_HOME = $fakeHome
    Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter '*.ps1' | Copy-Item -Destination "$repo/scripts" -Force
    Copy-Item -LiteralPath "$source/config/research-20261230-v1.psd1" -Destination "$repo/config" -Force
    Copy-Item -LiteralPath "$source/scripts/research_profile.py" -Destination "$repo/scripts" -Force
    Copy-Item -LiteralPath "$source/rules/scnet-incidents.md" -Destination "$repo/rules" -Force

    $skill = 'auto-mining-did'
    $brief = "skills/$skill/assets/trial-brief.md"
    $obsolete = "skills/$skill/references/search-contract.md"
    $mail = 'skills/xmu-mail/references/credential-discovery.md'
    $machine = 'rules/machine-environment.md'
    $single = @('-Apply', '-SkipExternal', '-SkillName', $skill)
    $full = @('-Apply', '-SkipExternal')
    $export = 'backup-from-codex'
    $initialBrief = [IO.File]::ReadAllText("$repo/$brief")
    $initialObsolete = [IO.File]::ReadAllText("$repo/$obsolete")
    $initialMail = [IO.File]::ReadAllText("$repo/$mail")
    $initialRule = [IO.File]::ReadAllText("$repo/rules/README.md")
    $initialMemory = [IO.File]::ReadAllText("$repo/memories/global/profile.md")

    # Single-skill install, then a cache-only difference.
    $ignored = @("skills/$skill/.tmp/sample.json", "skills/$skill/__pycache__/m.pyc", "skills/$skill/extra.pyo",
                 "skills/$skill/sessions/test.json", "skills/$skill/model.onnx")
    foreach ($relative in $ignored) { Set-SyncFixture "$repo/$relative" 'repo-only' }
    Invoke-SyncTest install @('-DryRun', '-SkipExternal')
    Assert-SyncTest (!(Test-Path -LiteralPath $fakeHome)) 'Preview created a Codex home.'
    Invoke-SyncTest install $single
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$brief") -ceq $initialBrief) 'Missing requested skill.'
    foreach ($relative in $ignored + @('rules', 'memories', 'skills/xmu-mail')) {
        Assert-SyncTest (!(Test-Path -LiteralPath "$fakeHome/$relative")) "Unexpected install of $relative"
    }
    Set-SyncFixture "$fakeHome/$($ignored[1])" 'local-cache'
    Invoke-SyncTest install $single
    $backups = Join-Path $fakeHome 'backups/personal-kit'
    Assert-SyncTest (!(Test-Path -LiteralPath $backups) -or !(Get-ChildItem -LiteralPath $backups -Force)) 'Cache triggered backup.'

    # Local research preferences share the install transaction only on explicit opt-in.
    $profilePython = Join-Path $HOME 'anaconda3/envs/codex/python.exe'
    if (![IO.File]::Exists($profilePython)) { $profilePython = 'python' }
    $profileArgs = @('-SkillName','research-orchestrator','-ResearchProfile','20261230-v1','-ResearchPython',$profilePython)
    $guidance = "$fakeHome/AGENTS.md"
    $preferences = "$fakeHome/research-orchestrator.json"
    $consent = "$fakeHome/research-orchestrator.routine.json"
    $before = '{"disabled":["xmu-m4"],"public":{"bulk":["xmu-kimi-flash"]}}'
    $allowed = '{"providers":["xmu-glm"]}'
    Set-SyncFixture $preferences $before
    Set-SyncFixture $guidance 'Preserve local instructions.'
    Set-SyncFixture $consent $allowed
    Invoke-SyncTest install ($profileArgs + '-DryRun')
    Assert-SyncTest ([IO.File]::ReadAllText($preferences) -ceq $before -and
        [IO.File]::ReadAllText($guidance) -ceq 'Preserve local instructions.') 'Profile preview wrote files.'
    Invoke-SyncTest install @('-ResearchProfile','20261230-v1','-Apply') -ExpectFailure
    Invoke-SyncTest install ($profileArgs + '-Apply')
    Assert-SyncBackup $fakeHome 'AGENTS.md' 'Preserve local instructions.'
    Assert-SyncBackup $fakeHome 'research-orchestrator.json' $before
    $current = Get-Content -LiteralPath $preferences -Raw | ConvertFrom-Json -AsHashtable
    Assert-SyncTest ($current.public.psbase.Count -eq 13 -and $current.public.code[0] -eq 'xmu-m4' -and
        ($current.disabled -join ',') -eq 'xmu-m4' -and ($current.public.bulk -join ',') -eq 'xmu-kimi-flash' -and
        [IO.File]::ReadAllText($guidance).StartsWith('Preserve local instructions.') -and
        [IO.File]::ReadAllText($consent) -ceq $allowed) 'Profile lost local restrictions or guidance.'
    $count = @(Get-ChildItem -LiteralPath $backups -Directory).Count
    Invoke-SyncTest install ($profileArgs + '-Apply')
    Assert-SyncTest (@(Get-ChildItem -LiteralPath $backups -Directory).Count -eq $count) 'Profile not idempotent.'
    $block = [IO.File]::ReadAllText("$repo/rules/scnet-incidents.md").TrimEnd()
    $installed = [IO.File]::ReadAllText($guidance)
    Assert-SyncTest ($installed.Contains($block)) 'Research profile omitted the shared incident rule.'
    $withoutRule = $installed.Substring(0, $installed.IndexOf($block)).TrimEnd() + "`n"
    Set-SyncFixture $guidance $withoutRule
    Invoke-SyncTest install ($profileArgs + '-Apply')
    Assert-SyncBackup $fakeHome 'AGENTS.md' $withoutRule
    Assert-SyncTest ([IO.File]::ReadAllText($guidance) -ceq $installed) 'Existing profile upgrade failed.'
    Set-SyncFixture $guidance ($withoutRule + '## SCNet 故障分流（local edits）')
    Invoke-SyncTest install ($profileArgs + '-Apply') -ExpectFailure
    Set-SyncFixture $guidance $installed
    Set-SyncFixture $preferences '{"public":{"code":["agy-helium"]}}'
    Invoke-SyncTest install ($profileArgs + '-Apply') -ExpectFailure
    foreach ($bad in '{"public":{"code":["xmu-m4","invalid"]}}','{"public":{"code":["xmu-m4","xmu-m4"]}}',
                     '{"disabled":["xmu-m4"],"disabled":[]}') {
        Set-SyncFixture $preferences $bad
        Invoke-SyncTest install ($profileArgs + '-Apply') -ExpectFailure
        Assert-SyncTest ([IO.File]::ReadAllText($preferences) -ceq $bad) 'Reactivated invalid preferences.'
    }
    Set-SyncFixture $preferences $before
    Set-SyncFixture $guidance '## 研究项目近期分工（local edits）'
    Invoke-SyncTest install ($profileArgs + '-Apply') -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText($preferences) -ceq $before) 'Partial profile installation.'

    # A dangerous late input must block the entire installation before the first update.
    Set-SyncFixture "$fakeHome/$brief" 'previous install'
    Set-SyncFixture "$repo/$mail" 'XMU_MAIL_PASSWORD=synthetic-test-value'
    Invoke-SyncTest install $full -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$brief") -ceq 'previous install') 'Partial installation.'
    Set-SyncFixture "$repo/$mail" $initialMail
    Invoke-SyncTest install $full
    Assert-SyncBackup $fakeHome $brief 'previous install'
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$($ignored[1])") -ceq 'local-cache') 'Lost destination cache.'
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$mail") -ceq $initialMail) 'Normal mail documentation was blocked.'
    foreach ($relative in 'skills/econ-fin-writing/.gitignore','skills/systematic-literature-review/scripts/.systematic-literature-review/cost/price_config.yaml') {
        Assert-SyncTest ([IO.File]::Exists("$fakeHome/$relative")) "Hidden asset skipped: $relative"
    }

    # Exercise rollback after writing a first file. On Windows, allow the
    # second file to be read/backed up but prevent its replacement.
    if ($IsWindows) {
        $first = "skills/$skill/SKILL.md"
        Set-SyncFixture "$fakeHome/$first" 'initial skill'
        Set-SyncFixture "$fakeHome/$brief" 'locked brief'
        $lock = [IO.File]::Open("$fakeHome/$brief", 'Open', 'Read', 'Read')
        try { Invoke-SyncTest install $single -ExpectFailure } finally { $lock.Dispose() }
        Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$first") -ceq 'initial skill') 'Rollback failed.'
        Assert-SyncBackup $fakeHome $first 'initial skill'
        Invoke-SyncTest install $single
    }

    # Export tests use the same clean Git baseline. Only the temporary clone is staged.
    Set-SyncFixture "$fakeHome/$machine" (Join-Path $env:USERPROFILE 'python.exe')
    Set-SyncFixture "$repo/.stignore" 'existing local change'
    $added = "skills/$skill/references/中文 [1].md"
    Set-SyncFixture "$fakeHome/$added" 'new reference'
    Set-SyncFixture "$fakeHome/rules/local/custom.md" 'local only'
    Set-SyncFixture "$repo/rules/only-in-repo.md" 'keep this rule'
    Set-SyncFixture "$fakeHome/skills/unmanaged/SKILL.md" 'local only'
    Set-SyncFixture "$fakeHome/$brief" 'new brief'
    Remove-Item -LiteralPath "$fakeHome/$obsolete"
    Set-SyncFixture "$fakeHome/rules/README.md" 'updated rule'
    Set-SyncFixture "$fakeHome/memories/global/profile.md" 'updated memory'
    Invoke-SyncTest $export @('-DryRun')
    Assert-SyncTest (![IO.File]::Exists("$repo/$added")) 'Export preview wrote a file.'
    Assert-SyncTest (![IO.Directory]::Exists("$repo/backups")) 'Preview created a backup.'
    Invoke-SyncTest $export @('-Apply', '-SkillName', 'xmu-mail')
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/rules/README.md") -ceq $initialRule) 'Unrequested rule export.'
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/memories/global/profile.md") -ceq $initialMemory) 'Unrequested memory export.'
    Set-SyncFixture "$fakeHome/$mail" 'JOPLIN_TOKEN=synthetic-test-value'
    Invoke-SyncTest $export @('-Apply') -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/$brief") -ceq $initialBrief) 'Partial export or preview wrote files.'
    Assert-SyncTest ([IO.File]::Exists("$repo/$obsolete")) 'File deleted before preflight passed.'
    Set-SyncFixture "$fakeHome/$mail" $initialMail
    Invoke-SyncTest $export @('-Apply')
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/.stignore") -ceq 'existing local change') 'Changed an unrelated file.'
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/$added") -ceq 'new reference') 'Missing new reference.'
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/$brief") -ceq 'new brief') 'Missing exported change.'
    Assert-SyncTest (![IO.File]::Exists("$repo/$obsolete")) 'Obsolete file not removed.'
    Assert-SyncTest (![IO.File]::Exists("$repo/$machine")) 'Machine-local rule exported.'
    Assert-SyncTest (![IO.File]::Exists("$repo/rules/local/custom.md")) 'Local-only rule exported.'
    Assert-SyncTest (![IO.Directory]::Exists("$repo/skills/unmanaged")) 'Unmanaged skill exported.'
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/rules/only-in-repo.md") -ceq 'keep this rule') 'Deleted unrelated rule.'
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/$($ignored[1])") -ceq 'repo-only') 'Repo cache overwritten.'
    Assert-SyncBackup $repo $brief $initialBrief
    Assert-SyncBackup $repo $obsolete $initialObsolete
    Assert-SyncBackup $repo 'rules/README.md' $initialRule
    Assert-SyncBackup $repo 'memories/global/profile.md' $initialMemory

    $mailOnly = @('-Apply', '-SkillName', 'xmu-mail')
    $draft = 'skills/xmu-mail/draft.md'
    Set-SyncFixture "$repo/$draft" 'untracked'
    Set-SyncFixture "$fakeHome/$draft" 'incoming'
    Invoke-SyncTest $export $mailOnly -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/$draft") -ceq 'untracked') 'Untracked work overwritten.'
    Remove-Item -LiteralPath "$repo/$draft", "$fakeHome/$draft"
    Remove-Item -LiteralPath "$repo/$mail"
    Invoke-SyncTest $export $mailOnly -ExpectFailure
    Assert-SyncTest (![IO.File]::Exists("$repo/$mail")) 'Undid a local deletion.'
    Set-SyncFixture "$repo/$mail" 'work in progress'
    Invoke-SyncTest $export $mailOnly -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/$mail") -ceq 'work in progress') 'Unstaged work overwritten.'
    & git -C $repo add -- $mail
    if ($LASTEXITCODE -ne 0) { throw 'Could not stage test fixture.' }
    Invoke-SyncTest $export $mailOnly -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$repo/$mail") -ceq 'work in progress') 'Staged work overwritten.'

    # Rewrite the dummy upstream to the temporary clone. No network protocol
    # is allowed. Use the existing commit, without creating a test commit.
    $env:GIT_CONFIG_COUNT = '1'
    $env:GIT_CONFIG_KEY_0 = "url.$(([uri]::new($repo)).AbsoluteUri).insteadOf"
    $env:GIT_CONFIG_VALUE_0 = 'https://github.com/example/fixture.git'
    $commit = & git -C $repo rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve fixture commit.' }
    $external = @"
[[skill]]
name = "get-review-theme"
install_name = "fixture"
mode = "external"
source_repo = "example/fixture"
source_ref = "$commit"
source_path = "skills/get-review-theme"
"@
    $file = "$fakeHome/skills/fixture/SKILL.md"
    Set-SyncFixture $file 'working external version'
    $refresh = @('-Apply', '-RefreshExternal', '-SkillName', 'get-review-theme')
    foreach ($invalid in 'skills/absent','skills/stata-runner','../outside') {
        Set-SyncFixture "$repo/skills-manifest.toml" ($external.Replace('skills/get-review-theme',$invalid))
        Invoke-SyncTest install $refresh -ExpectFailure
        Assert-SyncTest ([IO.File]::ReadAllText($file) -ceq 'working external version') 'Failed refresh lost existing skill.'
    }
    Set-SyncFixture "$repo/skills-manifest.toml" $external
    Invoke-SyncTest install $refresh
    Assert-SyncTest ([IO.File]::ReadAllText($file) -ceq [IO.File]::ReadAllText("$repo/skills/get-review-theme/SKILL.md")) 'External checkout differs.'
    Assert-SyncBackup $fakeHome 'skills/fixture/SKILL.md' 'working external version'

    # A separate mock installation starts with just the two previous snapshots.
    . (Join-Path $PSScriptRoot 'portable-files.ps1')
    $fakeHome = Join-Path $temp 'version test'
    $switch = 'switch-skill-version'
    $save = 'save-skill-version'
    $snapshot = Join-Path $fakeHome 'archive/personal-kit'
    $baseline = @('shared','amdserver-access','nsfc-old')
    $previous = @('shared','amdserver-access','econ-fin-empirical','econ-fin-grants','econ-fin-research-design')
    $latest = $previous + 'research-orchestrator'
    foreach ($name in $latest) { Set-SyncFixture "$repo/skills/$name/SKILL.md" "$name v1.2.0-rc3" }
    $rows = foreach ($name in $latest + 'nsfc-old') {
        $mode = if ($name -eq 'nsfc-old') { 'archive' } else { 'vendor' }
        '[[skill]]'
        'name = "{0}"' -f $name
        'install_name = "{0}"' -f $name
        'source_path = "skills/{0}"' -f $name
        'mode = "{0}"' -f $mode
    }
    Set-SyncFixture "$repo/skills-manifest.toml" (($rows + $external) -join [Environment]::NewLine)
    foreach ($tag in 'v1.0.0','v1.1.0') {
        $names = if ($tag -eq 'v1.0.0') { $baseline } else { $previous }
        foreach ($name in $names) { Set-SyncFixture "$snapshot/$tag/skills/$name/SKILL.md" "$name $tag" }
        $files = Get-PersonalKitFiles -Path "$snapshot/$tag/skills"
        $receipt = @{Version = $tag; Files = $files} | ConvertTo-Json -Depth 3
        Set-SyncFixture "$snapshot/$tag/SHA256.json" $receipt
    }
    Copy-Item -LiteralPath "$snapshot/v1.1.0/skills" -Destination "$fakeHome/skills" -Recurse
    $common = 'skills/shared/SKILL.md'
    $retired = "$fakeHome/skills/nsfc-old/SKILL.md"
    $fresh = "$fakeHome/skills/econ-fin-grants/SKILL.md"
    $orchestrator = 'skills/research-orchestrator/SKILL.md'
    $upgrade = @('-Version','v1.2.0-rc3','-Apply')
    Set-SyncFixture "$fakeHome/skills/.system/probe" 'untouched'
    Set-SyncFixture "$fakeHome/skills/fixture/SKILL.md" 'external'
    Set-SyncFixture "$fakeHome/skills/shared/cache/local" 'cache'
    Invoke-SyncTest $switch $upgrade -ExpectFailure
    Invoke-SyncTest $switch @('-Version','v1.0.0')
    Assert-SyncTest (![IO.File]::Exists($retired) -and [IO.File]::Exists($fresh)) 'Preview switched releases.'
    $revert = @('-Version','v1.0.0','-Apply')
    Set-SyncFixture $fresh 'local edit'
    Invoke-SyncTest $switch $revert -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText($fresh) -ceq 'local edit' -and
        [IO.File]::ReadAllText("$fakeHome/$common") -ceq 'shared v1.1.0') 'Partial switch on conflict.'
    Set-SyncFixture $fresh 'econ-fin-grants v1.1.0'
    Invoke-SyncTest $switch $revert
    Assert-SyncBackup $fakeHome $common 'shared v1.1.0'
    Assert-SyncTest ([IO.File]::Exists($retired) -and ![IO.File]::Exists($fresh)) 'Old entries not restored.'
    Invoke-SyncTest $switch @('-Version','v1.1.0','-Apply')
    Assert-SyncTest (![IO.File]::Exists($retired) -and [IO.File]::Exists($fresh) -and
        [IO.File]::ReadAllText("$fakeHome/skills/.system/probe") -ceq 'untouched') 'Failed round trip.'

    # Publish only portable vendor files from the working tree, without installing.
    Set-SyncFixture "$repo/skills/shared/cache/test" 'excluded'
    Set-SyncFixture "$repo/skills/shared/detail [1].md" 'extra'
    Invoke-SyncTest $save @('-Version','v1.2.0-rc3')
    Assert-SyncTest (!(Test-Path -LiteralPath "$snapshot/v1.2.0-rc3")) 'Preview wrote a snapshot.'
    foreach ($key in 'JOPLIN_TOKEN', 'XMU_TOKEN_API_KEY', 'DEEPSEEK_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY', 'OPENAI_API_KEY', 'ANTHROPIC_AUTH_TOKEN') {
        Set-SyncFixture "$repo/$orchestrator" ('$env:' + $key + '=synthetic-test-value')
        Invoke-SyncTest $save @('-Apply') -ExpectFailure
        Assert-SyncTest (!(Test-Path -LiteralPath "$snapshot/v1.2.0-rc3")) 'Unsafe snapshot published.'
    }
    Set-SyncFixture "$repo/$orchestrator" 'research-orchestrator v1.2.0-rc3'
    Invoke-SyncTest $save $upgrade
    Assert-SyncTest (![IO.File]::Exists("$fakeHome/$orchestrator") -and
        ![IO.File]::Exists("$snapshot/v1.2.0-rc3/skills/shared/cache/test") -and
        [IO.File]::Exists("$snapshot/v1.2.0-rc3/skills/shared/detail [1].md")) 'Incorrect snapshot scope.'
    Set-SyncFixture "$repo/$orchestrator" 'later revision'
    Invoke-SyncTest $save $upgrade -ExpectFailure

    # Even an individually valid file from a different release is a local edit.
    Set-SyncFixture $fresh 'econ-fin-grants v1.2.0-rc3'
    Invoke-SyncTest $switch $upgrade -ExpectFailure
    Assert-SyncTest (![IO.File]::Exists("$fakeHome/$orchestrator")) 'Mixed installation accepted.'
    Set-SyncFixture $fresh 'econ-fin-grants v1.1.0'
    $linkType = if ($IsWindows) { 'Junction' } else { 'SymbolicLink' }
    $link = "$fakeHome/skills/research-orchestrator"
    $null = New-Item -ItemType $linkType -Path $link -Target "$fakeHome/skills/.system"
    try { Invoke-SyncTest $switch $upgrade -ExpectFailure } finally { Remove-Item -LiteralPath $link }
    Assert-SyncTest (![IO.File]::Exists("$fakeHome/skills/.system/SKILL.md")) 'Followed an install link.'
    Invoke-SyncTest $switch $upgrade
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'research-orchestrator v1.2.0-rc3' -and
        [IO.File]::ReadAllText($fresh) -ceq 'econ-fin-grants v1.2.0-rc3') 'Wrong upgrade content.'
    Invoke-SyncTest $switch $revert
    Assert-SyncTest ([IO.File]::Exists($retired) -and ![IO.File]::Exists("$fakeHome/$orchestrator") -and
        ![IO.File]::Exists($fresh)) 'Direct rollback from v1.2.0-rc3 failed.'
    Invoke-SyncTest $switch $upgrade
    Invoke-SyncTest $switch @('-Version','v1.1.0','-Apply')
    Assert-SyncTest (![IO.File]::Exists("$fakeHome/$orchestrator") -and ![IO.File]::Exists($retired) -and
        [IO.File]::ReadAllText($fresh) -ceq 'econ-fin-grants v1.1.0' -and
        [IO.File]::ReadAllText("$fakeHome/skills/fixture/SKILL.md") -ceq 'external' -and
        [IO.File]::ReadAllText("$fakeHome/skills/shared/cache/local") -ceq 'cache') 'Failed v1.2.0-rc3 round trip.'
    $receipt = "$snapshot/v1.2.0-rc3/SHA256.json"
    $original = [IO.File]::ReadAllText($receipt)
    Set-SyncFixture $receipt ($original.Replace('v1.2.0-rc3','v1.1.0'))
    Invoke-SyncTest $switch $upgrade -ExpectFailure
    # Even a self-consistent receipt cannot expand the manifest's scope.
    $extra = "$snapshot/v1.2.0-rc3/skills/.system/SKILL.md"
    Set-SyncFixture $extra 'unexpected'
    $files = Get-PersonalKitFiles -Path "$snapshot/v1.2.0-rc3/skills"
    Set-SyncFixture $receipt (@{Version = 'v1.2.0-rc3'; Files = $files} | ConvertTo-Json -Depth 3)
    Invoke-SyncTest $switch $upgrade -ExpectFailure
    Assert-SyncTest (![IO.File]::Exists("$fakeHome/skills/.system/SKILL.md")) 'Snapshot extended install scope.'
    Remove-Item -LiteralPath $extra
    Set-SyncFixture $receipt $original
    Set-SyncFixture "$snapshot/v1.0.0/$common" 'bad snapshot'
    Invoke-SyncTest $switch $revert -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$common") -ceq 'shared v1.1.0') 'Bad snapshot applied.'

    $fakeHome = Join-Path $temp 'fresh version test'
    Invoke-SyncTest $save @('-DryRun')
    Assert-SyncTest (!(Test-Path -LiteralPath $fakeHome)) 'Preview created a Codex home.'
    Invoke-SyncTest $save $upgrade
    Invoke-SyncTest $switch $upgrade
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'later revision') 'Fresh install failed.'
    Invoke-SyncTest $switch $upgrade
    Assert-SyncTest (!(Test-Path -LiteralPath "$fakeHome/backups")) 'Repeated install changed files.'
    # The routing update postdates the first 26-skill snapshot. Capture what
    # was really installed, including edits absent from the current checkout.
    Set-SyncFixture "$fakeHome/$orchestrator" 'local routing update'
    Set-SyncFixture "$fakeHome/research-orchestrator.json" '{}'
    $formal = 'skills/formal-econ-lean/SKILL.md'
    Set-SyncFixture "$repo/$formal" 'formal verification'
    $rows += @('[[skill]]','name = "formal-econ-lean"','install_name = "formal-econ-lean"',
               'source_path = "skills/formal-econ-lean"','mode = "vendor"')
    Set-SyncFixture "$repo/skills-manifest.toml" (($rows + $external) -join [Environment]::NewLine)
    $pre = @('-Version','pre-formalecon','-Apply')
    $post = @('-Version','formalecon','-Apply')
    Invoke-SyncTest $save $pre
    Invoke-SyncTest $save $post
    Invoke-SyncTest $switch $post
    Assert-SyncTest ([IO.File]::Exists("$fakeHome/$formal")) 'Lean entry missing.'
    Set-SyncFixture "$fakeHome/$formal" 'local edit'
    Invoke-SyncTest $switch $pre -ExpectFailure
    Set-SyncFixture "$fakeHome/$formal" 'formal verification'
    Invoke-SyncTest $switch $pre
    Assert-SyncTest (![IO.File]::Exists("$fakeHome/$formal") -and
        [IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'local routing update' -and
        [IO.File]::ReadAllText("$fakeHome/research-orchestrator.json") -ceq '{}') 'Lost the actual pre-upgrade state.'
    Invoke-SyncTest $switch $upgrade
    Invoke-SyncTest $switch $post
    Set-SyncFixture "$repo/$orchestrator" 'long output budgets'
    $budget = @('-Version','v1.2.0','-Apply')
    Invoke-SyncTest $save $upgrade -ExpectFailure
    Invoke-SyncTest $save $budget
    Invoke-SyncTest $switch $budget
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'long output budgets') 'Budget switch failed.'
    Invoke-SyncTest $switch $post
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'later revision' -and
        [IO.File]::ReadAllText("$fakeHome/research-orchestrator.json") -ceq '{}') 'Budget rollback changed preferences or previous snapshot.'
    $routine = @('-Version','v1.2.1-rc1','-Apply')
    $policy = "$fakeHome/research-orchestrator.routine.json"
    Set-SyncFixture $policy '{"providers":["xmu-m4"]}'
    Set-SyncFixture "$repo/$orchestrator" 'independent review'
    Invoke-SyncTest $save $routine
    Invoke-SyncTest $switch $routine
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'independent review' -and
        ![IO.File]::Exists("$fakeHome/archive/personal-kit/v1.2.1-rc1/research-orchestrator.routine.json")) 'Routine snapshot mismatch.'
    Invoke-SyncTest $switch $budget
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'long output budgets' -and
        [IO.File]::ReadAllText($policy) -ceq '{"providers":["xmu-m4"]}') 'Rollback changed policy or stable snapshot.'

    # Save RC2 explicitly beside RC1. Neither version owns machine-local authorization or preferences.
    $flash = @('-Version','v1.2.1-rc2','-Apply')
    $preferences = "$fakeHome/research-orchestrator.json"
    $localOrder = '{"public":{"bulk":["xmu-kimi-flash"]}}'
    $localPolicy = '{"providers":["xmu-m4","xmu-kimi-flash"]}'
    Set-SyncFixture $preferences $localOrder
    Set-SyncFixture $policy $localPolicy
    Set-SyncFixture "$repo/$orchestrator" 'flash and cross-platform review'
    $rc2 = "$fakeHome/archive/personal-kit/v1.2.1-rc2"
    Invoke-SyncTest $save @('-Version','v1.2.1-rc2','-DryRun')
    Assert-SyncTest (!(Test-Path -LiteralPath $rc2)) 'RC2 preview wrote a snapshot.'
    Invoke-SyncTest $save $flash
    Assert-SyncTest ([IO.File]::ReadAllText("$rc2/$orchestrator") -ceq 'flash and cross-platform review' -and
        ![IO.File]::Exists("$rc2/research-orchestrator.routine.json") -and
        ![IO.File]::Exists("$rc2/research-orchestrator.json")) 'RC2 snapshot mismatch.'
    Set-SyncFixture "$repo/$orchestrator" 'unreleased edit'
    Invoke-SyncTest $save $routine -ExpectFailure
    Invoke-SyncTest $save $flash -ExpectFailure
    foreach ($tag in 'v1.2.1-rc1','v1.2.1-rc2','v1.2.1-rc1','v1.2.1-rc2') {
        Invoke-SyncTest $switch @('-Version',$tag,'-Apply')
        $expected = if ($tag -eq 'v1.2.1-rc1') { 'independent review' } else { 'flash and cross-platform review' }
        Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq $expected -and
            [IO.File]::ReadAllText($preferences) -ceq $localOrder -and
            [IO.File]::ReadAllText($policy) -ceq $localPolicy) "Incorrect content or altered local configuration for $tag."
    }
    # RC3 adds a file to an existing skill. Rollback must remove it without touching RC2 policy.
    $amd = 'skills/amdserver-access/references/fixture-opencode.md'
    $rc3 = "$fakeHome/archive/personal-kit/v1.2.1-rc3"
    $openCode = @('-Version','v1.2.1-rc3','-Apply')
    Set-SyncFixture "$repo/$amd" 'AMD controls'
    Set-SyncFixture "$repo/$orchestrator" 'OpenCode delegation'
    Invoke-SyncTest $save @('-Version','v1.2.1-rc3','-DryRun')
    Assert-SyncTest (!(Test-Path -LiteralPath $rc3)) 'RC3 preview wrote a snapshot.'
    Invoke-SyncTest $save $openCode
    Invoke-SyncTest $save $openCode -ExpectFailure
    Assert-SyncTest ([IO.File]::Exists("$rc3/$amd") -and ![IO.File]::Exists("$rc2/$amd") -and
        ![IO.File]::Exists("$rc3/research-orchestrator.routine.json") -and
        ![IO.File]::Exists("$rc3/research-orchestrator.json")) 'RC3 snapshot scope mismatch.'
    Invoke-SyncTest $switch $openCode
    Set-SyncFixture "$fakeHome/$amd" 'local edit'
    Invoke-SyncTest $switch $flash -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$amd") -ceq 'local edit' -and
        [IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'OpenCode delegation') 'RC2 rollback lost a local edit.'
    Set-SyncFixture "$fakeHome/$amd" 'AMD controls'

    # Keep prior snapshots immutable. Only the stable release uses the default save name.
    $expectedEntries = [ordered]@{
        'v1.2.1-rc2' = 'flash and cross-platform review'
        'v1.2.1-rc3' = 'OpenCode delegation'
        'v1.2.1-rc4' = 'Updated OpenCode delegation'
        'v1.2.1-rc5' = 'Default OpenCode delegation'
        'v1.2.1-rc6' = 'Free-only SCNet-Max selection'
        'v1.2.1-rc7' = 'Direct SCNet with model-specific free budgets'
        'v1.2.1-rc8' = 'Settle verified SCNet usage'
        'v1.2.1-rc9' = 'Isolate individual unresolved SCNet requests'
        'v1.2.1-rc10' = 'Resume SCNet batches by stable record ID'
        'v1.2.1-rc11' = 'OpenAI Responses and asynchronous Batch'
        'v1.3.0' = 'Controlled local OpenCode and campus models'
        'v1.3.1' = 'Proactive grant-only OpenAI routing'
    }
    $archive = "$fakeHome/archive/personal-kit"
    $previousTag = 'v1.2.1-rc3'
    $direct = 'skills/research-orchestrator/scripts/fixture_scnet.py'
    $directContents = @{
        'v1.2.1-rc7' = '# Direct SCNet'
        'v1.2.1-rc8' = '# Updated direct SCNet'
        'v1.2.1-rc9' = '# Per-request SCNet isolation'
        'v1.2.1-rc10' = '# Per-request SCNet isolation'
        'v1.2.1-rc11' = '# Per-request SCNet isolation'
        'v1.3.0' = '# Per-request SCNet isolation'
        'v1.3.1' = '# Per-request SCNet isolation'
    }
    $batchScript = 'skills/research-orchestrator/scripts/fixture_scnet_batch.py'
    $batchGuide = 'skills/research-orchestrator/references/fixture-scnet-batch.md'
    $openAIBatch = 'skills/research-orchestrator/scripts/fixture_openai_batch.py'
    $desktop = 'skills/research-orchestrator/scripts/fixture_local_opencode.py'
    $openAIFiles = @{
        'skills/research-orchestrator/scripts/fixture_openai_direct.py' = '# Responses worker'
        $openAIBatch = '# Asynchronous Batch worker'
        'skills/research-orchestrator/references/fixture-openai-api.md' = '# OpenAI API guide'
    }
    $projectRun = Join-Path $temp 'local research project/outputs/batch'
    Set-SyncFixture "$projectRun/progress.json" '{"a":"success","b":"started","c":"failed","d":"pending"}'
    Set-SyncFixture "$projectRun/a.json" '{"id":"a","answer":37}'
    Set-SyncFixture "$projectRun/openai.json" '{"id":"batch_fixture","status":"in_progress"}'
    $savedRun = Get-PersonalKitFiles -Path $projectRun
    # The grant files are per-device state, outside the managed Codex tree.
    $env:LOCALAPPDATA = Join-Path $env:USERPROFILE 'AppData/Local'
    $apiGrant = Join-Path $env:LOCALAPPDATA 'CodexResearch/openai-grant.json'
    $hostPin = Join-Path $env:LOCALAPPDATA 'CodexResearch/opencode-host.json'
    Set-SyncFixture $hostPin '{"fixture":"machine-local"}'
    Set-SyncFixture $apiGrant '{"fixture":"original"}'
    Set-SyncFixture "$fakeHome/auth.json" '{"fixture":"ChatGPT"}'
    $grants = Join-Path $env:LOCALAPPDATA 'SCNet'
    Set-SyncFixture "$grants/scnet-max.grant" 'max reserved'
    Set-SyncFixture "$grants/scnet-glm-flash.grant" 'flash reserved'
    Set-SyncFixture "$repo/$amd" 'Updated AMD controls'
    $trials = @($expectedEntries.Keys | Select-Object -Skip 2)
    foreach ($tag in $trials) {
        $receipt = "$archive/$previousTag/SHA256.json"
        $receiptHash = (Get-FileHash -LiteralPath $receipt).Hash
        $installedAmd = [IO.File]::ReadAllText("$fakeHome/$amd")
        Set-SyncFixture "$repo/$orchestrator" $expectedEntries[$tag]
        Invoke-SyncTest $save @('-Version',$previousTag,'-Apply') -ExpectFailure
        $options = @()
        if ($tag -ne $trials[-1]) { $options = @('-Version',$tag) }
        if ($directContents.ContainsKey($tag)) { Set-SyncFixture "$repo/$direct" $directContents[$tag] }
        if ($tag -eq 'v1.2.1-rc10') {
            Set-SyncFixture "$repo/$batchScript" '# Batch worker'
            Set-SyncFixture "$repo/$batchGuide" '# Resume by record ID'
        }
        if ($tag -eq 'v1.2.1-rc11') {
            foreach ($path in $openAIFiles.Keys) { Set-SyncFixture "$repo/$path" $openAIFiles[$path] }
        }
        if ($tag -eq 'v1.3.0') { Set-SyncFixture "$repo/$desktop" '# Controlled local OpenCode' }
        Invoke-SyncTest $save ($options + '-DryRun')
        Assert-SyncTest (!(Test-Path -LiteralPath "$archive/$tag")) "Preview wrote $tag."
        Invoke-SyncTest $save ($options + '-Apply')
        Assert-SyncTest ((Get-FileHash -LiteralPath $receipt).Hash -eq $receiptHash -and
            [IO.File]::ReadAllText("$fakeHome/$amd") -ceq $installedAmd -and
            [IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq $expectedEntries[$previousTag] -and
            [IO.File]::ReadAllText("$archive/$tag/$amd") -ceq 'Updated AMD controls' -and
            [IO.File]::Exists("$archive/$tag/$direct") -eq [IO.File]::Exists("$repo/$direct") -and
            [IO.File]::Exists("$archive/$tag/$batchScript") -eq [IO.File]::Exists("$repo/$batchScript") -and
            [IO.File]::Exists("$archive/$tag/$batchGuide") -eq [IO.File]::Exists("$repo/$batchGuide") -and
            [IO.File]::Exists("$archive/$tag/$desktop") -eq ($tag -in 'v1.3.0','v1.3.1') -and
            ![IO.File]::Exists("$archive/$tag/opencode-host.json") -and
            ![IO.File]::Exists("$archive/$tag/auth.json") -and
            ![IO.File]::Exists("$archive/$tag/openai-grant.json") -and
            !(Test-Path -LiteralPath "$archive/$tag/SCNet") -and
            ![IO.File]::Exists("$archive/$tag/research-orchestrator.routine.json") -and
            ![IO.File]::Exists("$archive/$tag/research-orchestrator.json")) "$tag changed $previousTag or included local configuration."
        foreach ($path in $openAIFiles.Keys) {
            Assert-SyncTest ([IO.File]::Exists("$archive/$tag/$path") -eq [IO.File]::Exists("$repo/$path")) "Wrong $path in snapshot $tag."
        }
        Invoke-SyncTest $switch @('-Version',$tag,'-Apply')
        $previousTag = $tag
    }
    Invoke-SyncTest $save @('-Version',$trials[-1],'-Apply') -ExpectFailure
    # A reservation made after the snapshots must survive a downgrade and re-upgrade.
    Set-SyncFixture "$grants/scnet-max.grant" 'active with one frozen reservation'
    Set-SyncFixture "$grants/scnet-glm-flash.grant" 'active with two frozen reservations'
    Set-SyncFixture $apiGrant '{"fixture":"updated"}'
    # Routing policy may change, but a local edit or a pause must survive a patch upgrade.
    $pause = Join-Path $env:LOCALAPPDATA 'CodexResearch/openai-grant.paused'
    Set-SyncFixture $pause 'paused'
    Set-SyncFixture "$fakeHome/$orchestrator" 'local routing edit'
    Invoke-SyncTest $switch @('-Version','v1.3.0','-Apply') -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'local routing edit') 'Patch rollback lost a routing edit.'
    Set-SyncFixture "$fakeHome/$orchestrator" $expectedEntries['v1.3.1']
    foreach ($tag in 'v1.3.0','v1.3.1') {
        Invoke-SyncTest $switch @('-Version',$tag,'-Apply')
        Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq $expectedEntries[$tag] -and
            [IO.File]::ReadAllText("$fakeHome/$desktop") -ceq '# Controlled local OpenCode' -and
            [IO.File]::ReadAllText($hostPin) -ceq '{"fixture":"machine-local"}' -and
            [IO.File]::ReadAllText($apiGrant) -ceq '{"fixture":"updated"}' -and
            [IO.File]::ReadAllText($pause) -ceq 'paused' -and
            [IO.File]::ReadAllText($preferences) -ceq $localOrder -and
            [IO.File]::ReadAllText($policy) -ceq $localPolicy) "$tag failed to preserve local authorization or pause state."
    }
    Set-SyncFixture "$fakeHome/$desktop" '# user edit'
    Invoke-SyncTest $switch @('-Version','v1.2.1-rc11','-Apply') -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$desktop") -ceq '# user edit') 'Rollback lost a local OpenCode edit.'
    Set-SyncFixture "$fakeHome/$desktop" '# Controlled local OpenCode'
    Invoke-SyncTest $switch @('-Version','v1.2.1-rc11','-Apply')
    Assert-SyncTest (![IO.File]::Exists("$fakeHome/$desktop") -and
        [IO.File]::Exists("$fakeHome/$openAIBatch")) 'RC11 rollback lost the OpenAI controller or kept the local OpenCode adapter.'
    Invoke-SyncTest $switch @('-Version','v1.3.0','-Apply')
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$desktop") -ceq '# Controlled local OpenCode' -and
        [IO.File]::ReadAllText($hostPin) -ceq '{"fixture":"machine-local"}') 'Stable upgrade changed host enrollment or missed the adapter.'
    Assert-SyncBackup $fakeHome $desktop '# Controlled local OpenCode'
    Set-SyncFixture "$fakeHome/$openAIBatch" '# local OpenAI batch edit'
    Invoke-SyncTest $switch @('-Version','v1.2.1-rc10','-Apply') -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$openAIBatch") -ceq '# local OpenAI batch edit') 'Rollback lost an OpenAI edit.'
    Set-SyncFixture "$fakeHome/$openAIBatch" $openAIFiles[$openAIBatch]
    Set-SyncFixture "$fakeHome/$batchScript" '# local batch edit'
    Invoke-SyncTest $switch @('-Version','v1.2.1-rc9','-Apply') -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$batchScript") -ceq '# local batch edit') 'Rollback removed a local batch edit.'
    Set-SyncFixture "$fakeHome/$batchScript" '# Batch worker'
    Set-SyncFixture "$fakeHome/$direct" '# local edit'
    Invoke-SyncTest $switch @('-Version','v1.2.1-rc8','-Apply') -ExpectFailure
    Invoke-SyncTest $switch @('-Version','v1.2.1-rc7','-Apply') -ExpectFailure
    Invoke-SyncTest $switch @('-Version','v1.2.1-rc6','-Apply') -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$direct") -ceq '# local edit') 'Rollback lost a local edit.'
    Set-SyncFixture "$fakeHome/$direct" $directContents[$trials[-1]]
    foreach ($rc in 10,11,9,10,9,8,9,8,7,6,5,4,3,2,3,4,5,6,7,8,9,10,11,2,5,2) {
        $tag = "v1.2.1-rc$rc"
        Invoke-SyncTest $switch @('-Version',$tag,'-Apply')
        $currentRun = Get-PersonalKitFiles -Path $projectRun
        Assert-SyncTest ($currentRun.Count -eq 3 -and
            $currentRun['openai.json'] -eq $savedRun['openai.json'] -and
            $currentRun['progress.json'] -eq $savedRun['progress.json'] -and
            $currentRun['a.json'] -eq $savedRun['a.json']) "$tag modified project progress or results."
        Assert-SyncTest ([IO.File]::ReadAllText($apiGrant) -ceq '{"fixture":"updated"}' -and
            [IO.File]::ReadAllText("$fakeHome/auth.json") -ceq '{"fixture":"ChatGPT"}') "$tag changed API authorization or login."
        foreach ($path in $openAIFiles.Keys) {
            Assert-SyncTest ([IO.File]::Exists("$fakeHome/$path") -eq ($rc -ge 11) -and
                ($rc -lt 11 -or [IO.File]::ReadAllText("$fakeHome/$path") -ceq $openAIFiles[$path])) "Incorrect $path for $tag."
        }
        Assert-SyncTest ([IO.File]::Exists("$fakeHome/$amd") -eq ($tag -ne 'v1.2.1-rc2') -and
            ![IO.File]::Exists("$fakeHome/$desktop") -and
            [IO.File]::Exists("$fakeHome/$batchScript") -eq ($rc -ge 10) -and
            [IO.File]::Exists("$fakeHome/$batchGuide") -eq ($rc -ge 10) -and
            [IO.File]::Exists("$fakeHome/$direct") -eq ($rc -ge 7) -and
            ($rc -lt 7 -or [IO.File]::ReadAllText("$fakeHome/$direct") -ceq $directContents[$tag]) -and
            [IO.File]::ReadAllText("$grants/scnet-max.grant") -ceq 'active with one frozen reservation' -and
            [IO.File]::ReadAllText("$grants/scnet-glm-flash.grant") -ceq 'active with two frozen reservations' -and
            [IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq $expectedEntries[$tag] -and
            [IO.File]::ReadAllText($preferences) -ceq $localOrder -and
            [IO.File]::ReadAllText($policy) -ceq $localPolicy) "Incorrect AMD controls or configuration for $tag."
    }
    Assert-SyncBackup $fakeHome $amd 'AMD controls'
    Assert-SyncBackup $fakeHome $amd 'Updated AMD controls'
    Assert-SyncBackup $fakeHome $batchScript '# Batch worker'
    Assert-SyncBackup $fakeHome $batchGuide '# Resume by record ID'
    foreach ($path in $openAIFiles.Keys) { Assert-SyncBackup $fakeHome $path $openAIFiles[$path] }
    foreach ($content in $directContents.Values) { Assert-SyncBackup $fakeHome $direct $content }
    $sourceHome = $fakeHome
    foreach ($tag in $expectedEntries.Keys) {
        $fakeHome = Join-Path $temp "fresh $tag"
        [void][IO.Directory]::CreateDirectory("$fakeHome/archive/personal-kit")
        Copy-Item -LiteralPath "$sourceHome/archive/personal-kit/$tag" -Destination "$fakeHome/archive/personal-kit/$tag" -Recurse
        Invoke-SyncTest $switch @('-Version',$tag,'-Apply')
        Assert-SyncTest ([IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq $expectedEntries[$tag] -and
            [IO.File]::Exists("$fakeHome/$direct") -eq [IO.File]::Exists("$archive/$tag/$direct") -and
            [IO.File]::Exists("$fakeHome/$batchScript") -eq [IO.File]::Exists("$archive/$tag/$batchScript") -and
            [IO.File]::Exists("$fakeHome/$batchGuide") -eq [IO.File]::Exists("$archive/$tag/$batchGuide") -and
            [IO.File]::Exists("$fakeHome/$desktop") -eq ($tag -in 'v1.3.0','v1.3.1') -and
            [IO.File]::ReadAllText($hostPin) -ceq '{"fixture":"machine-local"}' -and
            ![IO.File]::Exists("$fakeHome/auth.json") -and
            [IO.File]::ReadAllText($apiGrant) -ceq '{"fixture":"updated"}' -and
            !(Test-Path -LiteralPath "$fakeHome/SCNet") -and
            ![IO.File]::Exists("$fakeHome/research-orchestrator.routine.json") -and
            ![IO.File]::Exists("$fakeHome/research-orchestrator.json")) "Fresh install changed local authorization for $tag."
        foreach ($path in $openAIFiles.Keys) {
            Assert-SyncTest ([IO.File]::Exists("$fakeHome/$path") -eq [IO.File]::Exists("$archive/$tag/$path")) "Wrong $path in fresh install of $tag."
        }
    }

    # Recreate the old pair of snapshot names in a separate profile.
    $fakeHome = Join-Path $temp 'legacy version names'
    $snapshot = Join-Path $fakeHome 'archive/personal-kit'
    $migrate = 'migrate-v120-snapshots'
    [void][IO.Directory]::CreateDirectory($snapshot)
    foreach ($pair in @(@('v1.2.0-rc3','v1.2.0'), @('v1.2.0','output-budget'))) {
        $from,$to = $pair
        Copy-Item -LiteralPath "$sourceHome/archive/personal-kit/$from" -Destination "$snapshot/$to" -Recurse
        $receipt = "$snapshot/$to/SHA256.json"
        $record = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json -AsHashtable
        $record.Version = $to
        Set-SyncFixture $receipt ($record | ConvertTo-Json -Depth 3)
    }
    Copy-Item -LiteralPath "$snapshot/output-budget/skills" -Destination "$fakeHome/skills" -Recurse
    Invoke-SyncTest $switch $budget -ExpectFailure
    Invoke-SyncTest $migrate @('-DryRun')
    Assert-SyncTest (!(Test-Path -LiteralPath "$fakeHome/backups")) 'Migration preview made a backup.'
    Set-SyncFixture "$snapshot/output-budget/$formal" 'tampered'
    Invoke-SyncTest $migrate @('-Apply') -ExpectFailure
    Assert-SyncTest (!(Test-Path -LiteralPath "$snapshot/v1.2.0-rc3")) 'Partial migration on corrupt receipt.'
    Set-SyncFixture "$snapshot/output-budget/$formal" 'formal verification'
    Set-SyncFixture "$snapshot/v1.2.0-rc3/conflict" 'keep'
    Invoke-SyncTest $migrate @('-Apply') -ExpectFailure
    Assert-SyncTest ([IO.File]::ReadAllText("$snapshot/v1.2.0-rc3/conflict") -ceq 'keep') 'Migration overwrote a destination.'
    Remove-Item -LiteralPath "$snapshot/v1.2.0-rc3/conflict"
    [IO.Directory]::Delete("$snapshot/v1.2.0-rc3")
    Invoke-SyncTest $migrate @('-Apply')
    Invoke-SyncTest $migrate @('-Apply')
    $copies = @(Get-ChildItem -LiteralPath "$fakeHome/backups/personal-kit" -Directory)
    Assert-SyncTest ($copies.Count -eq 1 -and [IO.File]::Exists("$($copies[0].FullName)/output-budget/$formal") -and
        [IO.File]::Exists("$($copies[0].FullName)/v1.2.0/$orchestrator") -and
        !(Test-Path -LiteralPath "$snapshot/output-budget")) 'Migration failed to preserve originals.'
    Invoke-SyncTest $switch $upgrade
    Assert-SyncTest (![IO.File]::Exists("$fakeHome/$formal")) 'Candidate includes Lean.'
    Invoke-SyncTest $switch $budget
    Invoke-SyncTest $switch @('-Version','output-budget','-DryRun')
    Assert-SyncTest ([IO.File]::Exists("$fakeHome/$formal") -and
        [IO.File]::ReadAllText("$fakeHome/$orchestrator") -ceq 'long output budgets') 'Stable snapshot not restored.'
    Write-Output 'Sync integration tests passed.'
} finally {
    foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key, $saved[$key]) }
    $actual = (Resolve-Path -LiteralPath $temp).ProviderPath
    if ($actual -ne $temp -or (Split-Path -Leaf $actual) -notlike 'kit-sync-test-*') {
        throw "Unexpected test directory $actual"
    }
    Remove-Item -LiteralPath $actual -Recurse -Force
}
