"""Single approved public brief. The trusted host owns authentication, consent,
the replay journal and every path. No keys or transport options are MCP inputs.
"""
import argparse
from collections.abc import Callable
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import tempfile

import local_opencode as oc
from scnet_guard import GuardError, require


MODELS = {
    "openai-astra": "gpt-6.3-astra",
    "openai-terra": "gpt-6.1-terra",
    "xmu-m4": "mm-m4",
    "xmu-glm": "glm-5.4",
    "scnet-max": "SCNet-Max",
    "scnet-glm-flash": "GLM-5.3-Flash",
}

_CODES = frozenset("""
invalid_request invalid_input input_size input_restricted model_task_mismatch provider_disabled
unknown_prior not_independent nested_delegation tls_logging_enabled invalid_or_claimed_job
host_not_enrolled host_or_version revalidate_opencode local_profile_required local_path_required
unsafe_path permission_denied credential_missing credential_sandbox credential_decryption_failed
credential_unavailable user_key_unavailable invalid_project_key grant_missing grant_not_bound
grant_paused guard_rejected receipt_mismatch unsafe_or_empty_answer invalid_input_or_response
loopback_access_denied cli_exit cli_timeout bridge_failed controller_stop missing_finish
incomplete_finish text_mismatch local_failure connection_error short_read timeout tls dns
truncated output_limit rate_limited quota invalid failed unavailable auth io_error interrupted
cancelled_before_send duplicate_request
""".split()) | oc.gpt.API_CODES
_STAGES = frozenset("""
input claim openai scnet xmu receipt preferences credential reserve transport ledger save
local_bridge controller
""".split())


def _failure(stage, code, delivery="unknown", blocked=False):
    if delivery not in ("not_sent", "response_received"):
        delivery = "unknown"
    return dict(status="blocked" if blocked and delivery == "not_sent" else "stopped_do_not_resend",
                stage=stage if type(stage) is str and stage in _STAGES else "controller",
                code=code if type(code) is str and code in _CODES else "guard_rejected",
                delivery=delivery)


def preview(provider_id: str, task: str, text: str, prior: str | None = None) -> dict:
    """Check the exact installed route and its input policy without reading keys."""
    try:
        require(type(provider_id) is str and provider_id in MODELS
                and oc.oc_sources.MODELS.get(provider_id) == MODELS[provider_id]
                and type(task) is str and type(text) is str
                and (prior is None or type(prior) is str), "invalid_request")
        oc.check_prior(provider_id, prior)
        with tempfile.TemporaryDirectory() as tmp:
            info = oc.oc_sources.run(provider_id, task, text.encode("utf-8"), Path(tmp), apply=False)
        require(info.get("status") == "preview", info.get("code", "guard_rejected"))
        require(info["provider"] == provider_id and info["model"] == MODELS[provider_id],
                "model_task_mismatch")
        return dict(status="preview", provider=provider_id, model=MODELS[provider_id],
                    task=task, platform=oc.delegate._platform(provider_id),
                    family=oc.delegate._model_family(provider_id))
    except (Exception, KeyboardInterrupt) as exc:
        return _failure("input", oc.gpt.safe_code(exc), "not_sent", True)


@contextmanager
def _frozen(source, raw):
    """Hold a Windows deny-write/deny-delete handle through dispatch's reread."""
    with source.open("xb") as out:
        require(out.write(raw) == len(raw), "io_error")
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes as wt
        kernel = ctypes.WinDLL("kernel32", use_last_error=True, winmode=0x800)
        create = kernel.CreateFileW
        create.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID,
                           wt.DWORD, wt.DWORD, wt.HANDLE]
        create.restype = wt.HANDLE
        kernel.CloseHandle.argtypes = [wt.HANDLE]
        handle = create(str(source), 0x80000000, 1, None, 3, 0x00200000, None)
        require(handle != wt.HANDLE(-1).value, "unsafe_path")
    try:
        require(oc.local(source).read_bytes() == raw, "receipt_mismatch")
        yield
    finally:
        if os.name == "nt":
            kernel.CloseHandle(handle)


def _receipt(job, name):
    raw = oc.local(job / name).read_bytes()
    return oc.oc_events._parse(raw.decode("utf-8"), "receipt_mismatch")


