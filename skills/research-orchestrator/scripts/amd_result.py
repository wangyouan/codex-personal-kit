"""Read one completed amd-oc run over SSH stdin. Never emit event contents."""

import json
from pathlib import Path
import re
import stat
import sys

JOB = re.compile(r"[0-9]{8}T[0-9]{6}[+-][0-9]{4}-[a-z0-9_]{8}")
SKILLS = {"research-execution", "data-quality", "task-status"}


def complete(result):
    return (set(result) == {"job", "mode", "model", "exit", "http", "error", "finish", "passed"}
            and result["mode"] == "run" and result["passed"] is True
            and type(result["exit"]) is int and result["exit"] == 0 and result["error"] == ""
            and result["finish"] == "stop" and isinstance(result["http"], list)
            and bool(result["http"]) and all(code == 200 for code in result["http"]))


def collect(root, job):
    if not JOB.fullmatch(job):
        raise ValueError
    base = root / job
    if base.resolve(strict=True) != base or not base.is_dir():
        raise ValueError

    def load(name, limit):
        path = base / name
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > limit:
            raise ValueError
        return path.read_text(encoding="utf-8")

    result = json.loads(load("result.json", 16384))
    if result["job"] != job or not complete(result):
        raise ValueError
    answer = load("answer.txt", 131072)
    parts, used = [], []
    started = stopped = False
    for line in load("events.jsonl", 8 * 1024 * 1024).split("\n"):
        if not line.strip():
            continue
        event = json.loads(line)
        kind = event["type"]
        if stopped or kind == "error":
            raise ValueError
        if kind == "step_start":
            if started:
                raise ValueError
            parts.clear()
            started = True
        elif not started:
            raise ValueError
        elif kind == "step_finish":
            reason = event["part"]["reason"]
            if reason not in ("stop", "tool-calls"):
                raise ValueError
            started, stopped = False, reason == "stop"
        elif kind == "text":
            parts.append(event["part"]["text"])
        elif kind == "tool_use":
            part = event["part"]
            state = part["state"]
            name = state["input"].get("name", state["input"].get("id"))
            if part["tool"] != "skill" or state["status"] != "completed" or name not in SKILLS:
                raise ValueError
            used.append(name)
    if not stopped or not answer.strip() or "".join(parts).strip() != answer.strip():
        raise ValueError
    return {"result": result, "skills": used, "answer": answer}


if __name__ == "__main__":
    try:
        print(json.dumps(collect(Path("/home/user/amd-oc-work"), sys.argv[1])))
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        sys.exit(1)
