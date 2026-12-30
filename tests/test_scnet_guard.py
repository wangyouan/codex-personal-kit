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
    import scnet_direct as direct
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

    def legacy_grant(self, state):
        # Recreate an rc7 ledger after a 5,000-unit probe. It had no reservation ID.
        data = dict(model=MAX, checked=SEEN.isoformat(), expiry=EXPIRY,
                    until="2030-05-05T23:40:00+08:00", lower=12_100_000, other=0,
                    remaining=45_000, state=state, free_only=True,
                    sent=SEEN.isoformat(), probe=True, reserved=5000)
        if state != "pending":
            data["used"] = 37
        self.base.mkdir()
        with guard._path(MAX).open("xb") as stream:
            guard._write(stream, data, KEY)

    def test_probe_is_single_use_and_audit_gates_routine_work(self):
        self.confirm()
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, False)
        probe_id = guard.reserve(MAX, KEY, 5000, True)
        self.assertRegex(probe_id, r"^[0-9a-f]{32}\Z")
        guard.complete(MAX, KEY, True, 37, probe_id)
        self.assertEqual(self.status(), ("audit", 45_000))
        for probe in True, False:
            self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, probe)
        for checked, debit in ((SEEN, 38), (SEEN, 37.0), (SEEN - dt.timedelta(seconds=1), 37)):
            self.assertRaises(ValueError, guard.activate, MAX, KEY, checked.isoformat(), debit)
            self.assertEqual(self.status(), ("audit", 45_000))
        guard.activate(MAX, KEY, SEEN.isoformat(), 37)
        self.assertEqual(self.status(), ("active", 49_963))
        self.assertRaises(ValueError, guard.activate, MAX, KEY, SEEN.isoformat(), 37)
        request_id = guard.reserve(MAX, KEY, 4000, False)
        self.assertRegex(request_id, r"^[0-9a-f]{32}\Z")
        self.assertNotEqual(request_id, probe_id)
        self.assertEqual(self.status(), ("pending", 45_963))
        guard.complete(MAX, KEY, False, 35, request_id)
        self.assertEqual(self.status(), ("active", 49_928))
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 49_929, False)

    def test_old_active_does_not_release_historical_reservations(self):
        self.legacy_grant("active")
        self.assertEqual(self.status(), ("active", 45_000))
        self.assertRaises(ValueError, guard.activate, MAX, KEY, SEEN.isoformat(), 37)
        request_id = guard.reserve(MAX, KEY, 4000, False)
        self.assertEqual(self.status(), ("pending", 41_000))
        guard.complete(MAX, KEY, False, 35, request_id)
        self.assertEqual(self.status(), ("active", 44_965))

    def test_old_pending_no_id_cannot_be_completed_or_reissued(self):
        self.legacy_grant("pending")
        for rid in (None, "", "a" * 32):
            with self.subTest(rid=rid), self.assertRaises(ValueError):
                guard.complete(MAX, KEY, True, 37, rid)
        for probe in (True, False):
            self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, probe)
        self.assertRaises(ValueError, guard.activate, MAX, KEY, SEEN.isoformat(), 37)
        self.assertEqual(self.status(), ("pending", 45_000))

    def test_old_audit_may_activate_but_cannot_release_historical_difference(self):
        self.legacy_grant("audit")
        self.assertRaises(ValueError, guard.activate, MAX, KEY, SEEN.isoformat(), 38)
        self.assertEqual(self.status(), ("audit", 45_000))
        guard.activate(MAX, KEY, SEEN.isoformat(), 37)
        self.assertEqual(self.status(), ("active", 45_000))
        self.assertRaises(ValueError, guard.activate, MAX, KEY, SEEN.isoformat(), 37)
        self.assertEqual(self.status(), ("active", 45_000))

    def test_replaying_a_receipt_cannot_settle_a_second_identical_reservation(self):
        self.legacy_grant("active")
        first = guard.reserve(MAX, KEY, 4000, False)
        guard.complete(MAX, KEY, False, 35, first)
        self.assertRaises(ValueError, guard.complete, MAX, KEY, False, 35, first)
        self.assertEqual(self.status(), ("active", 44_965))
        second = guard.reserve(MAX, KEY, 4000, False)
        self.assertNotEqual(second, first)
        for rid in (first, None, "", "g" * 32):
            with self.subTest(rid=rid), self.assertRaises(ValueError):
                guard.complete(MAX, KEY, False, 35, rid)
            self.assertEqual(self.status(), ("pending", 40_965))
        for total in (0, True, 35.0, 4001):
            with self.subTest(total=total), self.assertRaises(ValueError):
                guard.complete(MAX, KEY, False, total, second)
            self.assertEqual(self.status(), ("pending", 40_965))
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, False)
        guard.complete(MAX, KEY, False, 4000, second)
        self.assertEqual(self.status(), ("active", 40_965))

    def test_request_timeout_does_not_release_an_active_models_reservation(self):
        self.legacy_grant("active")
        guard.reserve(MAX, KEY, 4000, False)
        self.clock.return_value += dt.timedelta(hours=12)
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, False)
        self.assertRaises(ValueError, guard.activate, MAX, KEY, self.clock.return_value.isoformat(), 37)
        self.assertEqual(self.status(), ("pending", 41_000))

    def test_only_new_verified_final_debit_can_reconcile_a_stopped_request(self):
        self.legacy_grant("active")
        rid = guard.reserve(MAX, KEY, 4000, False)
        self.clock.return_value += dt.timedelta(seconds=10)
        self.assertRaises(ValueError, guard.reconcile, MAX, KEY, self.clock.return_value.isoformat(), 100, rid)
        self.assertRaises(ValueError, guard.mark_stopped, MAX, KEY, "f"*32)
        guard.mark_stopped(MAX, KEY, rid)
        self.assertRaises(ValueError, guard.complete, MAX, KEY, False, 100, rid)
        self.assertRaises(ValueError, guard.mark_stopped, MAX, KEY, rid)
        self.clock.return_value += dt.timedelta(minutes=20)
        seen = self.clock.return_value.isoformat()
        for ts, amount, ticket in ((SEEN.isoformat(), 100, rid), (seen, 1, "0"*32),
                                   (seen, 0, rid), (seen, 4001, rid), (seen, True, rid)):
            self.assertRaises(ValueError, guard.reconcile, MAX, KEY, ts, amount, ticket)
            self.assertEqual(self.status(), ("active", 41_000))
            with guard.locked(MAX, KEY) as data:
                self.assertEqual(data["frozen"][rid]["reserved"], 4000)
        result = guard.reconcile(MAX, KEY, seen, 100, rid)
        self.assertEqual((result["debited"],result["released"]), (100, 3900))
        self.assertEqual(self.status(), ("active", 44_900))
        self.assertRaises(ValueError, guard.reconcile, MAX, KEY, seen, 100, rid)
        self.assertRaises(ValueError, guard.complete, MAX, KEY, False, 100, rid)
        self.assertEqual(self.status(), ("active", 44_900))

    def test_migration_never_credits_or_takes_an_inflight_request(self):
        self.legacy_grant("active")
        rid = guard.reserve(MAX, KEY, 3000, False)
        self.assertRaises(ValueError, guard.isolate, MAX, KEY, rid)
        with guard.request_slot(MAX, KEY):
            self.assertRaises(ValueError, guard.reserve, MAX, KEY, 20, False)
        with guard.locked(MAX, KEY) as data:
            data["stopped_at"] = SEEN.isoformat()
        self.assertRaises(ValueError, guard.isolate, MAX, KEY, "e" * 32)
        self.assertEqual(self.status(), ("pending", 42_000))
        guard.isolate(MAX, KEY, rid)
        self.assertRaises(ValueError, guard.isolate, MAX, KEY, rid)
        self.assertEqual(self.status(), ("active", 42_000))
        fresh = guard.reserve(MAX, KEY, 4000, False)
        guard.complete(MAX, KEY, False, 270, fresh)
        self.assertEqual(self.status(), ("active", 41_730))
        with guard.locked(MAX, KEY) as data:
            self.assertEqual(data["frozen"][rid]["reason"], "legacy_stopped")
            self.assertEqual(data["frozen"][rid]["reserved"], 3000)

    def test_two_holds_settle_independently_during_another_job(self):
        self.legacy_grant("active")
        ids = []
        for body in (b"job-one", b"job-two"):
            with guard.request_slot(MAX, KEY):
                rid = guard.reserve(MAX, KEY, 2000, False, body=body)
                guard.mark_stopped(MAX, KEY, rid, reason="connection_reset")
                ids.append(rid)
        self.assertNotIn(b"job-one", guard._path(MAX).read_bytes())
        self.assertEqual(self.status(), ("active", 41_000))
        self.assertRaisesRegex(ValueError, "duplicate_frozen", guard.reserve, MAX, KEY, 10,
                               False, body=b"job-two")
        self.clock.return_value += dt.timedelta(seconds=30)
        ts = self.clock.return_value.isoformat()
        third = guard.reserve(MAX, KEY, 3500, False)
        guard.reconcile(MAX, KEY, ts, 100, ids[1])
        self.assertRaises(ValueError, guard.reconcile, MAX, KEY, ts, 100, ids[1])
        self.assertEqual(self.status(), ("pending", 39_400))
        guard.complete(MAX, KEY, False, 300, third)
        self.assertEqual(self.status(), ("active", 42_600))
        with guard.locked(MAX, KEY) as data:
            self.assertEqual(list(data["frozen"]), ids[:1])
        guard.reconcile(MAX, KEY, ts, 20, ids[0])
        self.assertEqual(self.status(), ("active", 44_580))

    def test_abandoned_slot_does_not_block_unrelated_work_or_allow_refund(self):
        self.legacy_grant("active")
        with guard.request_slot(MAX, KEY):
            rid = guard.reserve(MAX, KEY, 2500, False, body=b"interrupted")
            with self.assertRaisesRegex(ValueError, "request_busy"), guard.request_slot(MAX, KEY):
                self.fail("Concurrent ownership")
        self.assertEqual(self.status(), ("pending", 42_500))
        with guard.request_slot(MAX, KEY):
            self.assertEqual(self.status(), ("active", 42_500))
            self.assertRaises(ValueError, guard.reconcile, MAX, KEY, SEEN.isoformat(), 1, rid)
            self.assertRaises(ValueError, guard.complete, MAX, KEY, False, 1, rid)
            ticket = guard.reserve(MAX, KEY, 2200, False, body=b"independent")
            guard.complete(MAX, KEY, False, 55, ticket)
        self.assertEqual(self.status(), ("active", 42_445))
        with guard.locked(MAX, KEY) as data:
            self.assertIsNone(data["frozen"][rid]["stopped_at"])

    def test_safety_stop_is_not_undone_by_an_individual_settlement(self):
        self.legacy_grant("active")
        rid = guard.reserve(MAX, KEY, 1000, False)
        guard.mark_stopped(MAX, KEY, rid, reason="http_error", suspend=True)
        self.clock.return_value += dt.timedelta(seconds=30)
        guard.reconcile(MAX, KEY, self.clock.return_value.isoformat(), 1, rid)
        self.assertEqual(self.status(), ("suspended", 44_999))
        self.assertRaisesRegex(ValueError, "safety_stop", guard.reserve, MAX, KEY, 1, False)

    def test_safety_stop_survives_ledger_lock_contention(self):
        from types import SimpleNamespace
        self.legacy_grant("active")
        def payment_required(key, body, evidence):
            evidence.update(http_status=402, delivery="response_received")
            raise guard.GuardError("http_error")
        with guard.request_slot(MAX, KEY):
            rid = guard.reserve(MAX, KEY, 3000, False, body=b"one")
            with guard.locked(MAX, KEY), patch.object(direct, "exchange", payment_required):
                result = direct.execute(SimpleNamespace(model=MAX), {}, False, KEY, b"one", 30, 3000, rid)
            self.assertEqual((result["http_status"], result["hold"]), (402, "safety_stop"))
        with self.assertRaisesRegex(ValueError, "safety_stop"), guard.request_slot(MAX, KEY):
            self.fail("Safety stop must survive loss of the original process lock")
        self.assertEqual(self.status(), ("pending", 42_000))

    def test_direct_failure_freezes_only_the_failed_body_then_accepts_another(self):
        from types import SimpleNamespace
        self.legacy_grant("active")
        source, target = self.home / "example", self.home / "answer"
        args = SimpleNamespace(model=MAX, scnet_free_only=True, action="request", task="test",
                               input=str(source), output=str(target), cleared_public=True, apply=True)
        success = {"model": MAX, "choices": [{"finish_reason":"stop",
                    "message":{"role":"assistant", "content":"17"}}],
                   "usage":{"prompt_tokens":15, "completion_tokens":5, "total_tokens":20}}
        with patch.object(direct.delegate, "_preferences", return_value=({}, set())), \
                patch.object(guard, "credential", return_value=KEY), \
                patch.object(direct, "exchange", side_effect=[TimeoutError(), success]) as http:
            source.write_text("Synthetic job 1")
            first = direct.dispatch(args)
            self.assertEqual((first["code"], first["hold"]), ("timeout", "frozen"))
            self.assertFalse(target.exists())
            self.assertRaisesRegex(ValueError, "duplicate_frozen_request", direct.dispatch, args)
            source.write_text("Synthetic job 2")
            second = direct.dispatch(args)
            self.assertEqual(second["status"], "success")
            self.assertEqual(http.call_count, 2)
            self.assertEqual(self.status(), ("active", 45_000 - first["reservation"] - 20))
            with guard.locked(MAX, KEY) as data:
                self.assertEqual(list(data["frozen"]), [first["reservation_id"]])

    def test_oversize_hold_storage_cannot_truncate_a_grant(self):
        self.legacy_grant("active")
        before = guard._path(MAX).read_bytes()
        with self.assertRaisesRegex(ValueError, "ledger_full"), guard.locked(MAX, KEY) as data:
            data["padding"] = "a" * guard.FILE_LIMIT
        self.assertEqual(guard._path(MAX).read_bytes(), before)

    def test_probe_cannot_be_reconciled_to_bypass_audit(self):
        self.confirm()
        rid = guard.reserve(MAX, KEY, 5000, True)
        self.clock.return_value += dt.timedelta(seconds=10)
        self.assertRaises(ValueError, guard.reconcile, MAX, KEY, self.clock.return_value.isoformat(), 1, rid)
        self.assertEqual(self.status(), ("pending", 45_000))

    def test_serial_capacity_accounts_for_final_reservation(self):
        self.legacy_grant("active")
        # 45,000 units, each success costs 450, but a 2,250 hold is needed first.
        for _ in range(96):
            rid = guard.reserve(MAX, KEY, 2250, False)
            result = guard.complete(MAX, KEY, False, 450, rid)
            self.assertEqual(result["released"], 1800)
        self.assertEqual(self.status(), ("active", 1800))
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 2250, False)

    def test_each_model_requires_its_own_reservation_id(self):
        self.confirm()
        self.confirm(FLASH)
        max_id = guard.reserve(MAX, KEY, 5500, True)
        flash_id = guard.reserve(FLASH, KEY, 5200, True)
        self.assertNotEqual(max_id, flash_id)
        self.assertRaises(ValueError, guard.complete, MAX, KEY, True, 120, flash_id)
        self.assertRaises(ValueError, guard.complete, FLASH, KEY, True, 160, max_id)
        self.assertEqual(self.status(), ("pending", 44_500))
        self.assertEqual(self.status(FLASH), ("pending", 44_800))
        guard.complete(MAX, KEY, True, 160, max_id)
        guard.complete(FLASH, KEY, True, 120, flash_id)
        guard.activate(FLASH, KEY, SEEN.isoformat(), 120)
        self.assertEqual(self.status(FLASH), ("active", 49_880))
        self.assertEqual(self.status(), ("audit", 44_500))
        guard.activate(MAX, KEY, SEEN.isoformat(), 160)
        self.assertEqual(self.status(), ("active", 49_840))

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
        request_id = guard.reserve(MAX, KEY, 5000, True)
        for probe, total in ((False, 37), (1, 37), (True, 5001), (True, 0), (True, True), (True, 37.0)):
            with self.subTest(probe=probe, total=total), self.assertRaises(ValueError):
                guard.complete(MAX, KEY, probe, total, request_id)
            self.assertEqual(self.status(), ("pending", 45_000))
        guard.complete(MAX, KEY, True, 37, request_id)
        self.assertRaises(ValueError, guard.complete, MAX, KEY, False, 37, request_id)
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
        request_id = guard.reserve(MAX, KEY, 5000, True)
        guard.complete(MAX, KEY, True, 37, request_id)
        guard.activate(MAX, KEY, SEEN.isoformat(), 37)
        self.clock.return_value = SEEN + dt.timedelta(minutes=16)
        self.assertRaises(ValueError, guard.reserve, FLASH, KEY, 1, True)
        self.clock.return_value = dt.datetime(2030, 5, 5, 23, 37, tzinfo=guard.CST)
        self.assertRaises(ValueError, guard.reserve, MAX, KEY, 1, False)
        self.assertEqual(self.status(), ("active", 49_963))
        self.clock.return_value += dt.timedelta(minutes=3)
        self.assertRaises(ValueError, self.status)


if __name__ == "__main__":
    unittest.main()
