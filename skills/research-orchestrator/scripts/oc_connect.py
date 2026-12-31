"""Optional pre-HTTP connect retry for a single controlled OpenCode job."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import errno
from http.client import HTTPSConnection
import math
import socket
import ssl
import time


@dataclass
class _State:
    retried: bool = False


_current = ContextVar("oc_connect_scope", default=None)


@contextmanager
def retry_scope():
    """Nested helpers share the enclosing job's single reconnect allowance."""
    state = _current.get() or _State()
    token = _current.set(state)
    try:
        yield state
    finally:
        _current.reset(token)


def _transient(exc):
    if isinstance(exc, ssl.SSLError):
        return False
    if isinstance(exc, socket.gaierror):
        return exc.errno == socket.EAI_AGAIN
    return (isinstance(exc, (TimeoutError, ConnectionResetError))
            or exc.errno in (errno.ETIMEDOUT, errno.ECONNRESET)
            or getattr(exc, "winerror", None) in (10060, 10054))


def _unused(conn):
    # CPython http.client retains _method after request(), even across close().
    # Unknown implementations or changed internal state fail closed for retry.
    return (getattr(conn, "_tunnel_host", True) is None
            and getattr(conn, "_method", True) is None
            and getattr(conn, "_HTTPConnection__state", None) == "Idle"
            and getattr(conn, "_HTTPConnection__response", True) is None
            and getattr(conn, "_buffer", None) == [])


def connect(conn):
    """Only establish transport. The caller owns its one request and response."""
    state = _current.get()
    if state is None or type(conn) is not HTTPSConnection:
        return conn.connect()
    if conn._tunnel_host is not None:
        raise ValueError("tunnel_denied")
    timeout = conn.timeout
    if (state.retried or conn.sock is not None or not _unused(conn)
            or not isinstance(timeout, (int, float)) or not 0 < timeout < math.inf):
        return conn.connect()
    deadline = time.monotonic() + timeout
    try:
        return conn.connect()
    except OSError as exc:
        if not _transient(exc) or not _unused(conn):
            raise
        conn.close()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise
    conn.timeout = remaining
    state.retried = True
    result = conn.connect()
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        conn.close()
        raise TimeoutError("connect_deadline")
    if conn.sock is not None:
        conn.sock.settimeout(remaining)
    return result
