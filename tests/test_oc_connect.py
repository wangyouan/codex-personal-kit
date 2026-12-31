"""Offline transport tests. Neither addresses nor model credentials are resolved."""

from contextvars import Context
from http.client import HTTPConnection, HTTPSConnection
from pathlib import Path
import socket
import ssl
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"))
try:
    import oc_connect as oc
finally:
    sys.path.pop(0)


class ConnectTests(unittest.TestCase):
    def setUp(self):
        for name in ("socket.getaddrinfo", "socket.create_connection", "socket.socket.connect"):
            blocked = self.enterContext(patch(name, side_effect=AssertionError("network disabled")))
            self.addCleanup(blocked.assert_not_called)
        self.conn = HTTPSConnection("example.invalid", timeout=10, context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
        self.conn.request = Mock(side_effect=AssertionError("unexpected HTTP request"))
        self.addCleanup(self.conn.request.assert_not_called)
        self.conn.connect = Mock()

    def test_unscoped_unmodified_and_context_restored(self):
        self.conn.connect.side_effect = TimeoutError()
        with self.assertRaises(ValueError), oc.retry_scope():
            raise ValueError()
        with self.assertRaises(TimeoutError):
            oc.connect(self.conn)
        self.conn.connect.assert_called_once_with()
        self.assertEqual(self.conn.timeout, 10)

    def test_transient_only_once_and_same_deadline(self):
        for exc in (TimeoutError(), ConnectionResetError(), socket.gaierror(socket.EAI_AGAIN, "temporary")):
            with self.subTest(exc=type(exc)), oc.retry_scope() as state:
                self.conn.timeout = 10
                self.conn.connect.reset_mock()
                self.conn.connect.side_effect = [exc, TimeoutError()]
                with patch.object(oc.time, "monotonic", side_effect=[40, 42]), self.assertRaises(TimeoutError):
                    oc.connect(self.conn)
                self.assertTrue(state.retried)
                self.assertEqual(self.conn.connect.call_count, 2)
                self.assertEqual(self.conn.timeout, 8)

    def test_old_socket_closed_before_new_socket_and_remaining_time_applied(self):
        old, new = Mock(), Mock()
        def attempt():
            if self.conn.connect.call_count == 1:
                self.conn.sock = old
                raise ConnectionResetError()
            old.close.assert_called_once_with()
            self.assertIsNone(self.conn.sock)
            self.assertEqual(self.conn.timeout, 8)
            self.conn.sock = new
        self.conn.connect.side_effect = attempt
        with patch.object(oc.time, "monotonic", side_effect=[20, 22, 23]), oc.retry_scope() as state:
            oc.connect(self.conn)
        self.assertTrue(state.retried)
        new.settimeout.assert_called_once_with(7)

    def test_expired_budget_before_or_after_second_connect(self):
        for times in ([1, 11], [1, 5, 11]):
            self.conn.timeout = 10
            self.conn.connect.reset_mock()
            self.conn.connect.side_effect = [TimeoutError(), None]
            with patch.object(oc.time, "monotonic", side_effect=times), oc.retry_scope() as state:
                with self.assertRaises(TimeoutError):
                    oc.connect(self.conn)
                self.assertEqual(self.conn.connect.call_count, len(times) - 1)
                self.assertEqual(state.retried, len(times) == 3)

    def test_other_failures_never_retried(self):
        for exc in (ssl.SSLCertVerificationError(), ssl.SSLError(), OSError(), ConnectionRefusedError(),
                    BrokenPipeError(), socket.gaierror(socket.EAI_NONAME, "unknown"), ValueError()):
            self.conn.connect.reset_mock()
            self.conn.connect.side_effect = exc
            with self.subTest(exc=type(exc)), oc.retry_scope() as state, self.assertRaises(type(exc)):
                oc.connect(self.conn)
            self.assertFalse(state.retried)
            self.conn.connect.assert_called_once_with()

    def test_tunnel_rejected_before_connect(self):
        self.conn.set_tunnel("example.invalid")
        with oc.retry_scope() as state, self.assertRaisesRegex(ValueError, "tunnel_denied"):
            oc.connect(self.conn)
        self.assertFalse(state.retried)
        self.conn.connect.assert_not_called()

    def test_http_and_previously_used_https_not_retryable(self):
        self.conn.putrequest("POST", "/")
        self.conn.close()
        for conn in (self.conn, HTTPConnection("example.invalid", timeout=10)):
            conn.connect = Mock(side_effect=TimeoutError())
            with oc.retry_scope() as state, self.assertRaises(TimeoutError):
                oc.connect(conn)
            self.assertFalse(state.retried)
            conn.connect.assert_called_once_with()

    def test_nested_and_separate_contexts(self):
        self.conn.connect.side_effect = [TimeoutError(), None, TimeoutError(), TimeoutError()]
        with oc.retry_scope() as state:
            oc.connect(self.conn)
            with oc.retry_scope() as inner, self.assertRaises(TimeoutError):
                self.assertIs(state, inner)
                oc.connect(self.conn)
            with self.assertRaises(TimeoutError):
                Context().run(oc.connect, self.conn)
        with oc.retry_scope() as fresh:
            self.assertFalse(fresh.retried)
        self.assertEqual(self.conn.connect.call_count, 4)


if __name__ == "__main__":
    unittest.main()
