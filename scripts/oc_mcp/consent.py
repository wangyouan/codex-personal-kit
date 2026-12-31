"""Fail-closed one-shot confirmation in the current Windows desktop.

MessageBoxW has no time limit. Only a disposable child owns the dialog.
No clicks are generated, and a late return can never authorize a job.
"""
from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import unicodedata


_TITLE = "OpenCode · 仅确认本次操作"
_FLAGS = 0x04 | 0x30 | 0x100 | 0x10000 | 0x40000  # Yes/No, warning, No default, foreground, topmost
_YES, _NO = 6, 7
_SYSTEM32 = 0x800
_UOI_FLAGS, _UOI_IO, _WSF_VISIBLE = 1, 6, 1
_active = threading.Lock()
_expired = threading.Event()
_RESPONSES = {b"yes": "yes", b"no": "no", b"timeout": "timeout", b"unavailable": "unavailable"}
_MAX_FRAME = 1 + 900 * 3  # timeout byte + UTF-8, bounded by 900 UTF-16 code units


class _ObjectFlags(ct.Structure):
    _fields_ = [("inherit", wt.BOOL), ("reserved", wt.BOOL), ("flags", wt.DWORD)]


def _interactive(user):
    """Only check visibility and input flags. Do not inspect user windows."""
    kernel = ct.WinDLL("kernel32.dll", winmode=_SYSTEM32, use_last_error=True)
    kernel.GetCurrentThreadId.argtypes = []
    kernel.GetCurrentThreadId.restype = wt.DWORD
    user.GetThreadDesktop.argtypes = [wt.DWORD]
    user.GetThreadDesktop.restype = wt.HANDLE
    user.GetProcessWindowStation.argtypes = []
    user.GetProcessWindowStation.restype = wt.HANDLE
    query = user.GetUserObjectInformationW
    query.argtypes = [wt.HANDLE, ct.c_int, wt.LPVOID, wt.DWORD, ct.POINTER(wt.DWORD)]
    query.restype = wt.BOOL
    station = user.GetProcessWindowStation()
    desktop = user.GetThreadDesktop(kernel.GetCurrentThreadId())
    flags, receiving, size = _ObjectFlags(), wt.BOOL(), wt.DWORD()
    return bool(station and desktop
                and query(station, _UOI_FLAGS, ct.byref(flags), ct.sizeof(flags), ct.byref(size))
                and flags.flags & _WSF_VISIBLE
                and query(desktop, _UOI_IO, ct.byref(receiving), ct.sizeof(receiving), ct.byref(size))
                and receiving.value)


def _dialog(message, deadline):
    user = ct.WinDLL("user32.dll", winmode=_SYSTEM32, use_last_error=True)
    box = user.MessageBoxW
    box.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.UINT]
    box.restype = ct.c_int
    if not _interactive(user) or _expired.is_set() or time.monotonic() >= deadline:
        return "unavailable"
    value = box(None, message, _TITLE, _FLAGS)
    if value == _YES and _interactive(user):
        return "yes"
    return "no" if value == _NO else "unavailable"


def _valid(text):
    if type(text) is not str or not 0 < len(text) <= 900 or not text.strip():
        return False
    if any(ch != "\n" and unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Zl", "Zp")
           for ch in text):
        return False
    lines = text.split("\n")
    return (len(lines) <= 20 and len(text.encode("utf-16-le")) <= 1800
            and all(len(line.encode("utf-16-le")) <= 320 for line in lines))


def confirm(message: str, timeout: int = 150) -> str:
    """Child only. Never queue another prompt behind a live or expired one."""
    if (sys.platform != "win32" or type(timeout) is not int or not 1 <= timeout <= 150
            or not _valid(message) or not _active.acquire(blocking=False)):
        return "unavailable"
    try:
        if _expired.is_set():
            return "timeout"
        deadline = time.monotonic() + timeout
        done = threading.Event()
        answer = "unavailable"

        def worker():
            nonlocal answer
            try:
                answer = _dialog(message, deadline)
            except Exception:
                answer = "unavailable"
            finally:
                done.set()

        threading.Thread(target=worker, daemon=True).start()
        if not done.wait(max(0, deadline - time.monotonic())) or time.monotonic() >= deadline:
            _expired.set()
            return "timeout"
        return answer if answer in ("yes", "no") else "unavailable"
    except Exception:
        _expired.set()
        return "unavailable"
    finally:
        _active.release()


