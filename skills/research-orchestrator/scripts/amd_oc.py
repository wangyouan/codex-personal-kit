"""Explicit public-brief handoff to the restricted AMD OpenCode launcher."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import delegate
from amd_result import JOB, SKILLS, complete

HOST = "wyaamd-server001"
SSH = ("ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
       "-o", "ConnectTimeout=10", "-o", "ForwardAgent=no", "-o", "ForwardX11=no",
       "-o", "ClearAllForwardings=yes", "user@172.16.10.68")
LAUNCHER = "/home/user/.local/bin/amd-oc"
GUARD = (
    'test "$(hostname)" = wyaamd-server001 && test "$(id -un)" = user && '
    'test "$(id -u)" = 1000 && test "$HOME" = /home/user && '
    'test -x /home/user/.local/bin/amd-oc && '
    'test "$(readlink -f /home/user/.local/bin/amd-oc)" = '
    '"$(readlink -f /home/user/.local/opt/amd-opencode/current/amd-oc)" && '
)
# These are downstream XMU identities, not a new pool of independent reviewers.
ROLES = {"code": ("xmu-m4",), "data": ("xmu-m4",), "writing": ("xmu-glm",),
         "bulk": ("xmu-deepseek", "xmu-kimi-flash"), "kimi": ("xmu-kimi-flash",),
         "campus": ("xmu",)}
SENSITIVE = re.compile(
    r"""(?i)(?:api[_ -]?key|access[_ -]?key|password|passwd|authorization|secret|token)["']?\s*[:=：]|PRIVATE KEY"""
    r"|sk-[\w-]{10,}|(?:/home/|/mnt/|/tmp/|(?a:\b[a-z]):[\\/]|\\\\)"
    r"|[/\\](?:databases?|frozen|sealed|private|原始库|原始数据|封存|冻结)[/\\]"
    r"|[/\\]amd-opencode[/\\](?:xmu|scnet)\.key\b"
    r"|(?a:\b(?:wrds|csmar|orbis|bvd)\b)|(?<![\w.+-])[\w.+-]+@[\w.-]+\.[a-z]{2,}"
    r"|(?a:\bbearer\s+)[a-z0-9._~+/=-]{8,}|://[^/\s:@]+:[^/\s@]+@"
    r"|gh[pousr]_[a-z0-9]{20,}|AKIA[A-Z0-9]{16}|(?:^|[/\\])\.(?:ssh|aws|gnupg|env|netrc)\b"
    r"|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]"
)


def ssh(command, data=b"", timeout=25):
    return subprocess.run([*SSH, GUARD + command], input=data, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=timeout, check=False)


def check_host(workspace=False):
    # The first connection never receives a brief. --help exits before job creation.
    mode = "workspace" if workspace else "run"
    result = ssh("hostname && " + LAUNCHER + " " + mode + " --help")
    first, _, help_text = result.stdout.partition(b"\n")
    return (result.returncode == 0 and first.strip() == HOST.encode()
            and mode.encode() in help_text and b"--cleared-public" in help_text
            and (workspace or all(re.search(rb"\b" + role.encode() + rb"\b", help_text)
                                  for role in ROLES)))


def check_text(text, *, workspace=False):
    if not isinstance(text, str) or delegate._CREDENTIAL.search(text) or SENSITIVE.search(text):
        raise ValueError
    # Short briefs reject all /data/ occurrences. Workspace source may mention
    # src/data/foo.py or the synthetic /data/example placeholder. Always block
    # known server mounts, even immediately after Chinese prose.
    if re.search(r"(?i)/data/", text):
        if (not workspace
                or re.search(r"""(?<![\w.-])(?i:/data/)(?!example(?:/|$|[\s'"，。)\]]))""", text)
                or re.search(r"(?i)/data/(?:disk\d+|raw|private|原库|credentials?|backups?)(?:[/\\]|\b)", text)
                or re.search(r"""(?:^|[/\\\s'"])\.\.(?:[/\\]|$|[\s'"])""", text)):
            raise ValueError
    delegate._reject_account_prefix(text.lstrip())


def brief_bytes(path):
    if path == "-":
        if sys.stdin.isatty():
            raise ValueError
        raw = sys.stdin.buffer.read(32004)
    else:
        with open(path, "rb") as f:
            raw = f.read(32004)
    # The launcher reads just 8001 characters, then strips whitespace.
    text = raw.decode("utf-8-sig")
    if not text.strip() or len(text) > 8000:
        raise ValueError
    check_text(text)
    return text.encode("utf-8")


