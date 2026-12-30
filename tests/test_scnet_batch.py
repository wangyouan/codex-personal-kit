"""Local-only replay, interruption and input contract for the SCNet batch CLI."""

from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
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
    import scnet_batch as batch
finally:
    sys.path.pop(0)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.prompt = self.home / "prompt.txt"
        self.prompt.write_text("Extract colors", encoding="utf-8-sig")
        self.rows = self.home / "items.jsonl"
        self.items = [("007", "red tulip"), (7, "blue sky"), ("绿-1", "green leaf")]
        self.write(self.items)
        self.root = self.home / "run"
        self.log = self.root / "progress.jsonl"
        self.args = ["--model", batch.direct.MAX, "--scnet-free-only", "--task", "structure",
                     "--input", str(self.rows), "--prompt", str(self.prompt), "--batch-dir", str(self.root)]
        self.enterContext(patch.dict(os.environ, RESEARCH_WORKER=""))
        self.enterContext(patch.object(batch.direct.delegate, "_preferences", return_value=({}, set())))
        for owner, name in ((batch.direct.guard, "credential"), (batch.direct, "exchange")):
            denied = self.enterContext(patch.object(owner, name, side_effect=AssertionError))
            self.addCleanup(denied.assert_not_called)
        self.sent = []
        self.run_once = self.enterContext(patch.object(batch.direct, "run", side_effect=self.success))

    def write(self, rows):
        self.rows.write_text("".join(json.dumps(dict(id=i, text=t, other="local-value")) + "\n"
                                     for i, t in rows), encoding="utf-8")

    def success(self, args, *, raw):
        self.assertTrue(args.scnet_free_only and args.cleared_public and args.apply)
        self.assertEqual(args.action, "request")
        self.assertEqual(self.events()[-1]["state"], "started")
        self.sent.append(raw.decode())
        receipt = dict(status="success", provider=batch.PROVIDERS[args.model], model=args.model,
                       task=args.task, scope="public", transport="direct", reservation_id="a" * 32)
        with Path(args.output).open("x", encoding="utf-8") as stream:
            json.dump(dict(receipt, text="model result"), stream)
        return receipt

    def events(self):
        # Skip the locked byte on Windows when inspecting the write-ahead record.
        with self.log.open("rb") as stream:
            stream.seek(1)
            return [json.loads(line) for line in stream.readlines()[1:]]

    def call(self, *options, apply=True, rc=0):
        args = self.args + list(options) + (["--apply", "--cleared-public"] if apply else [])
        with redirect_stdout(StringIO()) as output:
            actual = batch.main(args)
        self.assertEqual(actual, rc, output.getvalue())
        return json.loads(output.getvalue())

    def test_preview_fresh_and_resume_do_not_write(self):
        self.assertEqual(self.call("--limit", "2", apply=False)["selected"], 2)
        self.assertFalse(self.root.exists())
        self.run_once.assert_not_called()
        self.assertEqual(self.call("--limit", "1")["status"], "partial")
        before = self.log.read_bytes()
        report = self.call("--resume", apply=False)
        self.assertEqual((report["success"], report["never_started"], report["started_now"]), (1, 2, 0))
        self.assertEqual(self.log.read_bytes(), before)
        self.assertEqual(self.run_once.call_count, 1)

    def test_reorder_skip_completed_and_no_echo(self):
        self.call("--limit", "1")
        self.write(reversed(self.items))
        self.assertEqual(self.call("--resume")["status"], "success")
        self.assertEqual(self.call("--resume")["started_now"], 0)
        self.assertEqual(self.sent, ["Extract colors\n\n" + t for t in ("red tulip", "green leaf", "blue sky")])
        events = self.events()
        self.assertEqual([e["id"] for e in events if e["state"] == "success"], ["007", "绿-1", "7"])
        for raw in self.sent + ["local-value", "model result", "Extract colors", "red tulip"]:
            self.assertNotIn(raw, self.log.read_text(encoding="utf-8"))

    def test_csv_custom_columns_and_flash(self):
        csv_path = self.rows.with_suffix(".csv")
        csv_path.write_text('key,brief,ignore\n001,"rain, snow",omit\n1,sun,omit\n', encoding="utf-8-sig")
        self.args[self.args.index(str(self.rows))] = str(csv_path)
        self.args[self.args.index("structure")] = "classify"
        self.args[self.args.index(batch.direct.MAX)] = batch.direct.FLASH
        opts = ["--id-col", "key", "--text-col", "brief"]
        self.assertEqual(self.call(*opts)["success"], 2)
        self.assertEqual(self.sent, ["Extract colors\n\nrain, snow", "Extract colors\n\nsun"])
        self.assertEqual([e["id"] for e in self.events()[::2]], ["001", "1"])

    def test_preflight_entire_file_even_when_first_record_is_valid(self):
        for bad in [(7, "again"), ("7", "duplicate"), ("", "empty"), (True, "bool"), ("a/b", "path"),
                    ("x", None), ("x", " "), ("y", "/data/example/"), ("z", "x" * 32768)]:
            self.write(self.items + [bad])
            self.assertEqual(self.call("--limit", "1", rc=1)["status"], "stopped")
        self.write([("\u00e9", "first"), ("e\u0301", "second")])
        self.assertEqual(self.call(rc=1)["code"], "duplicate_id")
        self.run_once.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_invalid_rows_or_ambiguous_columns(self):
        for ext, raw in [("jsonl", '{"id":0,"id":1,"text":"test"}'), ("jsonl", '{"text":"test"}'),
                         ("jsonl", "[]"), ("csv", "id,id,text\n1,2,A"), ("csv", "id,text\n1,A,B")]:
            path = self.rows.with_suffix("." + ext)
            path.write_text(raw, encoding="utf-8")
            self.args[self.args.index("--input") + 1] = str(path)
            self.assertEqual(self.call(rc=1)["status"], "stopped")
        self.run_once.assert_not_called()

    def test_mandatory_flags_and_worker_restriction(self):
        self.assertEqual(self.call("--apply", apply=False, rc=1)["code"], "clearance_required")
        with patch.dict(os.environ, RESEARCH_WORKER="1"):
            self.assertEqual(self.call(rc=1)["code"], "worker_or_free_only")
        self.assertEqual(self.call("--limit", "0", rc=1)["code"], "invalid_limit")
        with redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit):
                self.call("--retry")
            self.args.remove("--scnet-free-only")
            with self.assertRaises(SystemExit):
                self.call()
        self.run_once.assert_not_called()

    def test_resume_requires_original_complete_definition(self):
        self.assertEqual(self.call("--resume", rc=1)["code"], "missing_checkpoint")
        self.call("--limit", "1")
        self.assertEqual(self.call(rc=1)["code"], "batch_exists_use_resume")
        for alt in (self.items[:-1], self.items + [("new", "fourth")],
                    self.items[:-1] + [("绿-1", "changed")], self.items[1:] + [("new", "red tulip")]):
            self.write(alt)
            self.assertEqual(self.call("--resume", rc=1)["code"], "batch_definition_changed")
        self.write(self.items)
        for opts in (["--task", "test"], ["--model", batch.direct.FLASH, "--task", "organize"]):
            self.assertEqual(self.call("--resume", *opts, rc=1)["code"], "batch_definition_changed")
        self.prompt.write_text("Different", encoding="utf-8")
        self.assertEqual(self.call("--resume", rc=1)["code"], "batch_definition_changed")
        self.assertEqual(self.run_once.call_count, 1)

    def test_unfinished_start_skipped_even_with_receipt(self):
        def crash(*args, **kwargs):
            self.success(*args, **kwargs)
            raise KeyboardInterrupt

        self.run_once.side_effect = crash
        self.assertEqual(self.call(rc=1)["code"], "interrupted")
        self.run_once.side_effect = self.success
        report = self.call("--resume", rc=1)
        self.assertEqual((report["pending"], report["success"], report["never_started"]), (1, 2, 0))
        self.assertEqual(self.sent, ["Extract colors\n\n" + text for _, text in self.items])
        self.assertEqual(self.call("--resume", rc=1)["started_now"], 0)

    def test_blocked_and_pending_are_not_retried_or_echoed(self):
        self.run_once.return_value = dict(status="blocked", code="request_busy", delivery="not_sent")
        self.run_once.side_effect = None
        self.assertEqual(self.call(rc=1)["failed"], 1)
        self.run_once.return_value = dict(status="stopped_do_not_resend", hold="ledger_unconfirmed",
                                          code="timeout", reservation_id="b"*32, request_ref="A"*16,
                                          text="redacted", total_tokens=99)
        self.assertEqual(self.call("--resume", rc=1)["pending"], 1)
        last = self.events()[-1]
        self.assertEqual(last["request_ref"], "A"*16)
        self.assertNotIn("total_tokens", last)
        self.assertNotIn("text", last)
        self.run_once.side_effect = self.success
        self.assertEqual(self.call("--resume", rc=1)["success"], 1)
        self.assertEqual(self.sent, ["Extract colors\n\ngreen leaf"])
        self.assertEqual(self.call("--resume", rc=1)["started_now"], 0)

    def test_lost_tail_or_corrupt_checkpoint_never_replays(self):
        self.call("--limit", "1")
        raw = self.log.read_bytes()
        for corruption in (raw.splitlines(keepends=True)[0], raw[:-3], raw.replace(b"007", b"008"), raw + raw):
            self.log.write_bytes(corruption)
            self.assertEqual(self.call("--resume", rc=1)["status"], "stopped")
        self.assertEqual(self.run_once.call_count, 1)

    def test_changed_or_missing_saved_result(self):
        self.call("--limit", "1")
        receipt = self.root / self.events()[0]["result"]
        receipt.write_bytes(b"{}")
        self.assertEqual(self.call("--resume", rc=1)["code"], "missing_or_changed_receipt")
        receipt.unlink()
        self.assertEqual(self.call("--resume", rc=1)["code"], "missing_or_changed_receipt")
        self.assertEqual(self.run_once.call_count, 1)

    def test_concurrent_handles_cannot_claim_the_next_record(self):
        self.call("--limit", "1")
        with batch.journal(self.root, True, True):
            self.assertEqual(self.call("--resume", rc=1)["code"], "batch_busy")
            self.assertEqual(self.call("--resume", apply=False, rc=1)["code"], "batch_busy")
        self.assertEqual(self.run_once.call_count, 1)
        self.assertEqual(self.call("--resume")["success"], 3)

    def test_process_death_releases_lock_but_keeps_start(self):
        child = """
import os, sys
sys.path.insert(0, sys.argv[1])
import scnet_batch as b
b.direct.delegate._preferences = lambda: ({}, set())
b.direct.guard.credential = lambda: os._exit(71)
b.direct.exchange = lambda *args: os._exit(72)
b.direct.run = lambda *args, **kwargs: os._exit(73)
sys.exit(b.main(sys.argv[2:]))
"""
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", child,
                                 str(SCRIPTS), *self.args, "--apply", "--cleared-public"],
                                cwd=self.home, timeout=20, capture_output=True)
        self.assertEqual(result.returncode, 73, result.stderr)
        report = self.call("--resume", rc=1)
        self.assertEqual((report["pending"], report["success"]), (1, 2))
        self.assertEqual(self.sent, ["Extract colors\n\nblue sky", "Extract colors\n\ngreen leaf"])

    def test_write_ahead_must_be_flushed_before_request(self):
        with patch.object(batch.os, "fsync", side_effect=[None, OSError()]):
            self.assertEqual(self.call(rc=1)["code"], "local_io_error")
        self.run_once.assert_not_called()
        self.assertEqual(self.call("--resume", rc=1)["pending"], 1)
        self.assertEqual(self.sent, ["Extract colors\n\nblue sky", "Extract colors\n\ngreen leaf"])

    def test_unsafe_paths(self):
        self.args[-1] = str(self.home / "OneDrive" / "batch")
        self.assertEqual(self.call(rc=1)["code"], "local_path_required")
        self.args[-1] = str(self.root)
        os.link(self.prompt, self.home / "alias")
        self.assertEqual(self.call(rc=1)["code"], "unsafe_path")
        self.run_once.assert_not_called()


if __name__ == "__main__":
    unittest.main()
