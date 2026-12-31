"""One grant-only OpenAI Responses batch. Offline preview unless --apply.

Use the same arguments and --resume to inspect the one submitted batch.
Resume never uploads a file, creates a batch or resends individual records.
"""

import argparse
from collections import Counter
import json
import os
import re
import secrets
import sys
import unicodedata

import delegate
import openai_direct as api
from scnet_batch import append, digest, encode, folder, journal, local, read_event, rows
from scnet_direct import unique
from scnet_guard import GuardError, require


ENDPOINT = "/v1/responses"
MAX_ROWS = 100
MAX_BYTES = 2 * 1024 * 1024
ACTIVE = {"validating", "in_progress", "finalizing", "cancelling"}
TERMINAL = {"completed", "expired", "cancelled", "failed"}


def load(args):
    require(args.grant_only and not os.environ.get("RESEARCH_WORKER"), "worker_or_grant_only")
    require(not args.apply or args.cleared_public, "clearance_required")
    require(args.id_col and args.text_col and args.id_col != args.text_col, "invalid_columns")
    source, template = local(args.input), local(args.prompt)
    require(source.stat().st_size <= MAX_BYTES and template.stat().st_size <= MAX_BYTES, "input_size")
    prompt = template.read_bytes().decode("utf-8-sig")
    require(prompt.strip(), "empty_prompt")
    records = {}
    for row in rows(source):
        require(len(records) < MAX_ROWS, "batch_too_large")
        rid, text = row.get(args.id_col), row.get(args.text_col)
        require(type(rid) in (str, int), "invalid_id")
        rid = unicodedata.normalize("NFC", str(rid))
        require(re.fullmatch(r"[\w.-]{1,128}", rid) and not delegate._CREDENTIAL.search(rid), "invalid_id")
        require(rid not in records, "duplicate_id")
        require(isinstance(text, str) and text.strip(), "missing_text")
        body = api.prepare(args.model, args.task, prompt + "\n\n" + text)
        require(body.get("model") == args.model and body.get("store") is False, "invalid_request")
        records[rid] = body
    require(records, "empty_batch")
    manifest = dict(version=1, service="openai-batch", model=args.model, task=args.task,
                    id_col=digest(args.id_col.encode()), text_col=digest(args.text_col.encode()),
                    prompt=digest(prompt.encode()), records=digest(encode(records)))
    return records, manifest


def requests(records, salt):
    # A per-batch nonce prevents linking the same short local IDs across uploads.
    mapping = {digest(encode([salt, rid])): rid for rid in sorted(records)}
    raw = b"".join(encode(dict(custom_id=cid, method="POST", url=ENDPOINT, body=records[rid])) + b"\n"
                   for cid, rid in mapping.items())
    require(len(raw) <= MAX_BYTES and len(mapping) == len(records), "batch_too_large")
    return raw, mapping


def identifier(value, pattern):
    require(isinstance(value, str) and re.fullmatch(pattern, value), "invalid_remote_id")
    return value


def check_batch(client, data, model, file_id, batch_id=None):
    # Validation and per-request billing errors can arrive inside a successful GET.
    require(isinstance(data, dict), "batch_mismatch")
    client.note_error(data.get("error"))
    errors = data.get("errors") or {}
    client.note_error(errors)
    for detail in errors.get("data") or []:
        client.note_error(detail)
    require(data.get("object") == "batch" and data.get("endpoint") == ENDPOINT
            and data.get("input_file_id") == file_id and data.get("completion_window") == "24h"
            and data.get("error") is None and data.get("status") in ACTIVE | TERMINAL, "batch_mismatch")
    value = identifier(data.get("id"), api.BATCH_ID)
    require(batch_id is None or value == batch_id, "batch_mismatch")
    if data.get("model") is not None:
        require(re.fullmatch(re.escape(model) + r"(?:-\d{4}-\d{2}-\d{2})?", data["model"]),
                "model_mismatch")
    return value


