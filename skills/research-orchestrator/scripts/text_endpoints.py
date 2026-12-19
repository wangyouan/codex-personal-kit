"""One non-streaming text request to a fixed endpoint. No retries or routing."""

import http.client
import json
import os
import re
import shutil
import subprocess
import time
from contextlib import closing
from pathlib import Path


OLLAMA_MODEL = "qwen3.5:9b-q4_K_M"
DEEPSEEK_MODEL = "deepseek-v4-pro"
XMU_MODEL = "glm-5.3-flash-local"
XMU_MODELS = {
    "xmu": XMU_MODEL,
    "xmu-m4": "mm-m4",
    "xmu-glm": "glm-5.4",
    "xmu-deepseek": "deepseek-v4.1-flash",
}
_XMU_OWNERS = {
    XMU_MODEL: "GLM",
    XMU_MODELS["xmu-m4"]: "minimax",
    XMU_MODELS["xmu-glm"]: "GLM",
    XMU_MODELS["xmu-deepseek"]: "DeepSeek",
}
_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_MAX_ERROR_BYTES = 16 * 1024
_QUOTA_CODES = {
    "402", "insufficient_quota", "insufficient_user_quota", "insufficient_token_quota",
    "insufficient_balance", "insufficient_funds", "quota_exceeded", "quota_exhausted",
    "user_quota_exceeded", "token_quota_exceeded", "billing_hard_limit_reached",
}
_RATE_CODES = {"429", "rate_limit_exceeded", "rate_limit_error", "rate_limited", "too_many_requests"}
_QUOTA_MESSAGE = re.compile(
    r"^(?:(?:当前)?(?:用户|令牌|账户|账号|预扣费)?(?:额度|余额|配额)(?:不足|已用尽|已耗尽|已超限)"
    r"|insufficient (?:quota|balance|funds)\b|you exceeded your current quota\b)", re.I
)
_ACCOUNT_QUOTA_MESSAGE = re.compile(
    r"^(?:(?:当前)?(?:用户|令牌|账户|账号)(?:额度|余额|配额)(?:不足|已用尽|已耗尽|已超限)"
    r"|you exceeded your current quota\b|insufficient (?:user|account|token) quota\b)", re.I
)
_THOUGHT = r"think(?:ing)?|analysis|reasoning(?:_content)?"
_LEADING_THOUGHT = re.compile(rf"^\s*<({_THOUGHT})\s*>.*?</\1\s*>\s*", re.I | re.S)
_THOUGHT_MARKER = re.compile(rf"</?(?:{_THOUGHT})\b|<\|(?:channel|begin_of_thought|end_of_thought)\|>", re.I)

# Only the static command enters argv. Import-Clixml uses the current Windows
# user's DPAPI context. Its sole result goes to a private pipe, never a console.
_CREDENTIAL_COMMAND = r"""
$ErrorActionPreference = 'Stop'
if (-not [Console]::IsOutputRedirected) { exit 1 }
$cred = Import-Clixml -LiteralPath (Join-Path $HOME '.gemini/config/local/xmu-token.credential.xml')
if ($cred -isnot [System.Management.Automation.PSCredential]) { exit 1 }
[Console]::Out.Write($cred.GetNetworkCredential().Password)
"""


class _Failure(Exception):
    """Only for internally assigned status codes."""


def _error_code(exc):
    if isinstance(exc, _Failure):
        return exc.args[0]
    if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
        return "timeout"
    if isinstance(exc, (OSError, http.client.HTTPException)):
        return "unavailable"
    if isinstance(exc, (ValueError, TypeError, AttributeError, IndexError, KeyError, OverflowError)):
        return "invalid"
    return "failed"


def _remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError
    return seconds


