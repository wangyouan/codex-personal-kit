"""Tests never call a real dialog or interact with the desktop."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "oc_mcp"))
try:
    import consent
finally:
    sys.path.pop(0)


class ConsentTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(consent.sys, "platform", "win32"))
        self.enterContext(patch.object(consent, "_expired", threading.Event()))
        self.user = Mock()
        self.dll = self.enterContext(patch.object(consent.ct, "WinDLL", return_value=self.user, create=True))
        self.interactive = self.enterContext(patch.object(consent, "_interactive", return_value=True))
        self.box = self.user.MessageBoxW

    def test_explicit_yes_or_no_only(self):
        for code, expected in ((6, "yes"), (7, "no"), (0, "unavailable"), (1, "unavailable")):
            self.box.return_value = code
            self.assertEqual(consent.confirm("合成测试\n仅限本次"), expected)
        self.assertEqual(self.dll.call_args.args, ("user32.dll",))
        self.assertEqual(self.dll.call_args.kwargs["winmode"], 0x800)
        _, text, title, flags = self.box.call_args.args
        self.assertEqual(text, "合成测试\n仅限本次")
        self.assertIn("OpenCode", title)
        self.assertEqual(flags & 15, 4)
        self.assertEqual(flags & 0x300, 0x100)
        self.assertEqual(flags & 0x50000, 0x50000)

    def test_no_interactive_desktop(self):
        self.interactive.return_value = False
        self.assertEqual(consent.confirm("sample"), "unavailable")
        self.box.assert_not_called()

    def test_lost_desktop_or_api_failure(self):
        self.box.return_value = 6
        self.interactive.side_effect = [True, False]
        self.assertEqual(consent.confirm("sample"), "unavailable")
        self.dll.side_effect = OSError("unavailable")
        self.assertEqual(consent.confirm("sample"), "unavailable")

    def test_input_boundaries(self):
        for text in (None, "", " ", "test\0x", "a\tb", "a\rb", "a\u202eb", "a\u2028b",
                     "\ud800", "x" * 161, "😀" * 81, "y\n" * 20, ("z" * 150 + "\n") * 6):
            self.assertEqual(consent.confirm(text), "unavailable")
        for timeout in (0, 151, True, 2.0, "150", None):
            self.assertEqual(consent.confirm("sample", timeout), "unavailable")
        self.dll.assert_not_called()

    def test_busy_never_queues(self):
        with consent._active:
            self.assertEqual(consent.confirm("sample"), "unavailable")
        self.box.assert_not_called()

    def test_late_approval_permanently_blocked(self):
        release, exited = threading.Event(), threading.Event()

        def slow(*unused):
            release.wait(3)
            exited.set()
            return 6

        self.box.side_effect = slow
        try:
            self.assertEqual(consent.confirm("sample", 1), "timeout")
        finally:
            release.set()
        self.assertTrue(exited.wait(1))
        self.assertEqual(consent.confirm("another"), "timeout")
        self.assertEqual(self.box.call_count, 1)


SCRIPT = Path(consent.__file__)
DIGEST = hashlib.sha256(SCRIPT.read_bytes()).hexdigest()


class IsolatedConsentTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(consent.sys, "platform", "win32"))
        self.root = str(SCRIPT.anchor)
        self.enterContext(patch.object(consent.os, "environ",
                                      {"SYSTEMROOT": self.root, "UNRELATED": "synthetic"}))
        self.kernel = Mock()
        self.kernel.CreateFileW.return_value = 42
        self.enterContext(patch.object(consent.ct, "WinDLL", return_value=self.kernel, create=True))
        self.enterContext(patch.object(subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True))
        self.open = self.enterContext(patch.object(subprocess, "Popen"))
        self.cancelled = Mock(return_value=False)
        self.dialog = self.enterContext(patch.object(consent, "_dialog"))
        self.addCleanup(self.dialog.assert_not_called)

    def process(self, data, code=0):
        child = Mock()
        child.stdin.write.side_effect = len
        child.wait.return_value = child.poll.return_value = code
        child.stdout.read.return_value = data
        return child

    def ask(self, message="合成", digest=DIGEST, timeout=150):
        return consent.isolated_confirm(message, self.cancelled, digest, timeout)

    def test_fresh_child_per_decision_and_private_input(self):
        first, second = self.process(b"no"), self.process(b"yes")
        self.open.return_value.__enter__.side_effect = [first, second]
        self.assertEqual(self.ask(), "no")
        self.assertEqual(self.ask("另一条消息"), "yes")
        self.assertEqual(self.open.call_count, 2)
        for message, child in (("合成", first), ("另一条消息", second)):
            child.stdin.write.assert_called_once_with(bytes([150]) + message.encode())
            child.stdin.close.assert_called_once()
            child.kill.assert_not_called()
        for call in self.open.call_args_list:
            self.assertEqual(call.args[0], [sys.executable, "-I", "-S", "-B", str(SCRIPT), "--dialog-only"])
            self.assertEqual(call.kwargs["env"], {"SYSTEMROOT": self.root})
            self.assertEqual(call.kwargs["cwd"], SCRIPT.parent)
            self.assertFalse(call.kwargs["shell"])
            self.assertTrue(call.kwargs["close_fds"])
            self.assertEqual(call.kwargs["stderr"], subprocess.DEVNULL)
        self.assertEqual(self.kernel.CloseHandle.call_count, 2)

    def test_timeout_reaps_only_this_child_then_next_call_works(self):
        slow, following = self.process(b"yes"), self.process(b"no")
        self.open.return_value.__enter__.side_effect = [slow, following]
        slow.poll.return_value = None
        with patch.object(consent.time, "monotonic", return_value=0) as clock:
            def wait(timeout=None):
                if timeout is not None:
                    clock.return_value = 1
                    raise subprocess.TimeoutExpired("synthetic", timeout)
                return 1
            slow.wait.side_effect = wait
            self.assertEqual(self.ask(timeout=1), "timeout")
        slow.kill.assert_called_once_with()
        slow.wait.assert_called_with()
        slow.stdout.read.assert_not_called()
        self.assertEqual(self.ask(), "no")
        following.kill.assert_not_called()

    def test_disconnect_or_cancel_never_consumes_pending_decision(self):
        child = self.process(b"yes")
        self.open.return_value.__enter__.return_value = child
        child.poll.return_value = None
        self.cancelled.side_effect = [False, False, True]
        self.assertEqual(self.ask(), "cancelled")
        child.kill.assert_called_once_with()
        child.wait.assert_called_once_with()
        child.stdout.read.assert_not_called()

    def test_late_or_cancelled_output_fails_closed(self):
        child = self.process(b"yes")
        self.open.return_value.__enter__.return_value = child
        with patch.object(consent.time, "monotonic", return_value=0) as clock:
            def late(size):
                clock.return_value = 150
                return b"yes"
            child.stdout.read.side_effect = late
            self.assertEqual(self.ask(), "timeout")
        child.stdout.read.side_effect = None
        self.cancelled.side_effect = [False, False, False, True]
        self.assertEqual(self.ask(), "cancelled")

    def test_only_exact_results_on_clean_exit(self):
        for data, code, expected in ((b"", 0, "unavailable"), (b"yes\n", 0, "unavailable"),
                                     (b"yes", 1, "unavailable"), (b"yesno", 0, "unavailable"),
                                     (b"timeout", 0, "timeout"), (b"YES", 0, "unavailable")):
            self.open.return_value.__enter__.return_value = self.process(data, code)
            self.assertEqual(self.ask(), expected)

    def test_bad_request_pin_and_unreliable_cancellation_do_not_launch(self):
        for digest in (None, "", "0" * 64):
            self.assertEqual(self.ask(digest=digest), "unavailable")
        self.assertEqual(self.ask(message="\0"), "unavailable")
        self.assertEqual(self.ask(timeout=False), "unavailable")
        with consent._active:
            self.assertEqual(self.ask(), "unavailable")
        self.cancelled.return_value = True
        self.assertEqual(self.ask(), "cancelled")
        self.cancelled.return_value = None
        self.assertEqual(self.ask(), "unavailable")
        self.cancelled.side_effect = OSError
        self.assertEqual(self.ask(), "unavailable")
        self.open.assert_not_called()


@unittest.skipUnless(os.name == "nt", "Windows-only process and file handle checks")
class ChildLaunchTests(unittest.TestCase):
    def test_real_isolated_process_rejects_invalid_frame_without_ui(self):
        # Both timeout and message are invalid. No desktop interaction is possible.
        with consent._pinned_script(SCRIPT, DIGEST):
            proc = subprocess.run(
                [sys.executable, "-I", "-S", "-B", str(SCRIPT), "--dialog-only"],
                input=b"\0\0", cwd=SCRIPT.parent, env={"SYSTEMROOT": os.environ["SYSTEMROOT"]},
                capture_output=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW,
            )
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"unavailable", b""))


if __name__ == "__main__":
    unittest.main()