def _verified(job, raw, info, report):
    start = _receipt(job, "started.json")
    status = _receipt(job, "status.json")
    result = _receipt(job, "result.json")
    source = _receipt(job, "source.partial.json")
    provider, model = info["provider"], info["model"]
    expected = dict(job=job.name, transport="opencode", scope="public", **info)
    expected.pop("status")
    require(start["sha256"] == hashlib.sha256(raw).hexdigest()
            and all(start[k] == status[k] == v for k, v in expected.items())
            and report == status and status["status"] == "success"
            and status["delivery"] == "response_received", "receipt_mismatch")
    answer = result.pop("text")
    actual = status["actual_model"]
    grant = provider.startswith("openai-")
    finish = "completed" if grant else "stop"
    require(result == status and source["status"] == "success" and source["provider"] == provider
            and source["model"] == actual and source["text"] == answer
            and source["finish_reason"] == status["provider_finish"] == finish,
            "receipt_mismatch")
    if grant:
        require(re.fullmatch(re.escape(model) + r"(?:-\d{4}-\d\d-\d\d)?", actual)
                and re.fullmatch(r"resp_[\w-]{1,160}", source["response_id"], re.ASCII)
                and source["response_id"] == status["response_id"], "receipt_mismatch")
    else:
        require(actual == model, "receipt_mismatch")
        if provider.startswith("scnet-"):
            require(re.fullmatch("[a-f0-9]{32}", source["reservation_id"])
                    and source["reservation_id"] == status["reservation_id"], "receipt_mismatch")
    events = oc.local(job / "events.partial.jsonl").read_bytes()
    checked = oc.oc_events.verify(events, answer)
    require(all(status[k] == v for k, v in checked.items()), "receipt_mismatch")
    require(not oc.delegate._CREDENTIAL.search(answer), "unsafe_or_empty_answer")
    return dict(status="success", answer=answer, provider=provider, model=actual,
                provider_finish=finish, local_finish=checked["terminal_event"]["part"]["reason"])


def _guarded_dispatch(args, still_authorized):
    """Single-job MCP process only. CLI startup may outlive the client's approval."""
    original = oc.oc_sources.run
    consumed = cancelled = duplicate = False
    denied = _failure("controller", "cancelled_before_send", "not_sent", True)

    def approved():
        try:
            return still_authorized() is True
        except (Exception, KeyboardInterrupt):
            return False

    def guarded(*pos, apply, **kw):
        nonlocal consumed, cancelled, duplicate
        if apply is False:
            return original(*pos, apply=False, **kw)
        if apply is not True or consumed:
            duplicate = True
            return _failure("controller", "duplicate_request")
        consumed = True
        if not approved():
            cancelled = True
            return denied
        return original(*pos, apply=True, **kw)

    # The installed dispatch has no callback parameter. Its synchronous bridge
    # invokes this one function for preflight and once for the actual request.
    try:
        oc.oc_sources.run = guarded
        if not approved():
            return denied
        report = oc.dispatch(args)
    except (Exception, KeyboardInterrupt):
        if cancelled:
            return denied
        raise
    finally:
        oc.oc_sources.run = original
    if cancelled:
        return denied
    if duplicate:
        return _failure("controller", "duplicate_request")
    return report


def execute(provider_id: str, task: str, text: str, job: Path, prior: str | None = None, *,
            still_authorized: Callable[[], bool]) -> dict:
    """Only after human approval and durable claim. Do not retry any outcome."""
    info = preview(provider_id, task, text, prior)
    if info["status"] != "preview":
        return info
    phase = "claim"
    try:
        require(isinstance(job, Path) and job.is_absolute() and ".." not in job.parts
                and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,79}", job.name)
                and oc.local(job).parent.is_dir() and not os.path.lexists(job),
                "invalid_or_claimed_job")
        source = oc.local(job.with_suffix(".brief"))
        raw = text.encode("utf-8")
        args = argparse.Namespace(
            input=source, job_dir=job, provider=provider_id, task=task, independent_of=prior,
            apply=True, cleared_public=True, grant_only=provider_id.startswith("openai-"),
            scnet_free_only=provider_id.startswith("scnet-"), ids=None, end_marker=None,
            max_output=None)
        with _frozen(source, raw):
            phase = "controller"
            report = _guarded_dispatch(args, still_authorized)
        if report["status"] != "success":
            return _failure(report.get("stage"), report.get("code"), report.get("delivery"),
                            report["status"] == "blocked")
        phase = "receipt"
        return _verified(job, raw, info, report)
    except (Exception, KeyboardInterrupt) as exc:
        if phase == "receipt":
            return _failure(phase, "receipt_mismatch", "response_received")
        code = oc.gpt.safe_code(exc)
        before = phase == "claim" or (isinstance(exc, GuardError) and code in {
            "host_not_enrolled", "host_or_version", "revalidate_opencode",
            "invalid_or_claimed_job", "model_task_mismatch", "provider_disabled",
            "not_independent", "unknown_prior", "input_restricted", "input_size",
        })
        return _failure(phase, code, "not_sent" if before else "unknown", before)
