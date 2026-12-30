"""Batch CLI through the real direct dispatcher and a synthetic Windows ledger."""

from contextlib import redirect_stderr, redirect_stdout, suppress
import datetime as dt
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import scnet_batch as batch
    import scnet_direct as direct
    import scnet_guard as guard
finally:
    sys.path.pop(0)

MAX = guard.MAX
KEY = "sk-" + "x" * 24
SEEN = dt.datetime(2030, 5, 1, 9, tzinfo=guard.CST)
PROMPT = "Extract the flower name."
ROWS = [("RID-A1", "sample-orchid"), ("RID-B2", "sample-iris"), ("RID-C3", "sample-rose")]
SUCCESS = {"model": MAX, "choices": [{"finish_reason": "stop",
           "message": {"role": "assistant", "content": "flower"}}],
           "usage": {"prompt_tokens": 15, "completion_tokens": 5, "total_tokens": 20}}


@unittest.skipUnless(os.name == "nt", "SCNet ledger uses Windows byte-range locks")
class BatchGuardTests(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for target in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen"):
            forbidden = self.enterContext(patch(target, side_effect=AssertionError("offline")))
            self.addCleanup(forbidden.assert_not_called)
        self.enterContext(patch.dict(os.environ, RESEARCH_WORKER="", CODEX_HOME=str(home)))
        self.enterContext(patch.object(Path, "home", return_value=home))
        self.enterContext(patch.object(guard, "root", return_value=home / "SCNet"))
        self.enterContext(patch.object(guard, "now", return_value=SEEN))
        self.enterContext(patch.object(guard, "credential", return_value=KEY))
        self.preferences = home / "research-orchestrator.json"
        self.enterContext(patch.object(direct.delegate, "PREFERENCES", self.preferences))
        self.http = self.enterContext(patch.object(direct, "exchange", return_value=SUCCESS))

        guard.confirm(MAX, KEY, SEEN.isoformat(), "2030-05-06", 12_400_000, 0)
        probe = guard.reserve(MAX, KEY, 5000, True)
        guard.complete(MAX, KEY, True, 37, probe)
        guard.activate(MAX, KEY, SEEN.isoformat(), 37)
        with guard.locked(MAX, KEY) as data:
            self.initial = data["remaining"]

        prompt, rows = home / "prompt.txt", home / "rows.jsonl"
        prompt.write_text(PROMPT, encoding="utf-8")
        rows.write_text("".join(json.dumps({"id": rid, "text": text}) + "\n"
                                for rid, text in ROWS), encoding="utf-8")
        self.args = ["--model", MAX, "--scnet-free-only", "--task", "structure",
                     "--input", str(rows), "--prompt", str(prompt),
                     "--batch-dir", str(home / "batch"), "--apply", "--cleared-public"]

    def invoke(self, *options):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()), suppress(SystemExit):
            batch.main(self.args + list(options))

    def assert_sent(self, count):
        self.assertEqual(self.http.call_count, count)
        for call, (_, expected) in zip(self.http.call_args_list, ROWS):
            payload = json.loads(call.args[1])
            self.assertEqual(payload["model"], MAX)
            content = payload["messages"][0]["content"]
            self.assertIn(PROMPT, content)
            self.assertIn(expected, content)
            for rid, text in ROWS:
                self.assertNotIn(rid, json.dumps(payload))
                if text != expected:
                    self.assertNotIn(text, content)

    def assert_ledger(self, successes, reason=None, state="active"):
        with guard.locked(MAX, KEY) as data:
            self.assertEqual(data["state"], state)
            holds = list(data.get("frozen", {}).values())
            self.assertEqual([item["reason"] for item in holds], [reason] if reason else [])
            held = sum(item["reserved"] for item in holds)
            self.assertEqual(data["remaining"], self.initial - held - 20 * successes)

    def test_limit_and_resume_only_send_new_rows(self):
        self.invoke("--limit", "1")
        self.assert_sent(1)
        self.assert_ledger(1)
        self.invoke("--resume")
        self.invoke("--resume")
        self.assert_sent(3)
        self.assert_ledger(3)

    def test_timeout_freezes_one_then_continues_without_resend(self):
        self.http.side_effect = [TimeoutError(), SUCCESS, SUCCESS]
        self.invoke("--limit", "2")
        self.assert_sent(2)
        self.assert_ledger(1, "timeout")
        self.invoke("--resume")
        self.assert_sent(3)
        self.assert_ledger(2, "timeout")

    def test_interrupt_during_exchange_does_not_replay_pending_row(self):
        self.http.side_effect = [KeyboardInterrupt(), SUCCESS, SUCCESS]
        with suppress(KeyboardInterrupt):
            self.invoke()
        self.assert_sent(1)
        self.invoke("--resume")
        self.assert_sent(3)
        self.assert_ledger(2, "interrupted")

    def test_failed_local_save_after_settlement_is_not_resent(self):
        with patch.object(direct, "open", side_effect=PermissionError, create=True):
            self.invoke()
        self.assert_sent(1)
        self.assert_ledger(1)
        self.invoke("--resume")
        self.assert_sent(3)
        self.assert_ledger(3)

    def test_rate_limit_pauses_until_resume_without_replaying_the_row(self):
        def rate_limited(key, body, evidence):
            evidence.update(http_status=429, delivery="response_received")
            raise guard.GuardError("http_error")

        self.http.side_effect = rate_limited
        self.invoke()
        self.assert_sent(1)
        self.assert_ledger(0, "http_error")
        self.http.side_effect = None
        self.invoke("--resume")
        self.assert_sent(3)
        self.assert_ledger(2, "http_error")

    def test_payment_required_stops_batch_and_suspends_grant(self):
        def payment_required(key, body, evidence):
            evidence.update(http_status=402, delivery="response_received")
            raise guard.GuardError("http_error")

        self.http.side_effect = payment_required
        self.invoke()
        self.assert_sent(1)
        self.assert_ledger(0, "http_error", "suspended")

    def test_interrupt_after_402_still_blocks_new_rows_on_resume(self):
        def interrupted_payment(key, body, evidence):
            evidence.update(http_status=402, delivery="response_received")
            raise KeyboardInterrupt

        self.http.side_effect = interrupted_payment
        with suppress(KeyboardInterrupt):
            self.invoke()
        self.assert_sent(1)
        self.http.side_effect = None
        self.invoke("--resume")
        self.assert_sent(1)
        with guard.locked(MAX, KEY) as data:
            self.assertEqual(data["state"], "suspended")
            self.assertEqual(len(data["frozen"]), 1)

    def test_disabled_provider_on_resume_is_respected(self):
        self.invoke("--limit", "1")
        self.assert_sent(1)
        self.preferences.write_text('{"disabled":["scnet-max"]}', encoding="utf-8")
        self.invoke("--resume")
        self.assert_sent(1)
        self.assert_ledger(1)

    def test_unapproved_task_for_model_never_reserves(self):
        self.args[self.args.index("structure")] = "classify"
        self.invoke()
        self.assert_sent(0)
        self.assert_ledger(0)