def submit(stream, client, raw, manifest, salt):
    # Two write-ahead barriers. A truncated suffix never enables a second POST.
    append(stream, dict(state="started", manifest=manifest, binding=digest(client.binding.encode()), salt=salt))
    upload = client.upload(raw)
    client.note_error(upload.get("error"))
    require(upload.get("object") == "file" and upload.get("purpose") == "batch"
            and upload.get("error") is None and upload.get("bytes") in (None, len(raw)), "upload_mismatch")
    file_id = identifier(upload.get("id"), api.FILE_ID)
    append(stream, dict(state="creating", file_id=file_id))
    data = client.create_batch(file_id)
    batch_id = check_batch(client, data, manifest["model"], file_id)
    append(stream, dict(state="submitted", batch_id=batch_id))
    return dict(status="submitted", remote=data["status"])


def collect(client, data, mapping):
    """Validate both files before writing. Never persist API errors or usage fields."""
    seen_files = {data["input_file_id"]}
    results = {}
    seen_responses = set()
    for name in ("error_file_id", "output_file_id"):
        if data.get(name) is None:
            continue
        fid = identifier(data[name], api.FILE_ID)
        require(fid not in seen_files, "file_mismatch")
        seen_files.add(fid)
        raw = client.download(fid)
        for line in raw.splitlines():
            row = json.loads(line.decode("utf-8"), object_pairs_hook=unique)
            require(isinstance(row, dict), "invalid_response")
            response = row.get("response") or {}
            body = response.get("body") or {}
            error = body.get("error") or row.get("error")
            client.note_error(error, response.get("status_code"))
            if row.get("error") and body.get("error"):
                client.note_error(row["error"])
            require(row.get("custom_id") in mapping, "unknown_record")
            rid = mapping[row["custom_id"]]
            require(rid not in results, "duplicate_result")
            if name == "error_file_id":
                require(isinstance(row.get("error"), dict) or
                        (isinstance(response, dict) and type(response.get("status_code")) is int
                         and 400 <= response["status_code"] < 600), "invalid_error")
                results[rid] = dict(status="failed")
            else:
                require(row.get("error") is None and isinstance(response, dict)
                        and response.get("status_code") == 200 and isinstance(response.get("body"), dict),
                        "invalid_response")
                try:
                    text = client.verify(body)
                except GuardError as exc:
                    # An API-completed request may still contain a truncated response.
                    # Preserve other rows, but never store or accept partial text.
                    if api.safe_code(exc) != "incomplete_response":
                        raise
                    results[rid] = dict(status="failed")
                    continue
                require(body["id"] not in seen_responses, "duplicate_response")
                seen_responses.add(body["id"])
                results[rid] = dict(status="success", text=text, actual_model=body["model"], response_id=body["id"])
    return results


def finish(stream, root, args, data, mapping, results):
    counts = Counter()
    hashes = {}
    for rid in mapping.values():
        item = results.get(rid, dict(status="missing"))
        counts[item["status"]] += 1
        path = local(folder(root, rid) / "receipt.json")
        receipt = dict(item, id=rid, model=args.model, provider=api.PROVIDERS[args.model],
                       task=args.task, scope="public", transport="batch", platform="openai")
        blob = encode(receipt) + b"\n"
        path.parent.mkdir(exist_ok=True)
        if path.exists():  # A previous read may have stopped before the final checkpoint.
            require(path.read_bytes() == blob, "changed_receipt")
        else:
            api.write_new(path, receipt)
        hashes[path.parent.name] = digest(blob)
    total = len(mapping)
    rc = data.get("request_counts")
    expected = dict(total=total, completed=counts["success"], failed=counts["failed"])
    consistent = rc is None or all(type(rc.get(k)) is int and rc[k] == v for k, v in expected.items())
    errors = data.get("errors")
    no_errors = not errors or (errors.get("data") == [] and not errors.get("code"))
    ok = data["status"] == "completed" and counts["success"] == total and consistent and no_errors
    report = dict(status="success" if ok else "attention", remote=data["status"], success=counts["success"],
                  failed=counts["failed"], missing=counts["missing"], counts_match=consistent)
    append(stream, dict(state="finished", report=report, receipts=hashes))
    return report


