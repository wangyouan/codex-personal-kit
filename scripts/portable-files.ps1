# Shared by the standalone audit and both sync directions. Paths are absolute.
function Assert-PersonalKitPath {
    param([string]$Path)
    # An existing junction in an ancestor can redirect even a new file.
    for ($p = $Path; $p; $p = [IO.Path]::GetDirectoryName($p)) {
        if (!(Test-Path -LiteralPath $p)) { continue }
        $attributes = [IO.File]::GetAttributes($p)
        if ($attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Refusing a symbolic link or junction: $p"
        }
        if ($p -ne $Path -and !($attributes -band [IO.FileAttributes]::Directory)) {
            throw "Expected a directory at $p"
        }
    }
}

function Assert-PersonalKitPortableFile {
    param([IO.FileInfo]$File)
    $blockedName = '(^|[._-])(auth|credentials?|secrets?|tokens?)([._-]|$)|(^|\.)env($|\.)|\.sqlite($|[-.])|\.db$'
    # This one shipped reference documents discovery. Still scan its contents.
    if ($File.Name -match $blockedName -and
        $File.FullName -notmatch '[\\/]xmu-mail[\\/]references[\\/]credential-discovery\.md$') {
        throw "Non-portable file name detected: $($File.FullName)"
    }
    $key = '(JOPLIN_(API_)?TOKEN|XMU_MAIL_PASSWORD|XMU_TOKEN_API_KEY|DEEPSEEK_API_KEY|GEMINI_API_KEY|GOOGLE_API_KEY|OPENAI_API_KEY|ANTHROPIC_API_KEY|ANTHROPIC_AUTH_TOKEN)'
    $patterns = @(
        ('^\s*(?:export\s+|set\s+)?' + $key + '\s*='),
        ('^\s*\$env:' + $key + '\s*=(?!\s*\$)'),
        ('\b' + $key + '["'']?\s*[:=]\s*["''](?!<token>["''])[^"'']+'),
        '-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
        '\b[A-Z]:\\Users\\'
    )
    if (Select-String -LiteralPath $File.FullName -Pattern $patterns -Quiet) {
        throw "Non-portable content detected: $($File.FullName)"
    }
}

function Get-PersonalKitFiles {
    param([string]$Path, [switch]$CheckPortable, [switch]$Rules)
    $files = @{}
    Assert-PersonalKitPath $Path
    if (!(Test-Path -LiteralPath $Path)) { return $files }
    if (![IO.Directory]::Exists($Path)) { throw "Not a directory: $Path" }

    $pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $pending.Push([IO.DirectoryInfo]::new($Path))
    while ($pending.Count) {
        foreach ($item in $pending.Pop().EnumerateFileSystemInfos()) {
            $relative = [IO.Path]::GetRelativePath($Path, $item.FullName).Replace('\', '/')
            if ($Rules -and $relative -in 'machine-environment.md','local') { continue }
            if ($item.Name -in '.git','__pycache__','.pytest_cache','.mypy_cache','.ruff_cache',
                '.tmp','tmp','cache','.venv','venv','node_modules','dist','build','outputs','artifacts',
                'session','sessions','attachments','backups') { continue }
            if ($item.Name -match '\.(pyc|pyo|tmp|temp|swp|log|pkl|pt|onnx)$|^(\.DS_Store|desktop\.ini|thumbs\.db)$') { continue }
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "Refusing a symbolic link or junction: $($item.FullName)"
            }
            if ($item -is [IO.DirectoryInfo]) {
                $pending.Push($item)
                continue
            }
            if ($CheckPortable) { Assert-PersonalKitPortableFile $item }
            if ($files.ContainsKey($relative)) { throw "Duplicate path: $relative" }
            $files[$relative] = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash
        }
    }
    return $files
}
