"""Bounded Responses API tasks for one locally approved, grant-only organization.

The remote account must have no purchased balance, auto-reload or postpaid
capacity. This client cannot select the platform's source of funds.
"""

import argparse
from contextlib import closing
import hmac
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import sys
from datetime import datetime, timezone

import amd_oc
import oc_connect
import delegate
from scnet_batch import encode, local
from scnet_direct import unique
from scnet_guard import GuardError, require


ASTRA = "gpt-6.3-astra"
TERRA = "gpt-6.1-terra"
PROVIDERS = {ASTRA: "openai-astra", TERRA: "openai-terra"}
TASKS = {"theory": ASTRA, "review": ASTRA, "code-review": ASTRA, "check": ASTRA, "code": ASTRA,
         "extract": TERRA, "classify": TERRA, "organize": TERRA, "evidence": TERRA}
INPUT_LIMIT = 192 * 1024
STOP_CODES = {"credit_balance_exhausted", "insufficient_quota", "billing_hard_limit_reached",
              "organization_spend_limit_exceeded", "organization_usage_limit_exceeded",
              "project_spend_limit_exceeded", "api_key_spend_limit_exceeded",
              "billing_not_active", "invalid_api_key", "account_deactivated"}
API_CODES = STOP_CODES | {"model_not_found", "rate_limit_exceeded", "unsupported_parameter",
                          "unsupported_value", "context_length_exceeded", "insufficient_permissions"}
FILE_ID = r"file-[a-zA-Z0-9_-]{1,128}"
BATCH_ID = r"batch_[a-zA-Z0-9_-]{1,128}"


def safe_code(exc):
    """Never relay arbitrary remote error text, headers, credentials or paths."""
    if isinstance(exc, GuardError) and exc.args and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", str(exc.args[0])):
        return str(exc.args[0])
    if isinstance(exc, KeyboardInterrupt):
        return "interrupted"
    for kind, code in ((socket.gaierror, "dns"), (ssl.SSLError, "tls"), (TimeoutError, "timeout"),
                       (http.client.IncompleteRead, "short_read"), (http.client.HTTPException, "http_protocol"),
                       (ConnectionError, "connection_error"), (OSError, "io_error")):
        if isinstance(exc, kind):
            return code
    return "invalid_input_or_response"


def policy_path():
    root = Path(os.environ["LOCALAPPDATA"])
    require(os.name == "nt" and root == Path.home() / "AppData/Local", "local_profile_required")
    return local(root / "CodexResearch" / "openai-grant.json")


