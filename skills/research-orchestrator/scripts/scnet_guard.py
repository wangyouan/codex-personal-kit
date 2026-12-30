"""Local Windows interlock for one observed free grant per SCNet model.

The console switch is essential. A reservation is not a live balance check.
Unverified requests stay reserved. Only settle a matched, verified debit.
"""
import datetime as dt
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess
from contextlib import contextmanager
from copy import deepcopy

MAX = "SCNet-Max"
FLASH = "GLM-5.3-Flash"
PROVIDERS = {MAX: "scnet-max", FLASH: "scnet-glm-flash"}
AMD_RESERVED = {MAX: 12_000_000, FLASH: 0}
CAP = 1_000_000
CST = dt.timezone(dt.timedelta(hours=8))
FRESH = dt.timedelta(minutes=15)
WINDOW = dt.timedelta(days=7)
FILE_LIMIT = 32768

# No credential in argv, environment, transcript or error output. Prefer the
# existing alias and never try another source if it fails to decrypt.
_READ = r"""
$ErrorActionPreference = 'Stop'
if (-not [Console]::IsOutputRedirected -or -not $IsWindows) { exit 1 }
$path = Join-Path $HOME '.gemini/config/local/scnet.credential.xml'
if (Test-Path -LiteralPath $path) {
    $c = Import-Clixml -LiteralPath $path
    if ($c -isnot [pscredential] -or $c.UserName -cne 'scnet') { exit 1 }
} else {
    $path = Join-Path $env:LOCALAPPDATA 'SCNet/api-key.dpapi'
    $c = [pscredential]::new('scnet', (ConvertTo-SecureString (Get-Content -Raw -LiteralPath $path).Trim()))
}
[Console]::Out.Write($c.GetNetworkCredential().Password)
"""


def now():
    return dt.datetime.now(CST)


class GuardError(ValueError):
    """Only fixed, non-sensitive reason codes cross the CLI boundary."""


def require(condition, code="guard_rejected"):
    if not condition:
        raise GuardError(code)


def safe(path):
    require(path.is_absolute() and not path.drive.startswith("\\")
            and not any("onedrive" in p.lower() for p in path.parts))
    for p in [path, *path.parents]:
        if os.path.lexists(p):
            info = p.lstat()
            require(not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
            if p == path:
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= FILE_LIMIT)
            else:
                require(stat.S_ISDIR(info.st_mode))


def root():
    path = Path(os.environ["LOCALAPPDATA"])
    require(os.name == "nt" and path == Path.home() / "AppData/Local")
    return path / "SCNet"


def credential():
    base = root()
    xml = Path.home() / ".gemini/config/local/scnet.credential.xml"
    source = xml if os.path.lexists(xml) else base / "api-key.dpapi"
    safe(source)
    require(source.is_file(), "credential_missing")
    exe = Path(shutil.which("pwsh.exe", mode=os.F_OK) or "")
    require(exe.is_absolute() and exe.resolve(strict=True).is_relative_to(
        Path(os.environ["ProgramFiles"]).resolve(strict=True)))
    result = subprocess.run([str(exe), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _READ],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            cwd=exe.parent, check=False, timeout=12)
    token = result.stdout.decode("ascii")
    require(result.returncode == 0 and re.fullmatch(r"sk-[!-~]{12,4093}", token), "credential_unavailable")
    require(not token.lower().startswith("sk-tp-"), "wrong_key_type")
    return token