def attempts(raw, providers):
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if not 1 <= len(rows) <= len(providers):
        raise ValueError
    for i, row in enumerate(rows):
        if (not isinstance(row, dict) or not JOB.fullmatch(row.get("job", ""))
                or row.get("mode") != "run" or row.get("model") != delegate.MODELS[providers[i]]):
            raise ValueError
    if len(rows) == 2:
        first, last = rows
        if (first["job"] == last["job"] or first["passed"] is not False
                or first["http"] not in ([402], [429])
                or first["error"] != "http_" + str(first["http"][0]) or first["finish"]):
            raise ValueError
    return rows


def dispatch(args):
    if os.environ.get("RESEARCH_WORKER"):
        return {"status": "nested_worker_denied"}
    if args.check:
        return {"status": "checked" if check_host() else "host_or_launcher_failed"}
    providers = ROLES[args.role]
    try:
        _, disabled = delegate._preferences()
    except (OSError, ValueError, RecursionError):
        return {"status": "invalid_preferences"}
    if disabled.intersection(providers):
        return {"status": "provider_disabled"}
    report = {"scope": "public", "platform": "xmu", "transport": "amd-oc",
              "role": args.role, "candidates": list(providers)}
    if not args.apply:
        return dict(report, status="preview")
    if not args.cleared_public:
        return {"status": "public_clearance_required"}
    if not args.output or os.path.lexists(args.output) or not Path(args.output).parent.is_dir():
        return {"status": "new_output_required"}
    try:
        body = brief_bytes(args.input)
    except (OSError, ValueError, RecursionError):
        return {"status": "invalid_or_sensitive_brief"}
    if not check_host():
        return {"status": "host_or_launcher_failed"}
    # Only an argparse choice enters the remote command. Never forward a local path.
    command = f"exec {LAUNCHER} run {args.role} --cleared-public"
    try:
        run = ssh(command, body, 480 if args.role == "bulk" else 245)
        rows = attempts(run.stdout, providers)
        last = rows[-1]
        report["jobs"] = [row["job"] for row in rows]
        if run.returncode or not complete(last):
            return dict(report, status="stopped")
        # Verify retained evidence on the server. Never transfer raw events or stderr.
        probe = Path(__file__).with_name("amd_result.py").read_bytes()
        read = ssh("exec /usr/bin/python3 -IB - " + last["job"], probe)
        if read.returncode:
            return dict(report, status="unverified_result")
        evidence = json.loads(read.stdout)
        answer = evidence["answer"]
        skills = evidence["skills"]
        if (not isinstance(skills, list) or any(not isinstance(s, str) or s not in SKILLS for s in skills)
                or evidence["result"] != last or not isinstance(answer, str) or not answer.strip()
                or "upstream_error" in answer.lower() or delegate._CREDENTIAL.search(answer)):
            return dict(report, status="unverified_result")
        report["skills"] = skills
    except (subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, IndexError, RecursionError):
        return dict(report, status="unconfirmed_do_not_resend")
    try:
        with open(args.output, "x", encoding="utf-8", newline="\n") as f:
            f.write(answer)
    except (OSError, ValueError):
        return dict(report, status="output_failed")
    provider = providers[len(rows) - 1]
    return dict(report, status="success", provider=provider, model=last["model"],
                family=delegate._model_family(provider), saved=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="SSH identity and restricted run help only")
    mode.add_argument("--apply", action="store_true")
    ap.add_argument("--role", choices=ROLES)
    ap.add_argument("--cleared-public", action="store_true", help="All content cleared for public XMU use")
    ap.add_argument("--input", default="-", help="UTF-8 file or stdin, max 8000 characters")
    ap.add_argument("--output", help="New local answer file")
    args = ap.parse_args(argv)
    if not args.check and not args.role:
        ap.error("choose --role or --check")
    try:
        result = dispatch(args)
    except (OSError, subprocess.SubprocessError):
        result = {"status": "host_or_launcher_failed"}
    print(json.dumps(result))
    return 0 if result["status"] in ("preview", "checked", "success") else 1


if __name__ == "__main__":
    sys.exit(main())