def credential():
    """Use the user's chosen Windows setting, never a worker-supplied override."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as env:
            value, kind = winreg.QueryValueEx(env, "OPENAI_API_KEY")
    except OSError:
        raise GuardError("user_key_unavailable") from None
    require(kind == winreg.REG_SZ and isinstance(value, str) and re.fullmatch(r"sk-[\w.-]{20,512}", value, re.ASCII)
            and not value.startswith("sk-admin-"), "invalid_project_key")
    return value


def binding_for(key):
    return hmac.digest(key.encode("ascii"), b"codex-research:grant-only:v1", "sha256").hex()


def write_new(path, value):
    with local(path).open("xb") as stream:
        raw = encode(value) + b"\n"
        require(stream.write(raw) == len(raw), "local_write")
        stream.flush()
        os.fsync(stream.fileno())


def policy(binding):
    return dict(version=1, binding=binding, grant_only=True, no_paid_source=True)


def authorize(args):
    require(args.apply and args.grant_only and args.no_paid_source and not os.environ.get("RESEARCH_WORKER"),
            "confirmation_required")
    path = policy_path()
    value = policy(binding_for(credential()))
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == encode(value) + b"\n", "existing_grant_differs")
    else:
        write_new(path, value)
    # A new confirmation alone never clears a billing stop.
    require(not os.path.lexists(path.with_suffix(".paused")), "grant_paused")
    return dict(status="authorized", transport="local_only")


def check_provider(model):
    require(not os.environ.get("RESEARCH_WORKER"), "nested_delegation")
    _, disabled = delegate._preferences()
    require(PROVIDERS[model] not in disabled, "provider_disabled")


def prepare(model, task, text):
    require(TASKS.get(task) == model, "model_task_mismatch")
    check_provider(model)
    require(isinstance(text, str) and text.strip() and len(text.encode()) <= INPUT_LIMIT, "input_size")
    try:
        amd_oc.check_text(text)
    except ValueError:
        raise GuardError("input_restricted") from None
    cap = 32768 if model == ASTRA else 4096 if task == "classify" else 8192
    return dict(model=model, input=text, store=False, max_output_tokens=cap,
                reasoning={"effort": "high" if model == ASTRA else "medium"})


def api_error(status, raw):
    try:
        detail = json.loads(raw, object_pairs_hook=unique)["error"]
        for allowed in (STOP_CODES, API_CODES):
            for field in ("code", "type"):
                code = detail.get(field)
                if isinstance(code, str) and code in allowed:
                    return code
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        pass
    return f"http_{status}"


class Client:
    """Single-attempt HTTPS client. No custom destinations, redirects, tools or budget probes."""

    def __init__(self, model, *, read_only=False):
        self.model = model
        self.read_only = read_only
        self.delivery = "not_sent"
        self._key = credential()
        self.binding = binding_for(self._key)
        self._check()

    def _check(self):
        check_provider(self.model)
        require(not os.environ.get("SSLKEYLOGFILE"), "tls_logging_enabled")
        path = policy_path()
        require(path.is_file() and path.stat().st_size < 1024
                and hmac.compare_digest(path.read_bytes(), encode(policy(self.binding)) + b"\n"),
                "grant_not_bound")
        require(self.read_only or not os.path.lexists(path.with_suffix(".paused")), "grant_paused")

    def _pause(self, code):
        path = policy_path().with_suffix(".paused")
        if not os.path.lexists(path):
            write_new(path, dict(code=code, at=datetime.now(timezone.utc).isoformat()))

    def note_error(self, error, status=None):
        limited = False
        if isinstance(error, dict):
            for field in ("code", "type"):
                code = error.get(field)
                if isinstance(code, str) and code in STOP_CODES:
                    self._pause(code)
                    return
                limited |= code == "rate_limit_exceeded"
        if status in (401, 402) or (status == 429 and not limited):
            self._pause(f"http_{status}")

    def _request(self, path, body=None, mime="application/json", *, download=False):
        self.delivery = "not_sent"
        require(not self.read_only or body is None, "read_only")
        self._check()
        require(body is None or self._key.encode() not in body, "input_restricted")
        headers = {"Authorization": "Bearer " + self._key}
        if body is not None:
            headers["Content-Type"] = mime
        with closing(http.client.HTTPSConnection("api.openai.com", timeout=600)) as conn:
            oc_connect.connect(conn)
            self.delivery = "unknown"
            conn.request("GET" if body is None else "POST", path, body, headers)
            with conn.getresponse() as response:
                self.delivery = "response_received"
                status = response.status
                limit = (32 if download else 2) * 1024 * 1024
                size = response.length
                try:
                    raw = response.read(limit + 1)
                except (Exception, KeyboardInterrupt):
                    if status in (401, 402, 403, 429):
                        self._pause(f"http_{status}")
                    raise
                if status != 200:
                    code = api_error(status, raw)
                    if code in STOP_CODES or status in (401, 402) or (status == 429 and code != "rate_limit_exceeded"):
                        self._pause(code)
                    raise GuardError(code)
                require(len(raw) <= limit and (size is None or size == len(raw)), "invalid_length")
                require(self._key.encode() not in raw, "unsafe_response")
                if download:
                    return raw
                require(response.getheader("Content-Type", "").split(";")[0].lower().strip()
                        == "application/json", "unexpected_content_type")
                data = json.loads(raw, object_pairs_hook=unique)
                require(isinstance(data, dict), "invalid_response")
                return data

    def respond(self, payload):
        return self._request("/v1/responses", encode(payload))

    def upload(self, raw):
        boundary = secrets.token_hex(24)
        parts = []
        for name, value in (("purpose", "batch"), ("expires_after[anchor]", "created_at"),
                            ("expires_after[seconds]", "172800")):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n')
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="tasks.jsonl"'
                     '\r\nContent-Type: application/jsonl\r\n\r\n')
        data = "".join(parts).encode() + raw + f"\r\n--{boundary}--\r\n".encode()
        return self._request("/v1/files", data, f"multipart/form-data; boundary={boundary}")

    def create_batch(self, file_id):
        require(re.fullmatch(FILE_ID, file_id), "invalid_file_id")
        return self._request("/v1/batches", encode(dict(input_file_id=file_id, endpoint="/v1/responses",
                             completion_window="24h", output_expires_after=dict(anchor="created_at", seconds=86400))))

    def get_batch(self, batch_id):
        require(re.fullmatch(BATCH_ID, batch_id), "invalid_batch_id")
        return self._request("/v1/batches/" + batch_id)

    def download(self, file_id):
        require(re.fullmatch(FILE_ID, file_id), "invalid_file_id")
        return self._request("/v1/files/" + file_id + "/content", download=True)

    def verify(self, data):
        self.note_error(data.get("error"))
        require(data["object"] == "response" and re.fullmatch(r"resp_[\w-]{1,160}", data["id"], re.ASCII),
                "invalid_receipt")
        require(re.fullmatch(re.escape(self.model) + r"(?:-\d{4}-\d\d-\d\d)?", data["model"]), "model_mismatch")
        require(data["status"] == "completed" and data.get("error") is None
                and data.get("incomplete_details") is None, "incomplete_response")
        parts = []
        for message in data["output"]:
            if message["type"] == "reasoning":
                continue
            require(message["type"] == "message" and message["role"] == "assistant"
                    and message.get("status") == "completed", "unexpected_message")
            for segment in message["content"]:
                require(segment["type"] == "output_text" and isinstance(segment["text"], str), "unexpected_content")
                parts.append(segment["text"])
        text = "\n".join(parts).strip()
        require(text and self._key not in text and not delegate._CREDENTIAL.search(text), "unsafe_or_empty_answer")
        return text


def dispatch(args, context):
    require(args.grant_only and not os.environ.get("RESEARCH_WORKER"), "grant_only_or_worker")
    if args.action == "authorize":
        return authorize(args)
    source = local(args.input)
    require(source.is_file() and source.stat().st_size <= INPUT_LIMIT, "input_size")
    payload = prepare(args.model, args.task, source.read_bytes().decode("utf-8-sig"))
    if args.max_output is not None:
        require(256 <= args.max_output <= 65536, "invalid_output_limit")
        payload["max_output_tokens"] = args.max_output
    output = local(args.output)
    mark = local(output.with_name(output.name + ".started"))
    require(output.parent.is_dir() and not os.path.lexists(output) and not os.path.lexists(mark), "output_claimed")
    info = dict(model=args.model, task=args.task, provider=PROVIDERS[args.model], platform="openai",
                transport="responses", scope="public")
    if not args.apply:
        return dict(info, status="preview")
    require(args.cleared_public, "clearance_required")
    client = Client(args.model)
    write_new(mark, dict(info, state="started", at=datetime.now(timezone.utc).isoformat()))
    context["started"] = True
    try:
        data = client.respond(payload)
        text = client.verify(data)
    finally:
        context["delivery"] = client.delivery
    result = dict(info, status="success", actual_model=data["model"])
    write_new(output, dict(result, text=text, response_id=data["id"]))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("authorize", "request"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        cmd.add_argument("--grant-only", action="store_true", required=True)
        cmd.add_argument("--apply", action="store_true")
        if name == "authorize":
            cmd.add_argument("--no-paid-source", action="store_true", required=True)
        else:
            cmd.add_argument("--model", choices=PROVIDERS, required=True)
            cmd.add_argument("--task", choices=TASKS, required=True)
            cmd.add_argument("--input", required=True)
            cmd.add_argument("--output", required=True)
            cmd.add_argument("--max-output", type=int)
            cmd.add_argument("--cleared-public", action="store_true")
    args = parser.parse_args(argv)
    context = {}
    try:
        report = dispatch(args, context)
    except (Exception, KeyboardInterrupt) as exc:
        report = dict(status="stopped_do_not_resend" if context.get("started") else "blocked",
                      code=safe_code(exc), delivery=context.get("delivery", "not_sent"))
    print(json.dumps(report))
    return int(report["status"] not in ("success", "preview", "authorized"))


if __name__ == "__main__":
    sys.exit(main())
