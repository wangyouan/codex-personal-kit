"""Single public SCNet text request. Preview by default. No CLI or paid fallback."""
import argparse
from contextlib import closing, nullcontext
from datetime import datetime
import http.client
import json
import os
from pathlib import Path
import re
import socket
import ssl
import sys

import amd_oc
import oc_connect
import delegate
import scnet_guard as guard
from scnet_guard import MAX, FLASH, PROVIDERS, CST, GuardError, require
import text_endpoints as endpoints

TASKS = {"code": MAX, "test": MAX, "structure": MAX, "classify": FLASH, "organize": FLASH}
LIMIT = {MAX: 8192, FLASH: 2048}
PROBES = {
    MAX: ("What does this Python expression evaluate to? Reply with just the integer.\n"
          "len({i for i,v in [(1,0),(2,3),(1,0),(4,None)] if v is not None})", "2"),
    FLASH: ("把合成短句“今天有小雨”分为天气或交通两类。只回答类别名称。", "天气"),
}
MAX_BYTES = 1024 * 1024


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate_json_field")
    return data


def prepare(model, probe, task=None, path=None, *, raw=None):
    if probe:
        prompt, _ = PROBES[model]
        cap = 1024
    else:
        require(TASKS[task] == model, "model_task_mismatch")
        if raw is None:
            require(Path(path).is_file(), "input_missing")
            with open(path, "rb") as stream:
                raw = stream.read(32769)
        require(0 < len(raw) <= 32768, "input_size")
        prompt = raw.decode("utf-8-sig")
        require(prompt.strip(), "empty_input")
        try:
            amd_oc.check_text(prompt)
        except ValueError:
            raise GuardError("input_restricted") from None
        cap = LIMIT[model]
    payload = dict(model=model, messages=[dict(role="user", content=prompt)], stream=False, max_tokens=cap)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return body, cap


