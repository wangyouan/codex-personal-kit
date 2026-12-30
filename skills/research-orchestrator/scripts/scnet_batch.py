"""Serial SCNet batch driver for cleared public or synthetic records. Offline preview by default."""

import argparse
from collections import Counter
from contextlib import contextmanager
import csv
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from types import SimpleNamespace
import unicodedata

import scnet_direct as direct
from scnet_guard import CST, GuardError, PROVIDERS, require


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def digest(raw):
    return sha256(raw).hexdigest()


def local(path):
    """Reject network paths, sync roots, links and shared file aliases."""
    path = Path(os.path.abspath(path))
    require(not path.drive.startswith("\\") and not any("onedrive" in p.lower() for p in path.parts),
            "local_path_required")
    if os.name == "nt":
        import ctypes
        require(ctypes.windll.kernel32.GetDriveTypeW(path.anchor) == 3
                and all(":" not in part and part == part.rstrip(". ") for part in path.parts[1:]),
                "local_path_required")
    for p in (path, *path.parents):
        if os.path.lexists(p):
            info = p.lstat()
            require(not p.is_symlink() and not getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
                    and (stat.S_ISDIR(info.st_mode) or (stat.S_ISREG(info.st_mode) and info.st_nlink == 1)),
                    "unsafe_path")
    return path


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".jsonl":
            for line in stream:
                row = json.loads(line, object_pairs_hook=direct.unique)
                require(isinstance(row, dict), "invalid_record")
                yield row
        else:
            require(path.suffix.lower() == ".csv", "csv_or_jsonl_required")
            reader = csv.DictReader(stream, strict=True)
            fields = reader.fieldnames
            require(fields and len(fields) == len(set(fields)), "invalid_csv_header")
            for row in reader:
                require(None not in row and None not in row.values(), "invalid_csv_row")
                yield row


def load(args):
    """Preflight the entire immutable input, even when this invocation has a limit."""
    require(args.scnet_free_only and not os.environ.get("RESEARCH_WORKER"), "worker_or_free_only")
    require(not args.apply or args.cleared_public, "clearance_required")
    require(args.limit is None or args.limit > 0, "invalid_limit")
    require(args.id_col and args.text_col and args.id_col != args.text_col, "invalid_columns")
    _, disabled = direct.delegate._preferences()
    require(PROVIDERS[args.model] not in disabled, "provider_disabled")
    prompt = local(args.prompt).read_bytes().decode("utf-8-sig")
    require(prompt.strip(), "empty_prompt")
    records = {}
    for row in rows(local(args.input)):
        rid = row.get(args.id_col)
        require(type(rid) in (str, int), "missing_or_invalid_id")
        rid = unicodedata.normalize("NFC", str(rid))
        require(re.fullmatch(r"[\w.-]{1,128}", rid) and not direct.delegate._CREDENTIAL.search(rid),
                "invalid_id")
        require(rid not in records, "duplicate_id")
        text = row.get(args.text_col)
        require(isinstance(text, str) and text.strip(), "missing_text")
        direct.prepare(args.model, False, args.task, raw=brief(prompt, text))
        records[rid] = text
    require(records, "empty_batch")
    # Key on content and stable IDs, not line positions, filenames or chunk size.
    manifest = dict(version=1, model=args.model, task=args.task, id_col=args.id_col,
                    text_col=args.text_col, prompt=digest(prompt.encode()),
                    records=digest(encode({rid: digest(text.encode()) for rid, text in records.items()})))
    return prompt, records, manifest


def brief(prompt, text):
    return (prompt + "\n\n" + text).encode("utf-8")


@contextmanager
def journal(root, resume, apply):
    """Create exclusively, or lock the existing journal before checking any work."""
    if not resume:
        require(not os.path.lexists(root), "batch_exists_use_resume")
        if not apply:
            yield None
            return
        root.mkdir(parents=True, exist_ok=False)
        (root / "records").mkdir()
    path = local(root / "progress.jsonl")
    if resume:
        require(path.is_file() and local(root / "records").is_dir(), "missing_checkpoint")
    mode = ("r+b" if apply else "rb") if resume else "x+b"
    with path.open(mode) as stream:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise GuardError("batch_busy") from None
        # Closing the descriptor releases the lock, including on process termination.
        yield stream


def append(stream, event):
    raw = encode(dict(event, checksum=digest(encode(event)))) + b"\n"
    stream.seek(0, os.SEEK_END)
    require(stream.write(raw) == len(raw), "checkpoint_write")
    stream.flush()
    os.fsync(stream.fileno())


def read_event(line):
    require(line.endswith(b"\n"), "damaged_checkpoint")
    event = json.loads(line, object_pairs_hook=direct.unique)
    require(isinstance(event, dict), "damaged_checkpoint")
    checksum = event.pop("checksum", None)
    require(checksum == digest(encode(event)), "damaged_checkpoint")
    return event


def folder(root, rid):
    # A record directory is an independent claim if the journal loses a whole suffix.
    return root / "records" / digest(rid.encode())


