"""Enrolled Windows workstation: one reviewed public text task through a private OpenCode process."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

import delegate
import oc_bridge
import oc_connect
import oc_events
import oc_sources
import openai_direct as gpt
from scnet_batch import local
from scnet_guard import GuardError, require


def executable():
    """Only a workstation enrolled outside the portable skill may dispatch."""
    base = Path.home() / "AppData"
    profile = local(base / "Local/CodexResearch/opencode-host.json")
    require(os.name == "nt" and profile.is_file(), "host_not_enrolled")
    config = json.loads(profile.read_bytes())
    require(config["computer"] == os.environ.get("COMPUTERNAME") and config["version"] == "2.7.0",
            "host_or_version")
    exe = base / "Roaming/npm/node_modules/@opencode/cli/bin/opencode.exe"
    with exe.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    require(digest.hexdigest() == config["sha256"], "revalidate_opencode")
    return exe


def check_prior(provider, previous):
    if previous is None:
        return
    for prior in previous.split(","):
        require(prior in delegate.MODELS or prior in delegate.PRIOR_ONLY, "unknown_prior")
        family = delegate._model_family(provider)
        other = delegate._model_family(prior)
        require(family and other and family != other
                and delegate._platform(provider) != delegate._platform(prior), "not_independent")


def validate(args):
    p = args.provider
    if p.startswith("openai-"):
        require(args.grant_only, "grant_only_required")
    else:
        require(not args.grant_only, "grant_provider_mismatch")
    if p.startswith("scnet-"):
        require(args.scnet_free_only, "free_only_required")
    else:
        require(not args.scnet_free_only, "free_provider_mismatch")
    check_prior(p, args.independent_of)
    if args.ids is not None:
        items = args.ids.split(",")
        require(len(set(items)) == len(items) and all(s.strip() == s and s for s in items), "invalid_ids")
    if args.end_marker is not None:
        require(re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", args.end_marker), "invalid_marker")
    source = local(args.input)
    target = local(args.job_dir)
    require(target.parent.is_dir() and not os.path.lexists(target)
            and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,79}", target.name), "invalid_or_claimed_job")
    require(source.is_file() and source.stat().st_size <= 192 * 1024, "invalid_file")
    raw = source.read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        result = oc_sources.run(p, args.task, raw, Path(tmp), apply=False, max_output=args.max_output)
        require(result["status"] == "preview", result.get("code", "preview_failed"))
    return raw, target


def dispatch(args):
    # Resolve before consent, exclusions and receipts. Never try a second provider.
    if args.provider == "openai-auto":
        require(args.task in gpt.TASKS, "model_task_mismatch")
        provider = gpt.PROVIDERS[gpt.TASKS[args.task]]
        args = argparse.Namespace(**(vars(args) | {"provider": provider}))
    raw, job = validate(args)
    model = oc_sources.MODELS[args.provider]
    info = dict(job=job.name, provider=args.provider, model=model, task=args.task,
                platform=delegate._platform(args.provider), family=delegate._model_family(args.provider),
                transport="opencode", scope="public")
    if not args.apply:
        return dict(info, status="preview")
    require(args.cleared_public, "clearance_required")
    exe = executable()
    job.mkdir()
    gpt.write_new(job / "started.json", dict(info, at=datetime.now(timezone.utc).isoformat(),
                                        sha256=hashlib.sha256(raw).hexdigest()))
    record = dict(info, status="blocked", delivery="not_sent")
    events = job / "events.partial.jsonl"
    work = job / "controller"
    work.mkdir()
    invoked = False

    def invoke():
        nonlocal invoked
        invoked = True
        record.update(status="stopped_do_not_resend", delivery="unknown")
        with oc_connect.retry_scope() as state:
            result = oc_sources.run(args.provider, args.task, raw, work, apply=True, max_output=args.max_output)
        record["connect_retried"] = state.retried
        if result["status"] != "success":
            record.update(result)
            return result
        record.update(delivery="response_received", actual_model=result["model"],
                      provider_finish=result["finish_reason"])
        for name in ("response_id", "reservation_id"):
            if name in result:
                record[name] = result[name]
        gpt.write_new(job / "source.partial.json", result)
        return result

    try:
        prompt = raw.decode("utf-8-sig").strip()
        oc_bridge.launch(exe, model, prompt, invoke, events)
        answer = json.loads((job / "source.partial.json").read_bytes())
        require(answer["provider"] == args.provider and answer["model"] == record["actual_model"],
                "receipt_mismatch")
        try:
            checked = oc_events.verify(events.read_bytes(), answer["text"], args.end_marker,
                                       args.ids.split(",") if args.ids else None)
        except ValueError as exc:
            raise GuardError(str(exc)) from None
        record.update(checked)
        final = dict(record, status="success")
        gpt.write_new(job / "result.json", dict(final, text=answer["text"]))
        record = final
    except (Exception, KeyboardInterrupt) as exc:
        if (not invoked and isinstance(exc, GuardError) and str(exc) == "cli_exit"
                and record["delivery"] == "not_sent" and oc_events.loopback_denied(events)):
            record.update(stage="local_bridge", code="loopback_access_denied", cli_code="cli_exit")
        record.setdefault("code", str(exc) if isinstance(exc, GuardError) else "local_failure")
        record.setdefault("provider_finish", "unknown")
    gpt.write_new(job / "status.json", record)
    return record


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--provider", choices=(*oc_sources.MODELS, "openai-auto"), required=True,
                   help="openai-auto selects one grant-only GPT model by task, with no fallback.")
    p.add_argument("--task", required=True)
    p.add_argument("--input", required=True)
    p.add_argument("--job-dir", required=True, help="New job directory, never reuse or rename a failed job.")
    p.add_argument("--independent-of", help="Actual prior provider IDs, comma separated")
    p.add_argument("--max-output", type=int)
    p.add_argument("--ids", help="Expect a JSON array with these ordered, comma-separated string IDs")
    p.add_argument("--end-marker", help="Require this exact last line after the answer")
    for flag in ("grant-only", "scnet-free-only", "cleared-public", "apply"):
        p.add_argument("--" + flag, action="store_true")
    try:
        result = dispatch(p.parse_args(argv))
    except (Exception, KeyboardInterrupt) as exc:
        result = dict(status="blocked" if isinstance(exc, GuardError) else "unconfirmed",
                      code=str(exc) if isinstance(exc, GuardError) else "check_job_directory")
    print(json.dumps(result, ensure_ascii=True))
    return int(result["status"] not in ("success", "preview"))


if __name__ == "__main__":
    sys.exit(main())