def _token(deadline, *, personal=False):
    token = os.environ.get("DEEPSEEK_API_KEY" if personal else "XMU_TOKEN_API_KEY", "").strip()
    if not token and os.name == "nt":
        # Resolve via PATH without Windows' implicit current-directory lookup.
        pwsh = shutil.which("pwsh.exe", mode=os.F_OK)
        cwd = Path.cwd()
        if (not pwsh or not Path(pwsh).is_absolute() or Path(pwsh).is_relative_to(cwd)
                or Path(pwsh).resolve().is_relative_to(cwd.resolve())):
            raise _Failure("unavailable")
        command = _CREDENTIAL_COMMAND
        if personal:
            command = command.replace("xmu-token.credential.xml", "deepseek.credential.xml")
        result = subprocess.run(
            [pwsh, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=_remaining(deadline), check=False,
        )
        if result.returncode == 0:
            token = result.stdout.decode("utf-8-sig").strip()
    if not token or not token.isascii() or not token.isprintable() or " " in token:
        raise _Failure("auth")
    return token


def deepseek_token(deadline):
    """Read the personal credential only, including for the isolated Claude CLI."""
    try:
        return _token(deadline, personal=True)
    except Exception as exc:
        code = _error_code(exc)
    raise RuntimeError(code)


def _http_error(status, posting):
    if status in (401, 403):
        return "auth"
    if status == 402:
        return "quota"
    if status == 429:
        return "rate_limited"
    if status in (408, 504):
        return "timeout"
    if status == 404 or (not posting and status >= 500):
        return "unavailable"
    if status in (400, 413, 422):
        return "invalid"
    return "failed"


def _xmu_error(data, status):
    # Inspect only an explicit error envelope, never a generated response.
    if "choices" in data or "data" in data:
        if status != 200 or data.get("error"):
            return "failed"
        return None
    error = data.get("error", data)
    if isinstance(error, dict):
        fields = (error.get("code"), error.get("type"))
        message = error.get("message") if "error" in data else None
    else:
        fields, message = (), error
    codes = {str(code).strip().lower() for code in fields if isinstance(code, (str, int))}
    if isinstance(error, str):
        codes.add(error.strip().lower())
    # When status and service error disagree, never retry a possibly delivered brief.
    if codes & {"401", "ip_not_allowed", "invalid_api_key", "unauthorized", "authentication_error"}:
        return "auth"
    if codes & {"408", "504", "timeout", "deadline_exceeded", "request_timeout"}:
        return "timeout"
    if codes & {"cancelled", "canceled", "internal_error", "permission_denied"} or any(
            re.fullmatch(r"5\d\d", code) for code in codes):
        return "failed"
    if status == 503:
        return "unavailable" if "no_provider" in codes else None
    if status == 403 and "model_not_allowed" in codes:
        return "unavailable"
    if codes & _QUOTA_CODES:
        return "quota"
    plain_message = message.strip() if isinstance(message, str) else ""
    if status == 429:
        # A bare 429 or generic upstream quota message is model-specific.
        if not codes - {"429", plain_message.lower()} and _ACCOUNT_QUOTA_MESSAGE.match(plain_message):
            return "quota"
        return "rate_limited"
    if codes & _RATE_CODES:
        return "rate_limited"
    if not codes - {plain_message.lower()} and _QUOTA_MESSAGE.match(plain_message):
        return "quota"
    return None


def _exchange(provider, path, deadline, payload=None):
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    # http.client does not use proxy settings or follow redirects.
    if provider == "ollama":
        conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=_remaining(deadline))
    elif provider == "deepseek-pro":
        headers["Authorization"] = "Bearer " + _token(deadline, personal=True)
        conn = http.client.HTTPSConnection("api.deepseek.com", timeout=_remaining(deadline))
    else:
        headers["Authorization"] = "Bearer " + _token(deadline)
        conn = http.client.HTTPSConnection("token.xmu.edu.cn", timeout=_remaining(deadline))
    posting = False
    try:
        with closing(conn):
            conn.set_debuglevel(0)
            conn.connect()
            conn.sock.settimeout(_remaining(deadline))
            # Once request() begins, even a write failure may mean the model
            # received the prompt. Never treat an ambiguous POST as retryable.
            posting = body is not None
            conn.request("POST" if posting else "GET", path, body=body, headers=headers)
            conn.sock.settimeout(_remaining(deadline))
            with conn.getresponse() as response:
                status = response.status
                if status != 200 and (provider == "ollama" or status not in (400, 403, 429, 503)):
                    raise _Failure(_http_error(status, posting))
                limit = _MAX_RESPONSE_BYTES if status == 200 else _MAX_ERROR_BYTES
                overflow = "truncated" if status == 200 else _http_error(status, posting)
                if response.length and response.length > limit:
                    raise _Failure(overflow)
                raw = bytearray()
                while block := response.read1(min(64 * 1024, limit + 1 - len(raw))):
                    remaining = _remaining(deadline)
                    if conn.sock is not None:
                        conn.sock.settimeout(remaining)
                    if len(raw) + len(block) > limit:
                        raise _Failure(overflow)
                    raw.extend(block)
                _remaining(deadline)
                if response.length:
                    raise _Failure(overflow)
    except TimeoutError:
        raise
    except (OSError, http.client.HTTPException):
        raise _Failure("failed" if posting else "unavailable")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except ValueError:
        raise _Failure(_http_error(status, posting) if status != 200 else "invalid")
    if provider in XMU_MODELS and isinstance(data, dict):
        code = _xmu_error(data, status)
        if code:
            raise _Failure(code)
    if status != 200:
        raise _Failure(_http_error(status, posting))
    if not isinstance(data, dict):
        raise _Failure("invalid")
    if data.get("error"):
        raise _Failure("failed")
    return data


