---
name: ugreen-nas-access
description: Access the user's UGREEN NAS (绿联云/绿联 NAS), DX4600PRO-DBE3, over existing Windows SMB shares. Use to locate research data, inspect task-relevant directories, or copy authorized files from this NAS; handles sandbox versus actual Windows user access and project-local processing paths.
---

# UGREEN NAS Access

Use the existing Windows SMB connection to this NAS. Start with the share and
subdirectory relevant to the user's task; SSH is unnecessary for ordinary SMB
file access. Resolve and verify the connection again when needed rather than
treating the recorded device information as a permanent guarantee.

## Verified Connection

On 2026-12-07, from the user's Windows computer on the same LAN:

- Host: `DX4600PRO-DBE3`, also resolved as `DX4600PRO-DBE3.local`.
- Observed IPv4 address: `192.168.31.80`; re-resolve before relying on it.
- The actual Windows user could enumerate shares and list these directories:
  `\\DX4600PRO-DBE3\BoardGenderDiversity`,
  `\\DX4600PRO-DBE3\TradeWar&CEOTurnover`, and
  `\\DX4600PRO-DBE3\USASpending`.
- The sandbox's initial `net view` failed with system error 5 (access denied).
  The same check succeeded in the authorized actual Windows user context,
  reusing existing SMB authentication without supplying a password.

This verified directory listing only: file contents, nested-directory
permissions and write access were not tested. Other shared folders exist;
inspect them only when relevant to the requested task.

## Access and Diagnostics

Use the latest installed `pwsh` and literal UNC paths. Do not depend on a
mapped drive letter being visible in every execution context. Quoted
`-LiteralPath` also handles spaces, ampersands and wildcard characters safely.

```powershell
Resolve-DnsName 'DX4600PRO-DBE3' -ErrorAction Stop |
    Select-Object Name, IPAddress, Type

# If share discovery is needed:
net view \\DX4600PRO-DBE3

# Replace with the share/subdirectory relevant to this task:
Get-ChildItem -LiteralPath '\\DX4600PRO-DBE3\BoardGenderDiversity' -ErrorAction Stop |
    Select-Object -First 8 Name, Length, LastWriteTime
```

- Prefer existing Windows authentication. Never print stored credentials,
  include passwords in commands, or ask the user to paste a password into chat.
- A sandbox access denial does not establish that the actual user lacks NAS
  credentials or permissions. Use the execution tool's normal permission
  mechanism to retry the same small read in the authorized Windows user context.
  This skill does not itself grant network or filesystem access.
- If access still fails, distinguish name resolution/network reachability from
  authentication and share/subdirectory permissions. Ask for the exact share
  path or for local Windows sign-in when needed. An IP-based UNC address can
  use a different Windows credential mapping; do not assume it is equivalent.
- Preserve existing sessions. Do not clear Windows credentials, disconnect SMB
  connections, change NAS permissions or enable SSH to fix a read failure
  without a task that authorizes that change.

## Research File Placement

Before processing, identify the project's NAS data path, local working path,
and any OneDrive archive path; read the applicable project `AGENTS.md`.

- NAS: read original datasets and task-relevant archives. A directory-location
  request authorizes inspection, not deletion, movement or bulk downloading.
- Local project workspace: default destination for cleaning, merging,
  generated data, regressions, trial outputs, caches and logs. Copy only the
  needed files or subsets, preserve original sources, and record source paths
  and versions. Check size and space before a large copy; use hashes when
  verifying the copied inputs is needed.
- OneDrive: keep important results, final documents, and key scripts,
  explanations and stage records needed for replication or handoff, according
  to project instructions. Do not send entire intermediate-output batches there.
- If the local workspace is unavailable or its location is unclear, report the
  missing path and resolve it before generating outputs. Do not use OneDrive
  or an arbitrary NAS folder as a temporary workspace.

Start with shallow listings or an existing data index. Avoid recursively
scanning the entire NAS, hashing all databases, or loading huge files merely
to locate data. Read headers or bounded samples when the task needs schema
inspection. Large computation can use an authorized local or server project
workspace; SMB availability does not authorize starting a remote job.

Report the actual UNC path and what was checked or copied. Keep device
credentials, mounted-drive state, datasets and runtime outputs outside this
skill. Another computer needs its own LAN/VPN route and Windows SMB login.
