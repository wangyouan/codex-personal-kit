"""Single public SCNet text request. Preview by default. No CLI or paid fallback."""
import argparse
from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import sys

import amd_oc
import delegate
import scnet_guard as guard
from scnet_guard import MAX, FLASH, PROVIDERS, require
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
    require(len(data) == len(pairs))
    return data


def prepare(model, probe, task=None, path=None):
    if probe:
        prompt, _ = PROBES[model]
        cap = 1024
    else:
        require(TASKS[task] == model and Path(path).is_file())
        with open(path, "rb") as stream:
            raw = stream.read(32769)
        require(0 < len(raw) <= 32768)
        prompt = raw.decode("utf-8-sig")
        require(prompt.strip())
        amd_oc.check_text(prompt)
        cap = LIMIT[model]
    payload = dict(model=model, messages=[dict(role="user", content=prompt)], stream=False, max_tokens=cap)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return body, cap


def exchange(key, body):
    # Fixed TLS destination, no configurable base URL, redirects, tools or retries.
    with closing(http.client.HTTPSConnection("api.scnet.cn", timeout=120)) as conn:
        conn.request("POST", "/api/llm/v1/chat/completions", body,
                     {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        with conn.getresponse() as response:
            require(response.status == 200 and response.getheader("Content-Type", "").split(";")[0].strip().lower()
                    == "application/json")
            length = response.length
            raw = response.read(MAX_BYTES + 1)
            require(len(raw) <= MAX_BYTES and (length is None or len(raw) == length))
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)


def verify(data, model, key, cap, reserved):
    require(data.get("error") is None and data["model"] == model and len(data["choices"]) == 1)
    choice = data["choices"][0]
    msg = choice["message"]
    require(choice["finish_reason"] == "stop" and msg.get("role") == "assistant"
            and not any(msg.get(k) for k in ("tool_calls", "function_call", "refusal")))
    text = endpoints._LEADING_THOUGHT.sub("", msg["content"], count=1).strip()
    require(text and not endpoints._THOUGHT_MARKER.search(text)
            and key not in text and not delegate._CREDENTIAL.search(text))
    usage = data["usage"]
    inp, out, total = (usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
    require(all(type(v) is int and v > 0 for v in (inp, out, total)) and out <= cap
            and inp + out == total <= reserved)
    return dict(text=text, input_tokens=inp, output_tokens=out, total_tokens=total)


def dispatch(args):
    require(not os.environ.get("RESEARCH_WORKER") and args.scnet_free_only)
    model = args.model
    provider = PROVIDERS[model]
    _, disabled = delegate._preferences()
    require(provider not in disabled)
    report = dict(provider=provider, model=model, platform="scnet", transport="direct", scope="public")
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
            return dict(report, status="local_only", **guard.summary(data))

    probe = args.action == "probe"
    body, cap = prepare(model, probe, getattr(args, "task", None), getattr(args, "input", None))
    reserved = len(body) + cap + 4096
    report.update(task="probe" if probe else args.task, reservation=reserved)
    if not args.apply:
        return dict(report, status="preview")
    require(args.cleared_public)
    if not probe:
        require(args.output and not os.path.lexists(args.output) and Path(args.output).parent.is_dir())
    key = guard.credential()
    require(key.encode() not in body)
    ticket = guard.reserve(model, key, reserved, probe)
    report["reservation_id"] = ticket
    stage = "transport"
    try:
        data = exchange(key, body)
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
                json.dump(dict(report, **result), stream, ensure_ascii=False, indent=2)
        del result["text"]
        return dict(report, status="verified_probe" if probe else "success", **result)
    except Exception:
        if not probe and stage != "save":
            try:
                guard.mark_stopped(model, key, ticket)
            except Exception:
                # No durable stop marker: keep the reservation frozen.
                pass
        return dict(report, status="stopped_do_not_resend", stage=stage)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--model", choices=PROVIDERS, required=True)
    cli.add_argument("--scnet-free-only", action="store_true", required=True)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("status", help="Local grant status only, no network")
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
    try:
        report = dispatch(cli.parse_args(argv))
    except Exception:
        report = {"status": "blocked"}
    print(json.dumps(report))
    return int(report["status"] in ("blocked", "stopped_do_not_resend"))


if __name__ == "__main__":
    sys.exit(main())
