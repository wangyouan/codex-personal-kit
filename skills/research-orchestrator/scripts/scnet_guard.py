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

MAX = "SCNet-Max"
FLASH = "GLM-5.3-Flash"
PROVIDERS = {MAX: "scnet-max", FLASH: "scnet-glm-flash"}
AMD_RESERVED = {MAX: 12_000_000, FLASH: 0}
CAP = 1_000_000
CST = dt.timezone(dt.timedelta(hours=8))
FRESH = dt.timedelta(minutes=15)
WINDOW = dt.timedelta(days=7)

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


def require(condition):
    if not condition:
        raise ValueError("blocked")


def safe(path):
    require(path.is_absolute() and not path.drive.startswith("\\")
            and not any("onedrive" in p.lower() for p in path.parts))
    for p in [path, *path.parents]:
        if os.path.lexists(p):
            info = p.lstat()
            require(not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
            if p == path:
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 32768)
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
    require(source.is_file())
    exe = Path(shutil.which("pwsh.exe", mode=os.F_OK) or "")
    require(exe.is_absolute() and exe.resolve(strict=True).is_relative_to(
        Path(os.environ["ProgramFiles"]).resolve(strict=True)))
    result = subprocess.run([str(exe), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _READ],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            cwd=exe.parent, check=False, timeout=12)
    token = result.stdout.decode("ascii")
    require(result.returncode == 0 and re.fullmatch(r"sk-[!-~]{12,4093}", token)
            and not token.lower().startswith("sk-tp-"))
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
    stream.seek(0)
    stream.write(_tag(raw, key) + b"\n" + raw)
    stream.truncate()
    stream.flush()
    os.fsync(stream.fileno())


def _path(model):
    p = root() / (PROVIDERS[model] + ".grant")
    safe(p)
    return p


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


@contextmanager
def locked(model, key):
    import msvcrt
    with _path(model).open("r+b") as stream:
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            tag, raw = stream.read(32769).split(b"\n", 1)
            require(hmac.compare_digest(tag, _tag(raw, key)))
            data = json.loads(raw)
            checked = dt.datetime.fromisoformat(data["checked"])
            until = deadline(checked, data["expiry"])
            require(data["model"] == model and data["free_only"] is True and checked <= now() < until
                    and data["until"] == until.isoformat() and type(data["remaining"]) is int
                    and 0 <= data["remaining"] <= budget(model, data["lower"], data["other"]))
            before = data.copy()
            yield data
            if data != before:
                _write(stream, data, key)
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def reserve(model, key, amount, probe):
    with locked(model, key) as data:
        require(type(probe) is bool and data["state"] == ("probe" if probe else "active")
                and type(amount) is int and 0 < amount <= data["remaining"]
                and now() + dt.timedelta(minutes=3) < dt.datetime.fromisoformat(data["until"]))
        if probe:
            fresh(data["checked"])
        ticket = secrets.token_hex(16)
        data.pop("used", None)
        data.pop("stopped_at", None)
        data.update(remaining=data["remaining"] - amount, state="pending", sent=now().isoformat(),
                    probe=probe, reserved=amount, reservation_id=ticket)
    # No request can leave until the reservation has been flushed to disk.
    return ticket


def _matches(data, ticket):
    return (isinstance(ticket, str) and re.fullmatch(r"[0-9a-f]{32}", ticket)
            and ticket == data.get("reservation_id"))


def _settle(data, total):
    """Consume a single reservation under the grant lock. Never reset the grant."""
    reserved = data["reserved"]
    require(type(total) is int and type(reserved) is int and 0 < total <= reserved)
    after = data["remaining"] + reserved - total
    require(after <= budget(data["model"], data["lower"], data["other"]))
    data.pop("reservation_id")
    data.pop("stopped_at", None)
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


def mark_stopped(model, key, reservation_id):
    """A caught failure ended local delivery. No claim about upstream execution."""
    with locked(model, key) as data:
        require(data["state"] == "pending" and data["probe"] is False
                and _matches(data, reservation_id) and "stopped_at" not in data)
        data["stopped_at"] = now().isoformat()


def reconcile(model, key, checked, debit, reservation_id):
    """Operator only: verify the final platform debit for an interrupted request."""
    with locked(model, key) as data:
        require(data["state"] == "pending" and data["probe"] is False
                and _matches(data, reservation_id) and "stopped_at" in data
                and dt.datetime.fromisoformat(data["sent"]) <=
                dt.datetime.fromisoformat(data["stopped_at"]) < fresh(checked))
        return _settle(data, debit)