def read_xmu_models() -> set[str]:
    """Return only supported campus model IDs with an exact owner match."""
    try:
        rows = _exchange("xmu", "/v1/models", time.monotonic() + 15)["data"]
        if not isinstance(rows, list):
            raise _Failure("invalid")
        return {
            row["id"] for row in rows
            if isinstance(row, dict) and isinstance(row.get("id"), str)
            and row["id"] in _XMU_OWNERS and row.get("owned_by") == _XMU_OWNERS[row["id"]]
        }
    except Exception as exc:
        code = _error_code(exc)
    raise RuntimeError(code)


def _check_local(record, failure):
    if record.get("model", OLLAMA_MODEL) != OLLAMA_MODEL:
        raise _Failure(failure)
    for metadata in (record, record.get("details") or {}):
        for key, value in metadata.items():
            if value and ("remote" in key.lower() or "cloud" in key.lower()):
                raise _Failure(failure)
            if isinstance(value, str) and value.lower() in ("remote", "cloud"):
                raise _Failure(failure)


def _tokens(value):
    return value if type(value) is int and value >= 0 else None


def request_text(provider: str, model: str, prompt: str, timeout: int, max_tokens: int | None = None) -> dict:
    """Return generated text and optional token counts, or a redacted RuntimeError."""
    if ((provider, model) not in (("ollama", OLLAMA_MODEL), ("deepseek-pro", DEEPSEEK_MODEL), *XMU_MODELS.items())
            or type(timeout) is not int or timeout <= 0
            or (max_tokens is not None and (type(max_tokens) is not int or max_tokens <= 0))
            or not isinstance(prompt, str) or not prompt.strip()):
        raise RuntimeError("invalid")
    try:
        deadline = time.monotonic() + timeout
        payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False}
        if provider == "ollama":
            tags = _exchange(provider, "/api/tags", deadline)
            matches = [item for item in tags["models"] if item.get("name") == model]
            if len(matches) != 1 or matches[0].get("details", {}).get("format") != "gguf":
                raise _Failure("unavailable")
            _check_local(matches[0], "unavailable")
            payload["think"] = False
            data = _exchange(provider, "/api/chat", deadline, payload)
            _check_local(data, "invalid")
            if data.get("done") is not True:
                raise _Failure("truncated")
            reason = data.get("done_reason", "stop")
            message = data.get("message")
            inputs, outputs = data.get("prompt_eval_count"), data.get("eval_count")
        else:
            if max_tokens is not None:
                payload["max_tokens"] = max_tokens
            if provider == "deepseek-pro":
                payload["max_tokens"] = min(max_tokens or 2048, 2048)
                data = _exchange(provider, "/chat/completions", deadline, payload)
                if data.get("model") != model:
                    raise _Failure("invalid")
            else:
                data = _exchange(provider, "/v1/chat/completions", deadline, payload)
            if data.get("model", model) != model or len(data["choices"]) != 1:
                raise _Failure("invalid")
            choice = data["choices"][0]
            reason = choice.get("finish_reason")
            message = choice.get("message")
            usage = data.get("usage") or {}
            inputs, outputs = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if reason in ("length", "max_tokens", "max_output_tokens"):
            raise _Failure("truncated")
        if reason != "stop" or not isinstance(message, dict):
            raise _Failure("invalid")
        if message.get("tool_calls") or message.get("function_call"):
            raise _Failure("invalid")
        text = message.get("content")
        if not isinstance(text, str):
            raise _Failure("invalid")
        # Some models put reasoning inline instead of a separate message field.
        text = _LEADING_THOUGHT.sub("", text, count=1)
        if not text.strip() or _THOUGHT_MARKER.search(text):
            raise _Failure("invalid")
        return {"text": text, "input_tokens": _tokens(inputs), "output_tokens": _tokens(outputs)}
    except Exception as exc:
        code = _error_code(exc)
    # Raise outside the handler to discard even the original exception context.
    raise RuntimeError(code)