def resume(stream, root, args, records, manifest):
    history = [read_event(line) for line in stream]
    require(1 <= len(history) <= 4 and history[0].get("manifest") == manifest, "batch_definition_changed")
    stages = ["started", "creating", "submitted", "finished"]
    require([e.get("state") for e in history] == stages[:len(history)], "damaged_checkpoint")
    require(len(history) >= 3, "unconfirmed_do_not_resend")
    file_id = identifier(history[1]["file_id"], api.FILE_ID)
    batch_id = identifier(history[2]["batch_id"], api.BATCH_ID)
    if len(history) == 4:
        report = history[3]["report"]
        counters = ("success", "failed", "missing")
        require(set(report) == {"status", "remote", "counts_match", *counters}
                and report["remote"] in TERMINAL and report["status"] in ("success", "attention")
                and type(report["counts_match"]) is bool
                and all(type(report[k]) is int and report[k] >= 0 for k in counters)
                and sum(report[k] for k in counters) == len(records)
                and (report["status"] != "success" or
                     (report["success"] == len(records) and report["counts_match"] and report["remote"] == "completed")),
                "damaged_checkpoint")
        for rid in records:
            path = local(folder(root, rid) / "receipt.json")
            require(path.is_file() and digest(path.read_bytes()) == history[3]["receipts"].get(path.parent.name),
                    "missing_or_changed_receipt")
        if not args.apply:
            return dict(status="preview", checkpoint="finished")
    elif not args.apply:
        return dict(status="preview", checkpoint="submitted")
    client = api.Client(args.model, read_only=True)
    require(digest(client.binding.encode()) == history[0]["binding"], "binding_changed")
    if len(history) == 4:
        return report
    _, mapping = requests(records, history[0]["salt"])
    data = client.get_batch(batch_id)
    check_batch(client, data, args.model, file_id, batch_id)
    if data["status"] in ACTIVE:
        return dict(status="pending", remote=data["status"])
    return finish(stream, root, args, data, mapping, collect(client, data, mapping))


def batch(args):
    records, manifest = load(args)
    root = local(args.batch_dir)
    if not args.resume:
        salt = secrets.token_hex(16)
        raw, _ = requests(records, salt)
        if args.apply:
            require(not os.path.lexists(root), "batch_exists_use_resume")
            client = api.Client(args.model)
    with journal(root, args.resume, args.apply) as stream:
        if args.resume:
            report = resume(stream, root, args, records, manifest)
        elif args.apply:
            with (root / ".gitignore").open("x", encoding="ascii") as ignore:
                ignore.write("*\n")
            report = submit(stream, client, raw, manifest, salt)
        else:
            report = dict(status="preview", checkpoint="new")
    return dict(report, model=args.model, total=len(records))


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--model", choices=api.PROVIDERS, required=True)
    cli.add_argument("--task", choices=api.TASKS, required=True)
    cli.add_argument("--grant-only", action="store_true", required=True)
    cli.add_argument("--input", required=True)
    cli.add_argument("--prompt", required=True)
    cli.add_argument("--batch-dir", required=True)
    cli.add_argument("--id-col", default="id")
    cli.add_argument("--text-col", default="text")
    cli.add_argument("--resume", action="store_true")
    cli.add_argument("--cleared-public", action="store_true")
    cli.add_argument("--apply", action="store_true")
    args = cli.parse_args(argv)
    try:
        report = batch(args)
    except (Exception, KeyboardInterrupt) as exc:
        report = dict(status="stopped", code=api.safe_code(exc))
    print(json.dumps(report))
    return int(report["status"] in ("stopped", "attention"))


if __name__ == "__main__":
    sys.exit(main())