def budget(model, lower, other):
    require(type(lower) is int and type(other) is int and 0 <= other < lower <= 1_000_000_000)
    # Reserve the entire concurrent AMD allowance, even if it has partly been used.
    amount = min(CAP, (lower - AMD_RESERVED[model] - other) // 2)
    require(amount > 0)
    return amount


def fresh(checked):
    instant = dt.datetime.fromisoformat(checked)
    require(instant.tzinfo is not None and dt.timedelta() <= now() - instant <= FRESH)
    return instant.astimezone(CST)


def deadline(checked, expiry):
    # Do not count the expiry day. Even longer campaigns require a new observation.
    end = dt.datetime.combine(dt.date.fromisoformat(expiry), dt.time(), CST)
    return min(end - dt.timedelta(minutes=20), checked + WINDOW)


def _tag(raw, key):
    return hmac.new(key.encode("ascii"), b"scnet-free-v1\n" + raw, hashlib.sha256).hexdigest().encode()


def _write(stream, data, key):
    raw = json.dumps(data, sort_keys=True).encode()
    require(len(raw) + 65 <= FILE_LIMIT, "ledger_full")
    stream.seek(0)
    stream.write(_tag(raw, key) + b"\n" + raw)
    stream.truncate()
    stream.flush()
    os.fsync(stream.fileno())


def _path(model):
    p = root() / (PROVIDERS[model] + ".grant")
    safe(p)
    return p


def _stop_path(model):
    return root() / (PROVIDERS[model] + ".safety-stop")


def stop_on_write_failure(model):
    """Fail closed if a safety stop could not be recorded in the locked ledger."""
    path = _stop_path(model)
    safe(path)
    with path.open("xb") as stream:
        stream.write(b"Review free-only protection and the original ledger before reuse.\n")
        stream.flush()
        os.fsync(stream.fileno())


def confirm(model, key, checked, expiry, lower, other):
    seen = fresh(checked)
    until = deadline(seen, expiry)
    require(now() < until)
    limit = budget(model, lower, other)
    data = dict(model=model, checked=seen.isoformat(), expiry=expiry, until=until.isoformat(),
                lower=lower, other=other, remaining=limit, state="probe", free_only=True)
    p = _path(model)
    p.parent.mkdir(exist_ok=True)
    with p.open("xb") as stream:
        _write(stream, data, key)
    return summary(data)


def summary(data):
    report = {k: data[k] for k in ("state", "until", "remaining")}
    if data["state"] in ("pending", "audit"):
        for field in ("reservation_id", "reserved", "sent", "probe", "stopped_at"):
            if field in data:
                report[field] = data[field]
    return report


def _validate_holds(data):
    frozen = data.get("frozen", {})
    require(isinstance(frozen, dict), "ledger_invalid")
    held = 0
    for ticket, item in frozen.items():
        require(_ticket(ticket) and ticket != data.get("reservation_id")
                and type(item["reserved"]) is int and item["reserved"] > 0, "ledger_invalid")
        sent = dt.datetime.fromisoformat(item["sent"])
        require(sent.tzinfo and (item.get("stopped_at") is None
                or sent <= dt.datetime.fromisoformat(item["stopped_at"])), "ledger_invalid")
        held += item["reserved"]
    if data["state"] in ("pending", "audit"):
        require(type(data["reserved"]) is int and data["reserved"] > 0, "ledger_invalid")
        held += data["reserved"]
    require(data["remaining"] + held <= budget(data["model"], data["lower"], data["other"]),
            "ledger_invalid")


@contextmanager
def locked(model, key):
    import msvcrt
    with _path(model).open("r+b") as stream:
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            tag, raw = stream.read(FILE_LIMIT + 1).split(b"\n", 1)
            require(hmac.compare_digest(tag, _tag(raw, key)), "grant_authentication")
            data = json.loads(raw)
            checked = dt.datetime.fromisoformat(data["checked"])
            until = deadline(checked, data["expiry"])
            require(checked <= now() < until, "grant_outside_window")
            require(data["model"] == model and data["free_only"] is True
                    and data["until"] == until.isoformat() and type(data["remaining"]) is int
                    and 0 <= data["remaining"] <= budget(model, data["lower"], data["other"]),
                    "grant_invalid")
            _validate_holds(data)
            before = deepcopy(data)
            yield data
            if data != before:
                _validate_holds(data)
                _write(stream, data, key)
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


@contextmanager
def request_slot(model, key):
    """Hold a Windows process lock across a normal request, apart from the ledger lock.

    Windows allows locking a byte beyond EOF. The OS releases it even on
    process death. Only rc9 requests marked under this lock can be orphaned.
    """
    import msvcrt
    with _path(model).open("r+b") as stream:
        stream.seek(FILE_LIMIT * 2)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise GuardError("request_busy") from None
        try:
            require(not os.path.lexists(_stop_path(model)), "safety_stop")
            with locked(model, key) as data:
                if data["state"] == "pending" and data.get("slot") is True:
                    _freeze(data, data["reservation_id"], None, "interrupted")
            yield
        finally:
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def reserve(model, key, amount, probe, *, body=None):
    with locked(model, key) as data:
        require(not os.path.lexists(_stop_path(model)), "safety_stop")
        require(type(probe) is bool and data["state"] == ("probe" if probe else "active"),
                {"pending": "unresolved_or_inflight", "suspended": "safety_stop",
                 "audit": "probe_audit_required"}.get(data["state"], "grant_not_active"))
        require(type(amount) is int and 0 < amount <= data["remaining"], "reservation_denied")
        require(now() + dt.timedelta(minutes=3) < dt.datetime.fromisoformat(data["until"]), "grant_near_expiry")
        if probe:
            fresh(data["checked"])
        if body is not None:
            require(not probe and isinstance(body, bytes))
            # Local-only marker. Never keep brief contents, even for unresolved requests.
            fingerprint = hmac.new(key.encode("ascii"), b"scnet-brief\n" + body, hashlib.sha256).hexdigest()
            require(all(x.get("fingerprint") != fingerprint for x in data.get("frozen", {}).values()),
                    "duplicate_frozen_request")
            data.update(slot=True, fingerprint=fingerprint)
        ticket = secrets.token_hex(16)
        require(ticket not in data.get("frozen", {}), "reservation_collision")
        data.pop("used", None)
        data.pop("stopped_at", None)
        data.update(remaining=data["remaining"] - amount, state="pending", sent=now().isoformat(),
                    probe=probe, reserved=amount, reservation_id=ticket)
        # A stopped request must always fit, including its timestamps and reason.
        require(len(json.dumps(data).encode()) + 65 + 512 <= FILE_LIMIT, "ledger_full")
    # No request can leave until the reservation has been flushed to disk.
    return ticket


def _ticket(ticket):
    return isinstance(ticket, str) and bool(re.fullmatch(r"[0-9a-f]{32}", ticket))


def _matches(data, ticket):
    return _ticket(ticket) and ticket == data.get("reservation_id")


def _settle(data, total):
    """Consume a single reservation under the grant lock. Never reset the grant."""
    reserved = data["reserved"]
    require(type(total) is int and type(reserved) is int and 0 < total <= reserved)
    after = data["remaining"] + reserved - total
    require(after <= budget(data["model"], data["lower"], data["other"]))
    data.pop("reservation_id")
    data.pop("stopped_at", None)
    data.pop("slot", None)
    data.pop("fingerprint", None)
    data.update(remaining=after, state="active", used=total)
    return dict(summary(data), debited=total, released=reserved - total)


def complete(model, key, probe, total, reservation_id):
    with locked(model, key) as data:
        require(data["state"] == "pending" and _matches(data, reservation_id)
                and "stopped_at" not in data
                and type(probe) is bool and probe is data["probe"]
                and type(total) is int and 0 < total <= data["reserved"])
        if not probe:
            return _settle(data, total)
        # Verify the first actual platform debit before releasing any slack.
        data.update(state="audit", used=total)
        return summary(data)


def activate(model, key, checked, debit):
    with locked(model, key) as data:
        require(data["state"] == "audit" and data["probe"] is True
                and dt.datetime.fromisoformat(data["sent"]) <= fresh(checked)
                and type(debit) is int and debit == data["used"] > 0)
        if "reservation_id" in data:
            require(_matches(data, data["reservation_id"]))
            return _settle(data, debit)
        # rc7 reserved the whole amount permanently. Never reclaim old reservations.
        data["state"] = "active"
        return summary(data)


def _freeze(data, ticket, stopped_at, reason, request_ref=None, suspend=False):
    require(data["state"] == "pending" and data["probe"] is False and _matches(data, ticket),
            "reservation_mismatch")
    require(ticket not in data.get("frozen", {}), "reservation_collision")
    require(re.fullmatch(r"[a-z0-9_]{1,48}", reason))
    if stopped_at is None:
        require(data.get("slot") is True and reason == "interrupted")
    else:
        require(dt.datetime.fromisoformat(data["sent"]) <= dt.datetime.fromisoformat(stopped_at) <= now())
    item = dict(sent=data["sent"], reserved=data["reserved"], stopped_at=stopped_at, reason=reason)
    if request_ref:
        require(re.fullmatch(r"[0-9a-fA-F]{16,32}", request_ref))
        item["request_ref"] = request_ref
    if "fingerprint" in data:
        item["fingerprint"] = data.pop("fingerprint")
    # Already subtracted at reserve(). Moving a hold must never credit the account.
    data.setdefault("frozen", {})[ticket] = item
    for field in ("reservation_id", "sent", "reserved", "probe", "stopped_at", "slot"):
        data.pop(field, None)
    data["state"] = "suspended" if suspend else "active"


def mark_stopped(model, key, reservation_id, *, reason="delivery_failed", request_ref=None, suspend=False):
    with locked(model, key) as data:
        require("stopped_at" not in data)
        _freeze(data, reservation_id, now().isoformat(), reason, request_ref, suspend)


def isolate(model, key, reservation_id):
    """Explicitly migrate exactly one already stopped, numbered rc8 request."""
    with locked(model, key) as data:
        require(data.get("stopped_at") and "slot" not in data, "legacy_stop_required")
        _freeze(data, reservation_id, data["stopped_at"], "legacy_stopped")


def reconcile(model, key, checked, debit, reservation_id):
    """Operator only: verify the final platform debit for an interrupted request."""
    with locked(model, key) as data:
        require(_ticket(reservation_id), "reservation_mismatch")
        if reservation_id in data.get("frozen", {}):
            item = data["frozen"][reservation_id]
            require(item.get("stopped_at") and dt.datetime.fromisoformat(item["stopped_at"]) < fresh(checked)
                    and type(debit) is int and 0 < debit <= item["reserved"], "invalid_settlement")
            released = item["reserved"] - debit
            del data["frozen"][reservation_id]
            data["remaining"] += released
            # Do not mutate an unrelated live ticket or lift a model-level safety stop.
            return dict(summary(data), debited=debit, released=released)
        require(data["state"] == "pending" and data["probe"] is False
                and _matches(data, reservation_id) and "stopped_at" in data
                and dt.datetime.fromisoformat(data["sent"]) <=
                dt.datetime.fromisoformat(data["stopped_at"]) < fresh(checked))
        return _settle(data, debit)