@contextmanager
def _pinned_script(script, expected_hash):
    """Deny writes and replacement between verifying and executing this script."""
    if (not script.is_absolute() or script.name != "consent.py" or script.is_symlink()
            or script.is_junction() or not script.is_file() or script.parent.is_symlink()
            or script.parent.is_junction()):
        raise ValueError
    kernel = ct.WinDLL("kernel32.dll", winmode=_SYSTEM32, use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID, wt.DWORD, wt.DWORD, wt.HANDLE]
    create.restype = wt.HANDLE
    kernel.CloseHandle.argtypes = [wt.HANDLE]
    kernel.CloseHandle.restype = wt.BOOL
    # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING. No inheritable handles.
    handle = create(str(script), 0x80000000, 1, None, 3, 0, None)
    if not handle or handle == ct.c_void_p(-1).value:
        raise OSError
    try:
        if hashlib.sha256(script.read_bytes()).hexdigest() != expected_hash:
            raise ValueError
        yield
    finally:
        kernel.CloseHandle(handle)


def _exchange(child, frame, cancelled, deadline):
    def stop():
        state = cancelled()
        if state is not False:
            return "cancelled" if state is True else "unavailable"
        if time.monotonic() >= deadline:
            return "timeout"

    try:
        reason = stop()
        if reason:
            return reason
        if child.stdin.write(frame) != len(frame):
            return "unavailable"
        child.stdin.close()
        while True:
            reason = stop()
            if reason:
                return reason
            try:
                code = child.wait(timeout=min(.1, max(0, deadline - time.monotonic())))
                break
            except subprocess.TimeoutExpired:
                continue
        if code != 0:
            return "unavailable"
        data = child.stdout.read(max(map(len, _RESPONSES)) + 1)
        return stop() or _RESPONSES.get(data, "unavailable")
    finally:
        # Windows Popen.kill targets only this child's process handle.
        if child.poll() is None:
            child.kill()
            child.wait()


def isolated_confirm(message, cancelled, expected_hash, timeout=150):
    """Run one pinned dialog. An expired or disconnected request cannot affect the next."""
    if (sys.platform != "win32" or type(timeout) is not int or not 1 <= timeout <= 150
            or not _valid(message) or not callable(cancelled) or type(expected_hash) is not str
            or len(expected_hash) != 64 or not _active.acquire(blocking=False)):
        return "unavailable"
    try:
        deadline = time.monotonic() + timeout
        state = cancelled()
        if state is not False:
            return "cancelled" if state is True else "unavailable"
        script, exe = Path(__file__), Path(sys.executable)
        root = os.environ["SYSTEMROOT"]
        if (not exe.is_absolute() or not exe.is_file() or exe.is_symlink() or exe.is_junction()
                or not Path(root).is_absolute()):
            return "unavailable"
        with _pinned_script(script, expected_hash):
            with subprocess.Popen(
                [str(exe), "-I", "-S", "-B", str(script), "--dialog-only"],
                cwd=script.parent, env={"SYSTEMROOT": root}, shell=False, close_fds=True,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            ) as child:
                return _exchange(child, bytes([timeout]) + message.encode("utf-8"), cancelled, deadline)
    except Exception:
        return "unavailable"
    finally:
        _active.release()


def _child():
    if not (sys.platform == "win32" and sys.flags.isolated and sys.flags.no_site
            and sys.dont_write_bytecode and sys.argv[1:] == ["--dialog-only"]
            and set(os.environ) == {"SYSTEMROOT"} and Path.cwd() == Path(__file__).parent):
        raise ValueError
    frame = sys.stdin.buffer.read(_MAX_FRAME + 1)
    if not 1 < len(frame) <= _MAX_FRAME:
        raise ValueError
    response = confirm(frame[1:].decode("utf-8"), timeout=frame[0]).encode("ascii")
    if response not in _RESPONSES:
        raise ValueError
    sys.stdout.buffer.write(response)
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    try:
        _child()
    except Exception:
        os._exit(77)
    os._exit(0)  # Includes the timed-out dialog thread, even if the broker vanished.
