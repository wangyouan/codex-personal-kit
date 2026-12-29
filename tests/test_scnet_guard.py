"""Offline SCNet free-grant checks. All credentials and paths are synthetic."""

import datetime as dt
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import scnet_guard as guard
finally:
    sys.path.pop(0)

MAX, FLASH = guard.MAX, guard.FLASH
KEY = "sk-" + "x" * 24
SEEN = dt.datetime(2030, 5, 1, 9, tzinfo=guard.CST)
EXPIRY = "2030-05-06"


class Fixture(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = self.home / "SCNet"
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.enterContext(patch.object(guard, "root", return_value=self.base))
        self.clock = self.enterContext(patch.object(guard, "now", return_value=SEEN))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("offline")))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("offline")))
        self.run = self.enterContext(patch.object(subprocess, "run", side_effect=[]))

    def confirm(self, model=MAX, checked=SEEN, expiry=EXPIRY):
        lower = 12_100_000 if model == MAX else 100_000
        return guard.confirm(model, KEY, checked.isoformat(), expiry, lower, 0)


class GrantChecks(Fixture):
    def test_subtract_amd_and_other_commitments_before_halving(self):
        self.assertEqual(guard.budget(MAX, 12_000_303, 100), 101)
        self.assertEqual(guard.budget(FLASH, 303, 100), 101)
        for model in MAX, FLASH:
            self.assertEqual(guard.budget(model, 30_000_000, 0), 1_000_000)
        for lower, other in ((12_000_000, 0), (12_000_101, 100), (30_000_000, -1),
                             (30_000_000, True), (30_000_000.0, 0), (30_000_000, 30_000_000)):
            with self.subTest(lower=lower, other=other), self.assertRaises(ValueError):
                guard.budget(MAX, lower, other)

    def test_confirmation_requires_recent_timestamp_and_unexpired_grant(self):
        for checked in (SEEN - dt.timedelta(minutes=16), SEEN + dt.timedelta(seconds=1),
                        SEEN.replace(tzinfo=None)):
            with self.subTest(checked=checked), self.assertRaises(ValueError):
                self.confirm(checked=checked)
        with self.assertRaises(ValueError):
            self.confirm(expiry=SEEN.date().isoformat())
        self.assertFalse(self.base.exists())

    def test_early_cutoff_and_seven_day_ceiling(self):
        self.assertEqual(self.confirm()["until"], "2030-05-05T23:40:00+08:00")
        self.assertEqual(self.confirm(FLASH, expiry="2030-06-01")["until"],
                         (SEEN + dt.timedelta(days=7)).isoformat())

    def test_no_reissue_over_existing_grant(self):
        self.assertEqual(self.confirm()["state"], "probe")
        path = guard._path(MAX)
        before = path.read_bytes()
        self.assertNotIn(KEY.encode(), before)
        with self.assertRaises(FileExistsError):
            self.confirm()
        self.assertEqual(path.read_bytes(), before)

    def test_unsafe_file_rejected(self):
        for p in (Path("relative"), self.home / "OneDrive - synthetic" / "grant", self.home):
            with self.subTest(p=p), self.assertRaises(ValueError):
                guard.safe(p)

    def test_credentials_reject_token_plan_and_failed_decryption(self):
        xml = self.home / ".gemini/config/local/scnet.credential.xml"
        xml.parent.mkdir(parents=True)
        xml.touch()
        self.base.mkdir()
        (self.base / "api-key.dpapi").touch()
        installation = self.home / "Program Files"
        exe = installation / "pwsh.exe"
        installation.mkdir()
        exe.touch()
        self.enterContext(patch.dict(os.environ, {"ProgramFiles": str(installation)}))
        self.enterContext(patch.object(guard.shutil, "which", return_value=str(exe)))
        for prefix, code in (("sk-tp-", 0), ("sk-Tp-", 0), ("sk-", 1)):
            token = prefix + "x" * 24
            self.run.side_effect = [subprocess.CompletedProcess([], code, token.encode())]
            with self.subTest(prefix=prefix, code=code), self.assertRaises(ValueError):
                guard.credential()
        self.run.side_effect = [subprocess.CompletedProcess([], 0, KEY.encode())]
        self.assertEqual(guard.credential(), KEY)
        self.assertEqual(self.run.call_count, 4)
        self.assertNotIn(KEY, repr(self.run.call_args_list))
        self.assertEqual(self.run.call_args.kwargs["stdout"], subprocess.PIPE)
        self.assertEqual(self.run.call_args.kwargs["stderr"], subprocess.DEVNULL)


