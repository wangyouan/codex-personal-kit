"""Run one text-only CLI turn in a fresh directory. Usage checks are opt-in."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from text_endpoints import DEEPSEEK_MODEL, TruncatedReply, deepseek_token

AGY_MODELS = {
    "agy-claude": "claude-sonnet-5-5-low",
    "agy-gemini": "gemini-4-neon-low",
    "agy-neon": "gemini-4-neon-high",
    "agy-helium": "gemini-helium-high",
    **{f"agy-helium-{level}": f"gemini-helium-{level}" for level in ("low", "medium", "high", "xhigh")},
}
POOLS = {provider: "3p" if provider == "agy-claude" else "gemini" for provider in AGY_MODELS}
CODEBUDDY_MODELS = {
    "codebuddy": "minimax-m4",
    "codebuddy-glm": "glm-5.4",
    "codebuddy-free": "hy4flash-free",
    "codebuddy-kimi": "kimi-k3.1-pro",
}
DENY = ("read_file", "write_file", "read_url", "execute_url", "command", "unsandboxed", "mcp")
_QUOTA_CODES = {
    "402", "resource_exhausted", "quota_exceeded", "quota_exhausted", "insufficient_quota",
    "insufficient_balance", "insufficient_credits", "billing_hard_limit_reached",
}
_RATE_CODES = {"429", "rate_limit_exceeded", "rate_limit_error", "rate_limited", "too_many_requests"}
_MODEL_CODES = {"model_not_found", "model_unavailable", "model_not_available", "model_not_allowed"}
_QUOTA_MESSAGE = re.compile(
    r"(?:quota (?:exceeded|exhausted)|insufficient (?:quota|credits|balance)"
    r"|you (?:have exhausted your quota on this model|exceeded your current quota)"
    r"|(?:当前)?(?:模型|账户|免费)?(?:额度|配额|余额)(?:不足|已耗尽|已用尽|已超限))[.。]?", re.I
)
_RATE_MESSAGE = re.compile(
    r"(?:(?:api error|http)[: ]+429(?: too many requests)?|too many requests|rate limit exceeded)[.]?", re.I
)


def _trusted_file(path):
    if not path or not Path(path).is_absolute():
        return None
    resolved = Path(path).resolve()
    if resolved.parent == Path.cwd().resolve() or not resolved.is_file():
        return None
    return str(resolved)


def _find(name):
    # Windows may otherwise search the current project before PATH.
    return _trusted_file(shutil.which(name, mode=os.F_OK if os.name == "nt" else os.X_OK))


def _program(agy):
    if agy:
        path = _find("agy.exe" if os.name == "nt" else "agy")
        if not path and os.environ.get("LOCALAPPDATA"):
            path = _trusted_file(Path(os.environ["LOCALAPPDATA"]) / "agy/bin/agy.exe")
        if path:
            return [path]
    elif os.name == "nt":
        # Call the npm entry directly. Never interpolate a brief into cmd.exe.
        wrapper = _find("codebuddy.cmd")
        node = _find("node.exe")
        if wrapper and node:
            entry = Path(wrapper).parent / "node_modules/@tencent-ai/codebuddy-code/bin/codebuddy"
            if trusted := _trusted_file(entry):
                return [node, trusted]
    elif path := _find("codebuddy"):
        return [path]
    raise RuntimeError("unavailable")


def _run(agy, args, body, timeout, *, claude=False):
    # Keep unrelated API keys and the caller's project context out of CLI children.
    keep = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "PATH", "TEMP", "TMP", "TMPDIR",
            "HOME", "USERPROFILE", "USERNAME", "LOCALAPPDATA", "APPDATA", "PROGRAMFILES",
            "PROGRAMDATA", "LANG", "LC_ALL", "XDG_CONFIG_HOME", "XDG_DATA_HOME"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env.update(NO_COLOR="1", RESEARCH_WORKER="1")
    try:
        with tempfile.TemporaryDirectory(prefix="brief-") as folder:
            if claude:
                # Use the native installation, never a project or npm wrapper.
                executable = _trusted_file(Path.home() / ".local/bin" /
                                           ("claude.exe" if os.name == "nt" else "claude"))
                if not executable:
                    raise RuntimeError("unavailable")
                cmd = [executable, *args]
                deadline = time.monotonic() + timeout
                env.update(CLAUDE_CONFIG_DIR=folder, CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
                           NODE_USE_SYSTEM_CA="1", CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS="1",
                           CLAUDE_CODE_MAX_OUTPUT_TOKENS="2048", API_MAX_RETRIES="0",
                           ANTHROPIC_BASE_URL="https://api.deepseek.com/anthropic",
                           ANTHROPIC_MODEL=DEEPSEEK_MODEL, ANTHROPIC_DEFAULT_HAIKU_MODEL=DEEPSEEK_MODEL)
                env["ANTHROPIC_AUTH_TOKEN"] = deepseek_token(deadline)
                timeout = deadline - time.monotonic()
                if timeout <= 0:
                    raise RuntimeError("timeout")
            else:
                cmd = _program(agy) + args
            result = subprocess.run(cmd, cwd=folder, env=env, input=body.encode("utf-8"),
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=timeout, check=False)
        if len(result.stdout) > 8 * 1024 * 1024:
            raise TruncatedReply("response_size")
        return result.returncode, result.stdout.decode("utf-8-sig")
    except subprocess.TimeoutExpired:
        raise RuntimeError("timeout") from None
    except (OSError, UnicodeError):
        raise RuntimeError("failed") from None


def _windows(data, pool):
    groups = data["command"]["data"]["groups"]
    windows = {}
    for window in ("weekly", "5h"):
        matches = [(i, item) for i, group in enumerate(groups) for item in group["buckets"]
                   if item.get("id") == f"{pool}-{window}"]
        if len(matches) != 1:
            raise ValueError
        i, item = matches[0]
        if window == "weekly":
            group_index = i
        elif i != group_index:
            raise ValueError
        value = item["remaining_fraction"]
        disabled = item.get("disabled", False)
        if (item.get("window", window) != window or type(disabled) is not bool
                or type(value) not in (int, float) or not 0 <= value <= 1):
            raise ValueError
        windows[window] = {"remaining_fraction": value, "disabled": disabled}
    return windows


def read_quota():
    """Explicit diagnostics only. A single read covers all AGY pools."""
    try:
        rc, raw = _run(True, ["usage", "--json"], "", 35)
        data = json.loads(raw)
        if rc or data["status"] != "SUCCESS" or data["command"]["name"] != "usage":
            raise ValueError
        return data
    except (RuntimeError, ValueError, KeyError, TypeError):
        return "quota_unknown"


def check_quota(data, provider):
    try:
        windows = _windows(data, POOLS[provider])
    except (ValueError, KeyError, AttributeError, TypeError):
        return {"status": "quota_unknown"}
    blocked = any(w["disabled"] or not w["remaining_fraction"] for w in windows.values())
    return {"status": "quota" if blocked else "ready", "windows": windows}


def _parse_agy(raw, model):
    events = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if not events or events[-1]["event"] != "result":
        raise ValueError
    started = False
    for event in events[:-1]:
        if event["event"] == "init":
            continue
        step = event["step_update"]
        if (event["event"] != "step_update" or step.get("tool_name") or step.get("tool_info")
                or step.get("subagent_info") or step.get("step_type") not in
                ("user_input", "agent_response", "thinking", "planner_response")):
            raise RuntimeError("unexpected_step")
        started |= step.get("step_type") != "user_input"
        if _output_limited(step):
            raise TruncatedReply("output_limit", _output_count(step))
    result = events[-1]["result"]
    if _output_limited(result):
        raise TruncatedReply("output_limit", _output_count(result))
    if result["status"] == "ERROR":
        if started or result.get("response"):
            raise RuntimeError("failed")
        raise RuntimeError(_error_code(result))
    if result["status"] != "SUCCESS":
        raise RuntimeError("failed")
    # Only trust CLI metadata. Helium specifically requires the init handshake.
    initial = [e.get("init") or {} for e in events[:-1] if e["event"] == "init"]
    identity = initial if model.startswith("gemini-helium-") else initial + [result]
    if not any(x.get("model") == model for x in identity):
        raise RuntimeError("invalid")
    for item in initial + [result]:
        if item.get("model") not in (None, "", model):
            raise RuntimeError("invalid")
    return result["response"], result.get("usage"), _normal_stop(result)


def _error_code(result, error_text=None):
    """Only called for an explicit terminal CLI error, never a successful reply."""
    error = result.get("error")
    fields = [result.get(k) for k in ("error_code", "error_type", "code", "status_code")]
    message = result.get("error_message", error_text if error is None else None)
    if isinstance(error, dict):
        fields.extend(error.get(k) for k in ("code", "type", "status", "reason", "status_code"))
        message = error.get("message", message)
    elif error is not None:
        fields.append(error)
        message = error
    codes = {str(v).strip().lower() for v in fields if type(v) in (str, int)}
    if codes & {"401", "unauthenticated", "authentication_error", "invalid_api_key"}:
        return "auth"
    if codes & {"408", "504", "deadline_exceeded", "timeout", "request_timeout"}:
        return "timeout"
    if (codes & {"canceled", "cancelled", "internal_error", "permission_denied"}
            or any(re.fullmatch(r"5[0-9]{2}", code) for code in codes)):
        return "failed"
    if codes & _QUOTA_CODES:
        return "quota"
    if codes & _RATE_CODES:
        return "rate_limited"
    if codes & _MODEL_CODES:
        return "unavailable"
    # Do not reinterpret an unknown structured failure based on incidental text.
    if not isinstance(message, str) or codes - {message.strip().lower()}:
        return "failed"
    if _QUOTA_MESSAGE.fullmatch(message.strip()):
        return "quota"
    if _RATE_MESSAGE.fullmatch(message.strip()):
        return "rate_limited"
    return "failed"


def _parse_stream(raw, model):
    # Stream events expose the serving model, tool use and the terminal result
    # separately. Never interpret assistant text or reasoning as a status.
    events = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if sum(e.get("type") == "result" for e in events) != 1 or events[-1]["type"] != "result":
        raise ValueError
    answered = False
    confirmed = False
    message_id = None
    stopped = False
    for event in events[:-1]:
        message = event.get("message") or {}
        if event.get("type") not in ("system", "assistant", "user") or any(
            isinstance(block, dict) and block.get("type") not in ("text", "thinking", "redacted_thinking")
            for block in message.get("content", [])
        ):
            raise RuntimeError("unexpected_step")
        if event.get("type") == "user" and answered:
            raise TruncatedReply("continuation")
        if event.get("type") == "assistant":
            # Thinking and text may be separate events for the same message.
            if message.get("id"):
                if message_id is not None and message_id != message["id"]:
                    raise TruncatedReply("continuation")
                message_id = message["id"]
            if _output_limited(message) or _output_limited(event):
                raise TruncatedReply("output_limit", _output_count(events[-1], message, event))
            stopped |= _normal_stop(message, event)
            answered |= bool(message.get("content"))
            confirmed |= message.get("model") == model
        if event.get("model") not in (None, model) or message.get("model") not in (None, model):
            raise RuntimeError("invalid")
    result = events[-1]
    if _output_limited(result):
        raise TruncatedReply("output_limit", _output_count(result))
    if result.get("is_error") is True:
        # A turn limit or interruption can leave ordinary model text in result.
        if answered or result.get("subtype") not in (None, "success", "error", "error_during_execution"):
            raise RuntimeError("failed")
        raise RuntimeError(_error_code(result, result.get("result")))
    if result.get("is_error") is not False or result.get("subtype", "success") != "success":
        raise RuntimeError("failed")
    used = set(result.get("modelUsage") or {})
    if result.get("model") not in (None, model) or used - {model}:
        raise RuntimeError("invalid")
    if not (confirmed or model in used or result.get("model") == model):
        raise RuntimeError("invalid")
    return result["result"], result.get("usage"), _normal_stop(result) or stopped


def _normal_stop(*events):
    reasons = [event[key] for event in events for key in ("stop_reason", "finish_reason") if event.get(key)]
    if any(reason not in ("stop", "end_turn", "STOP") for reason in reasons):
        raise RuntimeError("failed")
    return bool(reasons)


def _output_limited(event):
    return any(event.get(k) in ("length", "max_tokens", "max_output_tokens")
               for k in ("stop_reason", "finish_reason"))


def _output_count(*events):
    for event in events:
        usage = event.get("usage")
        if isinstance(usage, dict) and type(usage.get("output_tokens")) is int:
            return usage["output_tokens"]


def request_cli(provider, model, prompt, timeout):
    if provider in AGY_MODELS and model == AGY_MODELS[provider]:
        settings = {"useG1Credits": False, "permissions": {"deny": [f"{x}(*)" for x in DENY]}}
        args = ["--model", model, "--mode", "plan", "--settings", json.dumps(settings),
                "--input-format", "stream-json", "--output-format", "stream-json",
                "--disable-slash-commands", "--print-timeout", f"{timeout}s"]
        body = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
        rc, raw = _run(True, args, body, timeout + 5)
    elif provider in CODEBUDDY_MODELS and model == CODEBUDDY_MODELS[provider]:
        args = ["-p", "--model", model, "--no-session-persistence", "--permission-mode", "plan",
                "--max-turns", "1", "--tools", "", "--strict-mcp-config", "--effort", "medium",
                "--output-format", "stream-json", "--verbose"]
        rc, raw = _run(False, args, prompt, timeout)
    elif provider == "claude-deepseek" and model == DEEPSEEK_MODEL:
        args = ["-p", "--bare", "--model", model, "--no-session-persistence", "--max-turns", "1",
                "--disable-slash-commands", "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                "--system-prompt", "Answer the provided brief only. No tools, files or delegation.",
                "--output-format", "stream-json", "--verbose"]
        rc, raw = _run(False, args, prompt, timeout, claude=True)
    else:
        raise RuntimeError("invalid")
    try:
        text, usage, stopped = _parse_agy(raw, model) if provider in POOLS else _parse_stream(raw, model)
        if rc or not isinstance(text, str) or not text.strip():
            raise ValueError
        result = {"text": text, "finish_reason_confirmed": stopped}
        for key in ("input_tokens", "output_tokens"):
            count = (usage or {}).get(key)
            result[key] = count if type(count) is int and count >= 0 else None
        return result
    except (AttributeError, TypeError, KeyError, ValueError, IndexError):
        raise RuntimeError("invalid") from None
