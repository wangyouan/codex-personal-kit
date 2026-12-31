"""Windows token classification only. No approval or credential access."""
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import hmac
import re
import sys


_SYSTEM32 = 0x800
_TOKEN_QUERY = 0x0008
_ERROR_NO_TOKEN = 1008
_ERROR_INSUFFICIENT_BUFFER = 122
_USER, _TYPE, _ELEVATION = 1, 8, 20
_PRIMARY = 1
# Local/domain accounts and Entra users only. System, built-in service,
# virtual service and application identities do not match either form.
_ACCOUNT = re.compile(r"S-1-(?:5-21|12-1)(?:-[0-9]{1,10}){4}")


def _bind(dll, name, result, *args):
    fn = getattr(dll, name)
    fn.argtypes, fn.restype = args, result
    return fn


def _check(ok):
    if not ok:
        raise OSError("token query failed")


def _token_state():
    kernel = ct.WinDLL("kernel32.dll", winmode=_SYSTEM32, use_last_error=True)
    security = ct.WinDLL("advapi32.dll", winmode=_SYSTEM32, use_last_error=True)
    handle_out = ct.POINTER(wt.HANDLE)
    close = _bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
    thread = _bind(kernel, "GetCurrentThread", wt.HANDLE)
    open_thread = _bind(security, "OpenThreadToken", wt.BOOL,
                        wt.HANDLE, wt.DWORD, wt.BOOL, handle_out)
    token = wt.HANDLE()
    # An impersonating thread may have different access from its process.
    # A denied query (including anonymous impersonation) is not "no token".
    if open_thread(thread(), _TOKEN_QUERY, True, ct.byref(token)):
        _check(close(token))
        return False, False, None
    _check(ct.get_last_error() == _ERROR_NO_TOKEN)

    process = _bind(kernel, "GetCurrentProcess", wt.HANDLE)
    open_process = _bind(security, "OpenProcessToken", wt.BOOL,
                         wt.HANDLE, wt.DWORD, handle_out)
    info = _bind(security, "GetTokenInformation", wt.BOOL,
                 wt.HANDLE, ct.c_int, wt.LPVOID, wt.DWORD, ct.POINTER(wt.DWORD))
    convert = _bind(security, "ConvertSidToStringSidW", wt.BOOL,
                    wt.LPVOID, ct.POINTER(wt.LPWSTR))
    free = _bind(kernel, "LocalFree", wt.LPVOID, wt.LPVOID)

    def number(kind):
        value, size = wt.DWORD(), wt.DWORD()
        _check(info(token, kind, ct.byref(value), ct.sizeof(value), ct.byref(size)))
        _check(size.value == ct.sizeof(value))
        return value.value

    _check(open_process(process(), _TOKEN_QUERY, ct.byref(token)))
    try:
        if number(_TYPE) != _PRIMARY:
            return False, False, None
        if number(_ELEVATION):
            return True, True, None
        size = wt.DWORD()
        _check(not info(token, _USER, None, 0, ct.byref(size)))
        _check(ct.get_last_error() == _ERROR_INSUFFICIENT_BUFFER)
        _check(ct.sizeof(wt.LPVOID) + 8 <= size.value <= 4096)
        buf = ct.create_string_buffer(size.value)
        _check(info(token, _USER, buf, len(buf), ct.byref(size)))
        # TOKEN_USER begins with SID_AND_ATTRIBUTES, whose first member is PSID.
        sid = wt.LPVOID.from_buffer(buf).value
        start = ct.addressof(buf)
        _check(sid and start <= sid <= start + len(buf) - 8)
        text = wt.LPWSTR()
        _check(convert(sid, ct.byref(text)))
        try:
            _check(text.value)
            return True, False, text.value
        finally:
            _check(not free(ct.cast(text, wt.LPVOID)))
    finally:
        _check(close(token))


def classify(expected_sha256: str) -> str:
    """Compare a non-elevated process owner with the installer, without logging IDs."""
    if (sys.platform != "win32" or type(expected_sha256) is not str
            or not re.fullmatch("[0-9a-f]{64}", expected_sha256)):
        return "unknown"
    try:
        primary, elevated, sid = _token_state()
        if primary is not True:
            return "isolated_or_other"
        if elevated is True:
            return "elevated"
        if elevated is not False or not isinstance(sid, str):
            return "unknown"
        if not _ACCOUNT.fullmatch(sid):
            return "isolated_or_other"
        digest = hashlib.sha256(sid.encode("ascii")).hexdigest()
        return "desktop_match" if hmac.compare_digest(digest, expected_sha256) else "isolated_or_other"
    except Exception:
        return "unknown"