@unittest.skipUnless(os.name == "nt", "Windows interprocess locking uses msvcrt")
class ReservationChecks(Fixture):
    def status(self, model=MAX):
        with guard.locked(model, KEY) as data:
            return data["state"], data["remaining"]

    def test_probe_is_single_use_and_audit_gates_routine_work(self):
        self.confirm()
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, False)
        guard.reserve(MAX, KEY, 5000, True)
        guard.complete(MAX, KEY, True, 37)
        self.assertEqual(self.status(), ("audit", 45_000))
        for probe in True, False:
            self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, probe)
        for checked, debit in ((SEEN, 38), (SEEN, 37.0), (SEEN - dt.timedelta(seconds=1), 37)):
            self.assertRaises(ValueError, guard.activate, MAX, KEY, checked.isoformat(), debit)
            self.assertEqual(self.status(), ("audit", 45_000))
        guard.activate(MAX, KEY, SEEN.isoformat(), 37)
        guard.reserve(MAX, KEY, 4000, False)
        guard.complete(MAX, KEY, False, 35)
        self.assertEqual(self.status(), ("active", 41_000))
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 41_001, False)

    def test_interrupted_request_stays_debited_and_blocks_resend(self):
        self.confirm()
        for amount in (True, -1, 0, 1.0, 50_001):
            self.assertRaises(ValueError, guard.reserve, MAX, KEY, amount, True)
        guard.reserve(MAX, KEY, 5000, True)
        # A timeout/crash has no completion callback. Reopen from disk each time.
        for probe in True, False:
            self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, probe)
        self.assertRaises(ValueError, guard.activate, MAX, KEY, SEEN.isoformat(), 1)
        self.assertRaises(FileExistsError, self.confirm)
        self.assertEqual(self.status(), ("pending", 45_000))

    def test_completion_cannot_bypass_audit_or_exceed_reservation(self):
        self.confirm()
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 5000, 1)
        guard.reserve(MAX, KEY, 5000, True)
        for probe, total in ((False, 37), (1, 37), (True, 5001), (True, 0), (True, True), (True, 37.0)):
            with self.subTest(probe=probe, total=total), self.assertRaises(ValueError):
                guard.complete(MAX, KEY, probe, total)
            self.assertEqual(self.status(), ("pending", 45_000))
        guard.complete(MAX, KEY, True, 37)
        self.assertRaises(ValueError, guard.complete, MAX, KEY, False, 37)
        self.assertEqual(self.status(), ("audit", 45_000))

    def test_reservation_flush_error_stops_and_does_not_refund(self):
        self.confirm()
        with patch.object(guard.os, "fsync", side_effect=OSError("synthetic I/O failure")):
            self.assertRaises(OSError, guard.reserve, MAX, KEY, 5000, True)
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, True)
        self.assertEqual(self.status(), ("pending", 45_000))

    def test_concurrent_reservation_fails_without_mutating_budget(self):
        self.confirm()
        with guard.locked(MAX, KEY):
            self.assertRaises(OSError, guard.reserve, MAX, KEY, 5000, True)
        self.assertEqual(self.status(), ("probe", 50_000))
        guard.reserve(MAX, KEY, 5000, True)
        self.assertEqual(self.status(), ("pending", 45_000))

    def test_models_have_distinct_ledger_and_identity(self):
        self.confirm()
        self.confirm(FLASH)
        guard.reserve(MAX, KEY, 5000, True)
        self.assertEqual(self.status(FLASH), ("probe", 50_000))
        guard._path(FLASH).write_bytes(guard._path(MAX).read_bytes())
        self.assertRaises(ValueError, self.status, FLASH)
        self.assertEqual(self.status(), ("pending", 45_000))

    def test_key_rotation_or_modified_record_stops_before_debit(self):
        self.confirm()
        self.assertRaises(ValueError, guard.reserve, MAX, KEY + "z", 10, True)
        self.assertEqual(self.status(), ("probe", 50_000))
        path = guard._path(MAX)
        raw = path.read_bytes()
        path.write_bytes(raw.replace(b"probe", b"active"))
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 10, False)

    def test_stale_probe_and_expired_or_near_expiry_active_grant(self):
        self.confirm()
        self.confirm(FLASH)
        guard.reserve(MAX, KEY, 5000, True)
        guard.complete(MAX, KEY, True, 37)
        guard.activate(MAX, KEY, SEEN.isoformat(), 37)
        self.clock.return_value = SEEN + dt.timedelta(minutes=16)
        self.assertRaises(ValueError, guard.reserve, FLASH, KEY, 1, True)
        self.clock.return_value = dt.datetime(2030, 5, 5, 23, 38, tzinfo=guard.CST)
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, False)
        self.clock.return_value += dt.timedelta(minutes=2)
        self.assertRaises(ValueError, self.status)


if __name__ == "__main__":
    unittest.main()
