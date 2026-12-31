"""Offline classification tests with synthetic Windows account values."""
import hashlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "oc_mcp"))
try:
    import identity
finally:
    sys.path.pop(0)


def digest(s):
    return hashlib.sha256(s.encode("ascii")).hexdigest()


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(identity.sys, "platform", "win32"))
        self.state = self.enterContext(patch.object(identity, "_token_state"))
        self.account = "S-1-5-21-1-2-3-1001"
        self.expected = digest(self.account)
        self.state.return_value = (True, False, self.account)

    def test_desktop_match_requires_full_identity(self):
        for sid in (self.account, "S-1-12-1-101-102-103-104"):
            self.state.return_value = (True, False, sid)
            self.assertEqual(identity.classify(digest(sid)), "desktop_match")
            self.assertEqual(identity.classify(digest(sid + "\n")), "isolated_or_other")

    def test_other_process_never_trusts_environment(self):
        self.state.return_value = (True, False, "S-1-5-21-1-2-3-1002")
        self.assertEqual(identity.classify(self.expected), "isolated_or_other")

    def test_no_service_or_builtin_owner_even_with_matching_digest(self):
        for sid in ("S-1-5-18", "S-1-5-19", "S-1-5-20", "S-1-5-80-1-2-3-4-5",
                    "S-1-5-82-7-8-9-10-11", "S-1-5-32-544", "S-1-15-2-11-22-33"):
            self.state.return_value = (True, False, sid)
            self.assertEqual(identity.classify(digest(sid)), "isolated_or_other")

    def test_impersonating_thread_rejected(self):
        self.state.return_value = (False, False, self.account)
        self.assertEqual(identity.classify(self.expected), "isolated_or_other")

    def test_elevated_process_rejected(self):
        self.state.return_value = (True, True, self.account)
        self.assertEqual(identity.classify(self.expected), "elevated")

    def test_api_failures_and_missing_data(self):
        for state in ((True, None, self.account), (True, False, None), None):
            self.state.return_value = state
            self.assertEqual(identity.classify(self.expected), "unknown")
        self.state.side_effect = OSError("token unavailable")
        self.assertEqual(identity.classify(self.expected), "unknown")

    def test_invalid_digest_never_queries_token(self):
        for value in ("", None, 42, "0" * 63, "g" * 64, self.expected.upper(), self.expected + "\n"):
            self.assertEqual(identity.classify(value), "unknown")
        self.state.assert_not_called()

    def test_unsupported_platform(self):
        with patch.object(identity.sys, "platform", "other"):
            self.assertEqual(identity.classify(self.expected), "unknown")
        self.state.assert_not_called()


if __name__ == "__main__":
    unittest.main()