def recover(stream, root, manifest, records):
    require(read_event(stream.readline()) == manifest, "batch_definition_changed")
    states = {}
    for line in stream:
        item = read_event(line)
        rid, state = item.get("id"), item.get("state")
        require(rid in records, "unknown_id")
        if state == "started":
            require(rid not in states, "duplicate_start")
        else:
            require(states.get(rid) == "started" and state in ("success", "pending", "failed"),
                    "invalid_transition")
        if state == "success":
            output = local(folder(root, rid) / "receipt.json")
            require(output.is_file() and digest(output.read_bytes()) == item.get("receipt"),
                    "missing_or_changed_receipt")
        states[rid] = state
    expected = {folder(root, rid).name for rid in states}
    for entry in (root / "records").iterdir():
        require(entry.name in expected and local(entry).is_dir(), "orphaned_record")
    # A bare start, even with a result file present, is never permission to send.
    return {rid: "pending" if state == "started" else state for rid, state in states.items()}


def record_result(args, path, result):
    if result["status"] == "success":
        raw = local(path).read_bytes()
        saved = json.loads(raw, object_pairs_hook=direct.unique)
        require(saved["status"] == "success" and saved["model"] == args.model
                and saved["provider"] == PROVIDERS[args.model] and saved["task"] == args.task
                and saved["reservation_id"] == result["reservation_id"]
                and saved["transport"] == "direct" and saved["scope"] == "public"
                and isinstance(saved["text"], str) and saved["text"].strip(), "receipt_mismatch")
        return dict(state="success", receipt=digest(raw)), False
    # Only a failure which the direct controller has durably isolated permits
    # continuing this run. A rate limit pauses the queue without retrying.
    info = {k: result[k] for k in ("status", "stage", "code", "delivery", "hold", "phase",
                                 "http_status", "failed_at") if k in result}
    for field, pattern in (("reservation_id", r"[a-f0-9]{32}"), ("request_ref", r"[a-fA-F0-9]{16,32}")):
        value = result.get(field)
        if isinstance(value, str) and re.fullmatch(pattern, value):
            info[field] = value
    isolated = result["status"] == "stopped_do_not_resend" and result.get("hold") == "frozen"
    state = "failed" if result["status"] == "blocked" or result.get("hold") == "settled" else "pending"
    return dict(info, state=state), not isolated or info.get("http_status") == 429


def batch(args):
    prompt, records, manifest = load(args)
    root = local(args.batch_dir)
    started = 0
    stop = None
    with journal(root, args.resume, args.apply) as stream:
        if args.resume:
            states = recover(stream, root, manifest, records)
        else:
            states = {}
            if args.apply:
                append(stream, manifest)
        eligible = [rid for rid in records if rid not in states][:args.limit]
        if args.apply:
            for rid in eligible:
                row = folder(root, rid)
                output = row / "receipt.json"
                # Write-ahead checkpoint and exclusive claim precede ALL provider calls.
                append(stream, dict(id=rid, state="started", at=datetime.now(CST).isoformat(),
                                    result=output.relative_to(root).as_posix()))
                row.mkdir(exist_ok=False)
                started += 1
                request = SimpleNamespace(action="request", model=args.model, task=args.task,
                                          scnet_free_only=args.scnet_free_only, apply=args.apply,
                                          cleared_public=args.cleared_public, output=str(output))
                result = direct.run(request, raw=brief(prompt, records[rid]))
                event, halt = record_result(args, output, result)
                append(stream, dict(event, id=rid, at=datetime.now(CST).isoformat()))
                states[rid] = event["state"]
                if halt:
                    stop = event.get("code", "controller_stop")
                    break
    counts = Counter(states.values())
    left = len(records) - len(states)
    status = "preview" if not args.apply else (
        "attention" if stop or counts["failed"] or counts["pending"] else "partial" if left else "success")
    return dict(status=status, model=args.model, total=len(records), started_now=started,
                success=counts["success"], failed=counts["failed"], pending=counts["pending"],
                never_started=left, selected=len(eligible), stop=stop)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--model", choices=PROVIDERS, required=True)
    cli.add_argument("--scnet-free-only", action="store_true", required=True)
    cli.add_argument("--task", choices=direct.TASKS, required=True)
    cli.add_argument("--input", required=True)
    cli.add_argument("--prompt", required=True)
    cli.add_argument("--batch-dir", required=True)
    cli.add_argument("--id-col", default="id")
    cli.add_argument("--text-col", default="text")
    cli.add_argument("--limit", type=int)
    cli.add_argument("--resume", action="store_true")
    cli.add_argument("--cleared-public", action="store_true")
    cli.add_argument("--apply", action="store_true")
    args = cli.parse_args(argv)
    try:
        report = batch(args)
    except GuardError as exc:
        report = dict(status="stopped", code=exc.args[0])
    except (ValueError, TypeError, KeyError, csv.Error, RecursionError):
        report = dict(status="stopped", code="invalid_input_or_checkpoint")
    except OSError:
        report = dict(status="stopped", code="local_io_error")
    except KeyboardInterrupt:
        report = dict(status="stopped", code="interrupted")
    print(json.dumps(report))
    return int(report["status"] in ("stopped", "attention"))


if __name__ == "__main__":
    sys.exit(main())
