"""One fixed source for an OpenCode public brief, with no fallback or retries.

Only the trusted launcher can call this module. It attests public clearance
before apply, supplies the original bytes and owns the per-job directory.
OpenCode never sets the task, controller arguments or outgoing prompt.
"""
import json
import os
from pathlib import Path
import re
from types import SimpleNamespace

import amd_oc
import delegate
import oc_connect
import openai_direct as gpt
import scnet_direct as sc
from scnet_batch import local, record_result
from scnet_guard import GuardError, require
import text_endpoints as endpoints


MODELS = {
    **endpoints.XMU_OC_MODELS,
    **{p: m for m, p in gpt.PROVIDERS.items()},
    **{p: m for m, p in sc.PROVIDERS.items()},
    **{p: endpoints.XMU_MODELS[p] for p in
       ("xmu-m4", "xmu-glm", "xmu-kimi-flash", "xmu-deepseek", "xmu")},
}


def _validate(provider, task, raw, max_output):
    model = MODELS[provider]
    require(not os.environ.get("RESEARCH_WORKER"), "nested_delegation")
    require(not os.environ.get("SSLKEYLOGFILE"), "tls_logging_enabled")
    _, disabled = delegate._preferences()
    require(provider not in disabled, "provider_disabled")
    limit = (gpt.INPUT_LIMIT if model in gpt.PROVIDERS else
             32768 if model in sc.PROVIDERS else delegate.MAX_BYTES)
    require(type(raw) is bytes and 0 < len(raw) <= limit, "input_size")
    text = raw.decode("utf-8-sig")
    require(text.strip() and "\0" not in text, "invalid_input")
    try:
        amd_oc.check_text(text)
    except ValueError:
        raise GuardError("input_restricted") from None
    if max_output is not None:
        require(type(max_output) is int, "invalid_output_limit")
    if model in gpt.PROVIDERS:
        require(max_output is None or 256 <= max_output <= 65536, "invalid_output_limit")
        gpt.prepare(model, task, text)
    elif model in sc.PROVIDERS:
        require(max_output is None, "invalid_output_limit")
        require(sc.TASKS.get(task) == model, "model_task_mismatch")
        sc.prepare(model, False, task, raw=raw)
    else:
        require(task in delegate.ROLES, "model_task_mismatch")
        require(task in delegate.FLASH_ROLES or "flash" not in model.lower(), "flash_denied")
        require(max_output is None or 1 <= max_output <= 32768, "invalid_output_limit")
    return text


def _receipt(info, args, report):
    """Controllers only save after verifying the provider's terminal state."""
    saved = json.loads(local(args.output).read_bytes(), object_pairs_hook=sc.unique)
    for obj in (saved, report):
        require(obj["status"] == "success" and obj["provider"] == info["provider"]
                and obj["model"] == args.model and obj["task"] == args.task
                and obj["scope"] == "public", "receipt_mismatch")
    if args.model in gpt.PROVIDERS:
        actual = saved["actual_model"]
        require(actual == report["actual_model"]
                and re.fullmatch(re.escape(args.model) + r"(?:-\d{4}-\d\d-\d\d)?", actual)
                and saved["transport"] == "responses" and saved["platform"] == "openai"
                and re.fullmatch(r"resp_[\w-]{1,160}", saved["response_id"], re.ASCII),
                "receipt_mismatch")
        info.update(model=actual, response_id=saved["response_id"], finish_reason="completed")
    else:
        ticket = saved["reservation_id"]
        require(saved["transport"] == "direct" and saved["platform"] == "scnet"
                and ticket == report["reservation_id"] and re.fullmatch("[a-f0-9]{32}", ticket),
                "receipt_mismatch")
        info.update(reservation_id=ticket, finish_reason="stop")
    return saved["text"]


def run(provider, task, raw: bytes, work: Path, *, apply: bool, max_output: int | None = None) -> dict:
    """Preview makes no writes. Apply claims one local job, with no implicit recovery."""
    info = {}
    context = {}
    stage = "input"
    try:
        require(type(apply) is bool and provider in MODELS, "invalid_request")
        model = MODELS[provider]
        info.update(provider=provider, model=model)
        text = _validate(provider, task, raw, max_output)
        work = local(work)
        require(work.is_dir(), "invalid_workdir")
        output = local(work / "receipt.json")
        mark = local(work / "source.started")
        require(not any(os.path.lexists(p) for p in (mark, output, work / "receipt.json.started")),
                "output_claimed")
        if not apply:
            return dict(info, status="preview")
        stage = "claim"
        gpt.write_new(mark, dict(info, task=task))
        args = SimpleNamespace(action="request", apply=True, cleared_public=True, model=model,
                               task=task, output=output)
        if model in gpt.PROVIDERS:
            args.grant_only, args.max_output = True, max_output
            args.input = local(work / "input.txt")
            with args.input.open("xb") as f:
                require(f.write(raw) == len(raw), "local_write")
            stage = "openai"
            report = gpt.dispatch(args, context)
        elif model in sc.PROVIDERS:
            stage = "scnet"
            args.scnet_free_only = True
            context.update(started=True)
            report = sc.run(args, raw=raw)
            if report["status"] in ("blocked", "stopped_do_not_resend"):
                # The batch driver's failure projection excludes grants and usage.
                failure, _ = record_result(args, output, report)
                failure.pop("state")
                return dict(info, **failure)
        else:
            stage = "xmu"
            cap, timeout = delegate.BUDGETS[task]
            context.update(started=True)
            result = endpoints.request_text(provider, model, text, timeout, max_tokens=max_output or cap,
                                            connect=oc_connect.connect)
            # request_text rejects model mismatches and any finish reason except stop.
            answer = result["text"]
            info.update(finish_reason="stop")
        stage = "receipt"
        if model in gpt.PROVIDERS or model in sc.PROVIDERS:
            answer = _receipt(info, args, report)
        require(isinstance(answer, str) and answer.strip() and not delegate._CREDENTIAL.search(answer),
                "unsafe_or_empty_answer")
        return dict(info, status="success", text=answer)
    except (Exception, KeyboardInterrupt) as exc:
        code = gpt.safe_code(exc)
        if stage == "xmu" and isinstance(exc, RuntimeError):
            code = delegate._reason(exc)
            if isinstance(exc, endpoints.TruncatedReply) and exc.kind in ("output_limit", "short_read", "response_size"):
                info.update(truncation=exc.kind)
        started = context.get("started") or stage == "receipt"
        return dict(info, status="stopped_do_not_resend" if started else "blocked", stage=stage,
                    delivery=context.get("delivery", "unknown" if started else "not_sent"), code=code)