def exchange(key, body, evidence):
    # Fixed TLS destination, no configurable base URL, redirects, tools or retries.
    with closing(http.client.HTTPSConnection("api.scnet.cn", timeout=120)) as conn:
        evidence.update(phase="connect", delivery="not_sent")
        oc_connect.connect(conn)
        evidence.update(phase="send", delivery="unknown")
        conn.request("POST", "/api/llm/v1/chat/completions", body,
                     {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        evidence["phase"] = "response_headers"
        with conn.getresponse() as response:
            evidence.update(http_status=response.status, delivery="response_received")
            ref = response.getheader("X-Request-ID", "")
            if isinstance(ref, str) and re.fullmatch(r"[0-9a-fA-F]{16,32}", ref) and ref not in key:
                evidence["request_ref"] = ref
            require(response.status == 200, "http_error")
            require(response.getheader("Content-Type", "").split(";")[0].strip().lower()
                    == "application/json", "unexpected_content_type")
            evidence["phase"] = "response_body"
            length = response.length
            raw = response.read(MAX_BYTES + 1)
            require(len(raw) <= MAX_BYTES, "response_too_large")
            require(length is None or len(raw) == length, "short_read")
    evidence["phase"] = "decode"
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)


def verify(data, model, key, cap, reserved):
    require(isinstance(data, dict) and data.get("error") is None, "api_error")
    require(data["model"] == model, "model_mismatch")
    require(len(data["choices"]) == 1, "invalid_choices")
    choice = data["choices"][0]
    msg = choice["message"]
    require(choice["finish_reason"] == "stop",
            "truncated" if choice["finish_reason"] == "length" else "unexpected_finish")
    require(msg.get("role") == "assistant" and not any(
        msg.get(k) for k in ("tool_calls", "function_call", "refusal")), "unexpected_message")
    text = endpoints._LEADING_THOUGHT.sub("", msg["content"], count=1).strip()
    require(text and not endpoints._THOUGHT_MARKER.search(text)
            and key not in text and not delegate._CREDENTIAL.search(text), "unsafe_or_empty_answer")
    usage = data["usage"]
    inp, out, total = (usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
    require(all(type(v) is int and v > 0 for v in (inp, out, total)) and inp + out == total,
            "invalid_usage")
    require(total <= reserved and out <= cap, "reservation_exceeded")
    return dict(text=text, input_tokens=inp, output_tokens=out, total_tokens=total)


def error_code(exc, stage):
    # No exception messages, response bodies, local paths or arbitrary HTTP headers.
    if isinstance(exc, GuardError):
        return exc.args[0]
    if isinstance(exc, FileNotFoundError):
        return "grant_missing" if stage == "reserve" else "file_missing"
    if isinstance(exc, PermissionError):
        return "permission_denied"
    if stage == "transport":
        for kind, code in ((socket.gaierror, "dns"), (ssl.SSLError, "tls"),
                           (TimeoutError, "timeout"), (http.client.IncompleteRead, "short_read"),
                           (http.client.RemoteDisconnected, "remote_disconnect"),
                           (ConnectionResetError, "connection_reset"),
                           (ConnectionRefusedError, "connection_refused"),
                           (http.client.HTTPException, "http_protocol"),
                           ((UnicodeError, json.JSONDecodeError), "invalid_json")):
            if isinstance(exc, kind):
                return code
        return "network_io"
    return {"input": "input_unreadable", "reserve": "ledger_unavailable",
            "credential": "credential_unavailable", "receipt": "invalid_receipt",
            "ledger": "ledger_write", "save": "output_write",
            "preferences": "invalid_preferences"}.get(stage, "guard_rejected")


def dispatch(args, context=None, *, raw=None):
    context = {} if context is None else context
    context.update(stage="preferences", delivery="not_sent")
    require(not os.environ.get("RESEARCH_WORKER") and args.scnet_free_only, "worker_or_free_only")
    model = args.model
    provider = PROVIDERS[model]
    _, disabled = delegate._preferences()
    require(provider not in disabled, "provider_disabled")
    report = dict(provider=provider, model=model, platform="scnet", transport="direct", scope="public")
    context["stage"] = "administration"
    if args.action == "isolate":
        require(args.apply, "apply_required")
        guard.isolate(model, guard.credential(), args.reservation_id)
        return dict(report, status="isolated", delivery="not_sent")
    if args.action == "confirm":
        require(args.console_free_only and args.general_key and args.apply)
        return dict(report, status="confirmed", **guard.confirm(model, guard.credential(), args.checked,
                    args.expiry, args.lower_bound, args.other_reserved))
    if args.action == "activate":
        require(args.console_free_only and args.no_charge and args.apply)
        return dict(report, status="activated", **guard.activate(model, guard.credential(),
                                                                args.checked, args.debit))
    if args.action == "reconcile":
        require(args.console_free_only and args.no_charge and args.final_usage_verified and args.apply)
        return dict(report, status="reconciled", **guard.reconcile(
            model, guard.credential(), args.checked, args.debit, args.reservation_id))
    if args.action == "status":
        with guard.locked(model, guard.credential()) as data:
            frozen = {ticket: {k: v for k, v in item.items() if k != "fingerprint"}
                      for ticket, item in data.get("frozen", {}).items()}
            return dict(report, status="local_only", frozen=frozen, **guard.summary(data))

    probe = args.action == "probe"
    context["stage"] = "input"
    body, cap = prepare(model, probe, getattr(args, "task", None), getattr(args, "input", None), raw=raw)
    reserved = len(body) + cap + 4096
    report.update(task="probe" if probe else args.task, reservation=reserved)
    if not args.apply:
        return dict(report, status="preview")
    require(args.cleared_public, "clearance_required")
    if not probe:
        require(args.output and Path(args.output).parent.is_dir(), "output_path")
        require(not os.path.lexists(args.output), "output_exists")
    context["stage"] = "credential"
    key = guard.credential()
    require(key.encode() not in body, "input_restricted")
    context["stage"] = "reserve"
    with nullcontext() if probe else guard.request_slot(model, key):
        ticket = guard.reserve(model, key, reserved, probe, **({} if probe else {"body": body}))
        context.update(stage="ledger", delivery="unknown")
        return execute(args, report, probe, key, body, cap, reserved, ticket)


def execute(args, report, probe, key, body, cap, reserved, ticket):
    model = args.model
    report["reservation_id"] = ticket
    evidence = {"delivery": "not_sent"}
    stage = "transport"
    try:
        data = exchange(key, body, evidence)
        if "request_ref" in evidence:
            report["request_ref"] = evidence["request_ref"]
        stage = "receipt"
        result = verify(data, model, key, cap, reserved)
        if probe:
            stage = "probe_answer"
            require(result["text"] == PROBES[model][1])
        # A verified usage receipt survives a local output failure. Do not
        # publish an answer until the matching settlement is durable.
        stage = "ledger"
        report.update(guard.complete(model, key, probe, result["total_tokens"], ticket))
        if not probe:
            stage = "save"
            # Only the calling user receives the answer. Never execute generated code.
            with open(args.output, "x", encoding="utf-8", newline="\n") as stream:
                json.dump(dict(report, **result, status="success"), stream, ensure_ascii=False, indent=2)
        del result["text"]
        return dict(report, status="verified_probe" if probe else "success", **result)
    except (Exception, KeyboardInterrupt) as exc:
        # A known denial must survive Ctrl+C. Ordinary interrupted requests
        # still use the controller's orphan recovery on the next request.
        denied = evidence.get("http_status") in (401, 402, 403)
        if isinstance(exc, KeyboardInterrupt) and not denied:
            raise
        code = "http_error" if isinstance(exc, KeyboardInterrupt) else error_code(exc, stage)
        if stage != "transport":
            evidence.pop("phase", None)
        suspended = denied or code in ("model_mismatch", "reservation_exceeded")
        hold = "settled" if stage == "save" else "unresolved"
        if not probe and stage != "save":
            try:
                guard.mark_stopped(model, key, ticket, reason=code,
                                   request_ref=evidence.get("request_ref"), suspend=suspended)
                hold = "safety_stop" if suspended else "frozen"
            except Exception:
                hold = "ledger_unconfirmed"
                if suspended:
                    try:
                        guard.stop_on_write_failure(model)
                        hold = "safety_stop"
                    except (OSError, GuardError):
                        hold = "safety_stop_write_failed"
        if isinstance(exc, KeyboardInterrupt):
            raise
        return dict(report, **evidence, status="stopped_do_not_resend", stage=stage, code=code,
                    hold=hold, failed_at=datetime.now(CST).isoformat())


def run(args, *, raw=None):
    """Single-request boundary for the CLI and the serial batch driver."""
    context = {}
    try:
        return dispatch(args, context, raw=raw)
    except Exception as exc:
        status = "blocked" if context["delivery"] == "not_sent" else "stopped_do_not_resend"
        return dict(context, status=status, model=args.model, transport="direct",
                    code=error_code(exc, context["stage"]), failed_at=datetime.now(CST).isoformat())


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--model", choices=PROVIDERS, required=True)
    cli.add_argument("--scnet-free-only", action="store_true", required=True)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("status", help="Local grant status only, no network")
    migration = commands.add_parser("isolate", help="Move a stopped rc8 request to frozen without refund")
    migration.add_argument("--reservation-id", required=True)
    migration.add_argument("--apply", action="store_true")
    for name in ("confirm", "activate", "reconcile", "probe", "request"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        cmd.add_argument("--apply", action="store_true")
        if name in ("confirm", "activate", "reconcile"):
            cmd.add_argument("--checked", required=True, help="Fresh ISO time with timezone of console inspection")
            cmd.add_argument("--console-free-only", action="store_true", required=True)
            if name == "confirm":
                cmd.add_argument("--general-key", action="store_true", required=True)
                cmd.add_argument("--expiry", required=True, help="One grant expiry date in Beijing, YYYY-MM-DD")
                cmd.add_argument("--lower-bound", type=int, required=True, help="Verified lower bound for this grant")
                cmd.add_argument("--other-reserved", type=int, required=True, help="Other allocations excluding AMD")
            else:
                cmd.add_argument("--debit", type=int, required=True, help="Verified final free-grant debit")
                cmd.add_argument("--no-charge", action="store_true", required=True)
                if name == "reconcile":
                    cmd.add_argument("--reservation-id", required=True)
                    cmd.add_argument("--final-usage-verified", action="store_true", required=True,
                                     help="Operator verified this request ended and its exact final debit")
        else:
            cmd.add_argument("--cleared-public", action="store_true")
            if name == "request":
                cmd.add_argument("--input", required=True, help="Approved UTF-8 brief")
                cmd.add_argument("--task", required=True, choices=TASKS)
                cmd.add_argument("--output", help="New local JSON receipt and text file")
    report = run(cli.parse_args(argv))
    print(json.dumps(report))
    return int(report["status"] in ("blocked", "stopped_do_not_resend"))


if __name__ == "__main__":
    sys.exit(main())
