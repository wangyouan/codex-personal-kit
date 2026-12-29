"""Preview or send a public, explicit file set to AMD OpenCode. Never apply a patch."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import amd_oc
import delegate

MIB = 1024 * 1024
PROVIDERS = {"mm-m4": "xmu-m4", "glm-5.4": "xmu-glm", "SCNet-Max": "scnet-max"}
JOB = re.compile(r"ws-[0-9a-f]{16}")
READ = {"read", "glob", "grep"}
EDIT = {"write", "edit", "shell"}
EXT = set("py pyi do ado mata r rmd jl m sh sql md txt log tex c cpp h hpp js ts rs go".split())
BLOCKED = re.compile(
    r"(?i)(?:^|[._-])(?:databases?|wrds|csmar|orbis|bvd|raw|frozen|archives?|backups?|sealed|"
    r"private|credentials?|passwords?|api[_-]?keys?|secrets?|tokens?|keys?|id_rsa|id_ed25519|"
    r"原库|原始库|原始数据|冻结|封存)(?:$|[._-])"
)
INVALID = (ValueError, KeyError, TypeError, RecursionError, OSError)


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def check_path(name, writable=False):
    # Mirror the launcher's portable subset. Never resolve a supplied name locally.
    parts = name.casefold().split("/")
    if (len(name) > 240 or len(parts) > 8 or "." not in parts[-1]
            or parts[-1].rsplit(".", 1)[1] not in EXT):
        raise ValueError
    for part in parts:
        if (not re.fullmatch(r"\w[\w.-]{0,95}", part) or part.endswith(".") or BLOCKED.search(part)
                or part in {"agents.md", "claude.md", "skill.md", "opencode.json"}):
            raise ValueError
    if writable and (parts[-1].endswith(".log") or {"log", "logs"}.intersection(parts[:-1])):
        raise ValueError


def request(path):
    if path == "-":
        if sys.stdin.isatty():
            raise ValueError
        raw = sys.stdin.buffer.read(2 * MIB + 1)
    else:
        with open(path, "rb") as stream:
            raw = stream.read(2 * MIB + 1)
    if len(raw) > 2 * MIB:
        raise ValueError
    req = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(req, dict) or req.keys() - {"project", "mode", "model", "prompt", "files", "resume", "long"}:
        raise ValueError
    req.setdefault("mode", "agent")
    req.setdefault("model", "mm-m4")
    req.setdefault("long", False)
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", req["project"])
            or req["mode"] not in ("agent", "diagnose") or req["model"] not in PROVIDERS
            or type(req["long"]) is not bool):
        raise ValueError
    if not isinstance(req["prompt"], str) or len(req["prompt"]) > 64000 or not req["prompt"].strip():
        raise ValueError
    amd_oc.check_text(req["prompt"], workspace=True)
    if "resume" in req and ("files" in req or not JOB.fullmatch(req["resume"])):
        raise ValueError
    files = req.get("files", {})
    if not isinstance(files, dict) or len(files) > 64:
        raise ValueError
    names = set()
    total = 0
    for name, content in files.items():
        check_path(name)
        if not isinstance(content, str):
            raise ValueError
        size = len(content.encode())
        total += size
        if size > MIB // 4 or total > MIB:
            raise ValueError
        amd_oc.check_text(content, workspace=True)
        key = name.casefold()
        if key in names or any(key.startswith(n + "/") or n.startswith(key + "/") for n in names):
            raise ValueError
        names.add(key)
    return req


def check_patch(diff):
    """Check server diff file boundaries, including creations and deletions."""
    if not diff:
        return
    if not diff.startswith("diff --git ") or not diff.endswith("\n"):
        raise ValueError
    seen = set()
    for block in re.split(r"(?m)^diff --git ", diff)[1:]:
        lines = block.split("\n")
        header = re.fullmatch(r"a/(\S+) b/\1", lines.pop(0))
        if not header or header[1].casefold() in seen:
            raise ValueError
        name = header[1]
        check_path(name, writable=True)
        seen.add(name.casefold())
        old, new = "a/" + name, "b/" + name
        if lines[0] == "new file mode 100644":
            old = "/dev/null"
            lines.pop(0)
        elif lines[0] == "deleted file mode 100644":
            new = "/dev/null"
            lines.pop(0)
        if lines == [""] and "/dev/null" in (old, new):
            continue  # Empty file created or removed.
        if (lines[:2] != ["--- " + old, "+++ " + new] or len(lines) < 4
                or not lines[2].startswith("@@ ")):
            raise ValueError
        remaining = [0, 0]
        for line in lines[2:-1]:
            hunk = re.fullmatch(r"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@", line)
            if hunk and not any(remaining):
                remaining = [int(count or 1) for count in hunk.groups()]
            elif line == r"\ No newline at end of file":
                continue
            elif line and line[0] in " +-":
                remaining[0] -= line[0] != "+"
                remaining[1] -= line[0] != "-"
            else:
                raise ValueError
        if any(remaining):
            raise ValueError


def verified(raw, req):
    if len(raw) > 8 * MIB:
        raise ValueError
    result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if (not isinstance(result, dict) or result["status"] != "success" or result["passed"] is not True
            or type(result.get("exit", 0)) is not int or result.get("exit", 0) or result.get("error")
            or result.get("resume", "") != req.get("resume", "")
            or not JOB.fullmatch(result["job"]) or result["job"] == req.get("resume")
            or any(result[key] != req[key] for key in ("project", "mode", "model"))
            or type(result["steps"]) is not int or not 1 <= result["steps"] <= 25):
        raise ValueError
    tools = result["tools"]
    allowed = READ | EDIT if req["mode"] == "agent" else READ
    if not isinstance(tools, list) or len(tools) > 64 or any(t not in allowed for t in tools):
        raise ValueError
    tests = result.get("tests", [])
    if not isinstance(tests, list) or len(tests) != tools.count("shell"):
        raise ValueError
    latest = {}
    for test in tests:
        if (not isinstance(test, dict) or set(test) != {"command", "exit"}
                or type(test["exit"]) is not int):
            raise ValueError
        command = re.fullmatch(r"amd-test (?:check|test) (\w[\w./-]*\.py)", test["command"])
        if not command:
            raise ValueError
        check_path(command[1], writable=True)
        latest[test["command"]] = test["exit"]
    # A syntax check or a different file cannot clear a previous failed test.
    if any(latest.values()):
        raise ValueError
    answer, diff = result["answer"], result["patch"]
    if (not isinstance(answer, str) or not answer.strip() or "upstream_error" in answer.lower()
            or not isinstance(diff, str) or (diff and not {"edit", "write"}.intersection(tools))
            or delegate._CREDENTIAL.search(answer + "\n" + diff)):
        raise ValueError
    check_patch(diff)
    keys = ("job", "project", "mode", "model", "steps", "tools", "answer", "patch", "status", "passed")
    return {**{k: result[k] for k in keys}, "tests": tests, "resume": req.get("resume", "")}


def stopped(raw, report):
    # Relay only known status codes. Neither ssh stderr nor a partial answer is safe to log.
    failure = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(failure, dict) or failure.get("passed") is not False:
        raise ValueError
    reason = failure.get("error")
    if reason in ("busy", "free-grant-missing", "free-grant-blocked", "unsafe-grant",
                  "request-refused", "unverified-model", "resume mismatch", "snapshot changed",
                  "snapshot checksum", "sensitive content", "agent-error", "unverified-test",
                  "agent-stopped", "tool-failed", "unfinished", "events-mismatch"):
        report["reason"] = reason
    if isinstance(failure.get("job"), str) and JOB.fullmatch(failure["job"]):
        report["job"] = failure["job"]
    return dict(report, status="stopped_do_not_resend")


def dispatch(args):
    if os.environ.get("RESEARCH_WORKER"):
        return {"status": "nested_worker_denied"}
    if args.check:
        return {"status": "checked" if amd_oc.check_host(workspace=True) else "host_or_launcher_failed"}
    if args.apply:
        if not args.cleared_public:
            return {"status": "public_clearance_required"}
        if not args.output or os.path.lexists(args.output) or not Path(args.output).parent.is_dir():
            return {"status": "new_output_required"}
    try:
        req = request(args.input)
        body = json.dumps(req, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
        if len(body) > 2 * MIB:
            raise ValueError
    except INVALID:
        return {"status": "invalid_or_sensitive_request"}
    try:
        _, disabled = delegate._preferences()
    except INVALID:
        return {"status": "invalid_preferences"}
    provider = PROVIDERS[req["model"]]
    if provider in disabled:
        return {"status": "provider_disabled"}
    free = req["model"] == "SCNet-Max"
    if free != args.scnet_free_only:
        return {"status": "model_and_free_only_mismatch"}
    report = dict(scope="public", transport="amd-oc", mode=req["mode"], model=req["model"],
                  platform="scnet" if free else "xmu", file_count=len(req.get("files", {})),
                  resume="resume" in req, long=req["long"])
    if not args.apply:
        return dict(report, status="preview")
    if not amd_oc.check_host(workspace=True):
        return dict(report, status="host_or_launcher_failed")
    try:
        run = amd_oc.ssh("exec " + amd_oc.LAUNCHER + " workspace --cleared-public", body, 960)
        if run.returncode:
            return stopped(run.stdout, report)
        result = verified(run.stdout, req)
    except INVALID + (subprocess.SubprocessError,):
        return dict(report, status="unconfirmed_do_not_resend")
    report.update(provider=provider, job=result["job"], steps=result["steps"], tools=result["tools"],
                  has_patch=bool(result["patch"]), tests_run=len(result["tests"]),
                  tests_failed=sum(t["exit"] != 0 for t in result["tests"]))
    if not free:
        report["family"] = delegate._model_family(provider)
    try:
        with open(args.output, "x", encoding="utf-8", newline="\n") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
    except (OSError, ValueError):
        return dict(report, status="output_failed")
    return dict(report, status="success", saved=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Only check SSH identity and workspace help")
    mode.add_argument("--apply", action="store_true")
    ap.add_argument("--input", default="-", help="Reviewed UTF-8 JSON file or stdin")
    ap.add_argument("--output", help="New local JSON file with answer, patch and test records")
    ap.add_argument("--cleared-public", action="store_true", help="All inputs cleared for public use")
    ap.add_argument("--scnet-free-only", action="store_true",
                    help="Required with model SCNet-Max, including on preview and resume. Free grant only. No fallback.")
    try:
        report = dispatch(ap.parse_args(argv))
    except (OSError, subprocess.SubprocessError):
        report = {"status": "host_or_launcher_failed"}
    print(json.dumps(report))
    return 0 if report["status"] in ("checked", "preview", "success") else 1


if __name__ == "__main__":
    sys.exit(main())
