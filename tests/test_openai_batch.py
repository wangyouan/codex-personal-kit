"""Offline OpenAI Batch contract. No credentials, real preferences, SDK or network."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import openai_batch as batch
finally:
    sys.path.pop(0)


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.home / "run"
        self.progress = self.root / "progress.jsonl"
        self.prompt = self.home / "prompt.txt"
        self.prompt.write_text("Return the color", encoding="utf-8-sig")
        self.rows = self.home / "rows.jsonl"
        self.items = [("local-ID-007", "red tulip"), ("本地编号", "blue sky"), (7, "green leaf")]
        self.write(self.items)
        self.model = batch.api.TERRA
        self.args = ["--model", self.model, "--task", "extract", "--input", str(self.rows),
                     "--prompt", str(self.prompt), "--batch-dir", str(self.root), "--grant-only"]
        self.enterContext(patch.dict(os.environ, RESEARCH_WORKER=""))
        self.enterContext(patch.object(batch.delegate, "_preferences", return_value=({}, set())))
        for target, method in ((batch.api, "credential"), (batch.api, "policy_path"),
                               (batch.api.http.client, "HTTPSConnection")):
            blocked = self.enterContext(patch.object(target, method, side_effect=AssertionError))
            self.addCleanup(blocked.assert_not_called)
        # Exercise real prepare, verify and error handling, without invoking __init__.
        self.client = object.__new__(batch.api.Client)
        self.client.model = self.model
        self.client.binding = "synthetic-binding"
        self.client._key = "test-value-never-used"
        self.client._pause = Mock()
        self.build = self.enterContext(patch.object(batch.api, "Client", return_value=self.client))
        self.client.upload = Mock(side_effect=self.upload)
        self.client.create_batch = Mock(side_effect=self.create)
        self.client.get_batch = Mock(side_effect=self.retrieve)
        self.client.download = Mock(side_effect=self.download)
        self.data = dict(object="batch", id="batch_xyz", input_file_id="file-input", completion_window="24h",
                         endpoint="/v1/responses", status="validating")
        self.files = {}

    def write(self, rows):
        self.rows.write_text("".join(json.dumps(dict(id=i, text=t, other="private-field")) + "\n"
                                     for i, t in rows), encoding="utf-8")

    def call(self, *opts, apply=True, rc=0):
        args = self.args + list(opts) + (["--apply", "--cleared-public"] if apply else [])
        with redirect_stdout(StringIO()) as out:
            actual = batch.main(args)
        self.assertEqual(actual, rc, out.getvalue())
        return json.loads(out.getvalue())

    def last(self):
        # Windows locks byte 0. The remaining bytes can be inspected by a second handle.
        with self.progress.open("rb") as stream:
            stream.seek(1)
            return stream.read()

    def upload(self, raw):
        self.assertIn(b'"state":"started"', self.last())
        self.payload = [json.loads(line) for line in raw.splitlines()]
        return dict(id="file-input", object="file", purpose="batch", bytes=len(raw))

    def create(self, file_id):
        self.assertIn(b'"state":"creating"', self.last())
        self.assertEqual(file_id, "file-input")
        return dict(self.data)

    def retrieve(self, batch_id):
        self.assertEqual(batch_id, "batch_xyz")
        return dict(self.data)

    def complete(self):
        self.data.update(status="completed", model=self.model, output_file_id="file-output",
                         request_counts=dict(total=3, completed=3, failed=0))
        self.files["file-output"] = []
        for row in reversed(self.payload):
            color = row["body"]["input"].split("\n")[-1].split()[0]
            msg = dict(type="message", role="assistant", status="completed",
                       content=[dict(type="output_text", text=color)])
            body = dict(model=self.model + "-2026-10-02", id="resp_" + color, object="response",
                        status="completed", output=[msg], usage="omit_usage")
            self.files["file-output"].append(dict(custom_id=row["custom_id"], error=None,
                                                   response=dict(status_code=200, body=body)))

    def download(self, file_id):
        return b"".join(batch.encode(record) + b"\n" for record in self.files[file_id])

    def receipt(self, rid):
        return batch.folder(self.root, str(rid)) / "receipt.json"

    def test_preview_and_submit_then_read_once(self):
        self.assertEqual(self.call(apply=False)["status"], "preview")
        self.build.assert_not_called()
        self.assertFalse(self.root.exists())
        self.assertEqual(self.call()["status"], "submitted")
        self.client.get_batch.assert_not_called()
        self.build.assert_called_once_with(self.model)
        self.assertEqual(self.call(rc=1)["code"], "batch_exists_use_resume")
        before = self.progress.read_bytes()
        self.assertEqual(self.call("--resume", apply=False)["checkpoint"], "submitted")
        self.assertEqual(before, self.progress.read_bytes())
        self.assertEqual(self.build.call_count, 1)
        for status in ("validating", "in_progress", "cancelling", "finalizing"):
            self.data["status"] = status
            count = self.client.get_batch.call_count
            self.assertEqual(self.call("--resume")["status"], "pending")
            self.assertEqual(self.client.get_batch.call_count, count + 1)
            self.build.assert_called_with(self.model, read_only=True)
        self.client.download.assert_not_called()
        self.client.upload.assert_called_once()
        self.client.create_batch.assert_called_once()

    def test_reorder_and_redaction(self):
        self.call()
        self.assertEqual(len({r["custom_id"] for r in self.payload}), len(self.items))
        for row in self.payload:
            self.assertRegex(row["custom_id"], r"^[a-f0-9]{64}$")
            self.assertEqual((row["method"], row["url"], row["body"]["store"]), ("POST", "/v1/responses", False))
        for omit in ("private-field", "local-ID-007", "本地编号", "synthetic-binding"):
            self.assertNotIn(omit, batch.encode(self.payload).decode())
        self.write(reversed(self.items))
        self.complete()
        self.assertEqual(self.call("--resume")["status"], "success")
        for rid, text in self.items:
            saved = json.loads(self.receipt(rid).read_bytes())
            self.assertEqual((saved["id"], saved["text"]), (str(rid), text.split()[0]))
            self.assertEqual(saved["response_id"], "resp_" + text.split()[0])
            self.assertEqual(saved["actual_model"], self.model + "-2026-10-02")
            self.assertNotIn("usage", saved)
        self.assertEqual(self.call("--resume")["success"], 3)
        self.client.get_batch.assert_called_once()
        self.client.download.assert_called_once()
        for omit in ("private-field", "local-ID-007", "本地编号", "blue", "Return the color",
                     "synthetic-binding", "omit_usage", "resp_"):
            self.assertNotIn(omit, self.progress.read_text(encoding="utf-8"))
        self.receipt(7).write_bytes(b"changed")
        self.assertEqual(self.call("--resume", rc=1)["code"], "missing_or_changed_receipt")
        self.client.upload.assert_called_once()

    def test_csv_and_custom_fields(self):
        path = self.rows.with_suffix(".csv")
        path.write_text('key,record,other\n007,"red, blue",omit\n7,sun,omit\n', encoding="utf-8-sig")
        self.args[self.args.index(str(self.rows))] = str(path)
        self.assertEqual(self.call("--id-col", "key", "--text-col", "record")["total"], 2)
        self.assertNotIn("omit", batch.encode(self.payload).decode())
        self.assertIn("red, blue", batch.encode(self.payload).decode())

    def test_grant_clearance_worker_and_paths(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            batch.main(self.args[:-1])
        self.assertEqual(self.call("--apply", apply=False, rc=1)["code"], "clearance_required")
        with patch.dict(os.environ, RESEARCH_WORKER="1"):
            self.assertEqual(self.call(rc=1)["code"], "worker_or_grant_only")
        self.assertEqual(self.call("--resume", rc=1)["code"], "missing_checkpoint")
        self.args[self.args.index(str(self.root))] = str(self.home / "OneDrive" / "batch")
        self.assertEqual(self.call(rc=1)["code"], "local_path_required")
        self.build.assert_not_called()

    def test_missing_or_paused_authorization_creates_no_checkpoint(self):
        self.build.side_effect = batch.api.GuardError("grant_paused")
        self.assertEqual(self.call(rc=1)["code"], "grant_paused")
        self.assertFalse(self.root.exists())
        self.client.upload.assert_not_called()

    def test_local_disable_and_size_limits(self):
        with patch.object(batch.delegate, "_preferences", return_value=({}, {"openai-terra"})):
            self.assertEqual(self.call(rc=1)["code"], "provider_disabled")
        self.write([(i, "r" * 100000) for i in range(21)])
        self.assertEqual(self.call(rc=1)["code"], "input_size")
        self.write([(i, "r" * 100000) for i in range(19)])
        self.prompt.write_text("q" * 12000, encoding="utf-8")
        self.assertEqual(self.call(rc=1)["code"], "batch_too_large")
        self.build.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_preflight_full_input_before_upload(self):
        for bad in [(7, "again"), ("7", "dup"), (True, "x"), ("a/b", "x"), ("x", None),
                    ("x", " "), ("x", "/data/example/")]:
            self.write(self.items + [bad])
            self.assertEqual(self.call(rc=1)["status"], "stopped")
        self.write([("é", "a"), ("e\u0301", "b")])
        self.assertEqual(self.call(rc=1)["code"], "duplicate_id")
        self.write([(i, "red") for i in range(batch.MAX_ROWS + 1)])
        self.assertEqual(self.call(rc=1)["code"], "batch_too_large")
        self.build.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_resume_immutable_definition_key_and_lock(self):
        self.call()
        with batch.journal(self.root, True, True):
            self.assertEqual(self.call("--resume", rc=1)["code"], "batch_busy")
        self.write(self.items[:-1])
        self.assertEqual(self.call("--resume", rc=1)["code"], "batch_definition_changed")
        self.write(self.items)
        self.prompt.write_text("changed", encoding="utf-8")
        self.assertEqual(self.call("--resume", rc=1)["code"], "batch_definition_changed")
        self.prompt.write_text("Return the color", encoding="utf-8")
        self.client.binding = "different"
        self.assertEqual(self.call("--resume", rc=1)["code"], "binding_changed")
        self.client.get_batch.assert_not_called()
        self.client.upload.assert_called_once()

    def test_partial_failures_missing_output_and_counts(self):
        self.call()
        self.complete()
        output = self.files["file-output"]
        output.pop()
        self.files["file-errors"] = [dict(custom_id=output.pop()["custom_id"], response=None,
                                          error=dict(code="batch_expired", message="not-for-log"))]
        self.data.update(error_file_id="file-errors", status="expired")
        result = self.call("--resume", rc=1)
        self.assertEqual((result["status"], result["success"], result["failed"], result["missing"]),
                         ("attention", 1, 1, 1))
        self.assertFalse(result["counts_match"])
        self.assertEqual(self.call("--resume", rc=1), result)
        self.client.get_batch.assert_called_once()
        self.client.create_batch.assert_called_once()
        self.assertNotIn("not-for-log", self.progress.read_text(encoding="utf-8"))

    def test_count_discrepancy_does_not_pass(self):
        self.call()
        self.complete()
        self.data["request_counts"]["total"] = 4
        report = self.call("--resume", rc=1)
        self.assertEqual(report["status"], "attention")
        self.assertFalse(report["counts_match"])

    def test_incomplete_response_never_persists_partial_text(self):
        self.call()
        self.complete()
        row = self.files["file-output"][0]
        row["response"]["body"]["status"] = "incomplete"
        report = self.call("--resume", rc=1)
        self.assertEqual((report["success"], report["failed"]), (2, 1))
        saved = [json.loads(p.read_bytes()) for p in self.root.glob("records/*/receipt.json")]
        self.assertEqual(len(saved), 3)
        self.assertNotIn("text", next(r for r in saved if r["status"] == "failed"))

    def test_empty_errors_and_no_journal_field_echo(self):
        self.call()
        self.complete()
        self.data.update(errors=dict(object="list", data=[]))
        self.assertEqual(self.call("--resume")["status"], "success")
        parts = self.progress.read_bytes().splitlines(keepends=True)
        event = batch.read_event(parts[-1])
        event["report"]["private"] = "must not echo"
        self.progress.write_bytes(b"".join(parts[:-1]))
        with self.progress.open("r+b") as stream:
            batch.append(stream, event)
        self.assertEqual(self.call("--resume", rc=1)["code"], "damaged_checkpoint")
        self.client.get_batch.assert_called_once()

    def test_batch_validation_billing_error_pauses_without_error_file(self):
        self.call()
        self.data.update(status="failed", errors={"data": [{"code": "insufficient_quota"}]})
        self.assertEqual(self.call("--resume", rc=1)["status"], "attention")
        self.client._pause.assert_called_once_with("insufficient_quota")
        self.client.download.assert_not_called()

    def test_billing_errors_inside_http_200_are_observed(self):
        self.call()
        self.data.update(status="completed", error_file_id="file-errors")
        one, two, three = (row["custom_id"] for row in self.payload)
        self.files["file-errors"] = [
            dict(custom_id=one, error=dict(code="credit_balance_exhausted")),
            dict(custom_id=two, response=dict(status_code=429, body=dict(error=dict(type="insufficient_quota")))),
            dict(custom_id=three, response=dict(status_code=402, body={}))]
        report = self.call("--resume", rc=1)
        self.assertEqual(report["failed"], 3)
        for code in ("credit_balance_exhausted", "insufficient_quota", "http_402"):
            self.client._pause.assert_any_call(code)
        self.assertNotIn("credit_balance_exhausted", self.progress.read_text(encoding="utf-8"))

    def test_rate_limit_and_duplicate_across_error_file(self):
        self.call()
        self.complete()
        self.data.update(error_file_id="file-errors")
        self.files["file-errors"] = [
            dict(custom_id=self.payload[0]["custom_id"],
                 response=dict(status_code=429, body=dict(error=dict(code="rate_limit_exceeded"))))]
        self.assertEqual(self.call("--resume", rc=1)["code"], "duplicate_result")
        self.client._pause.assert_not_called()
        self.client.upload.assert_called_once()
        self.assertEqual(list((self.root / "records").iterdir()), [])

    def test_terminal_failure_never_resubmitted(self):
        self.call()
        self.data.update(status="failed", errors={"data": [{"message": "private"}]})
        self.assertEqual(self.call("--resume", rc=1)["missing"], 3)
        self.assertEqual(self.call("--resume", rc=1)["status"], "attention")
        self.client.get_batch.assert_called_once()
        self.client.create_batch.assert_called_once()
        self.client.download.assert_not_called()

    def test_bad_identity_and_replayed_or_invalid_rows(self):
        self.call()
        self.complete()
        for field, value in (("model", "wrong"), ("endpoint", "/other"), ("input_file_id", "file-other"),
                             ("id", "batch_other"), ("output_file_id", "file-input"), ("status", "unknown")):
            with patch.dict(self.data, {field: value}):
                self.assertEqual(self.call("--resume", rc=1)["status"], "stopped")
        self.client.download.assert_not_called()
        output = self.files["file-output"]
        for extra in (output[0], dict(custom_id="unknown")):
            output.append(extra)
            self.assertEqual(self.call("--resume", rc=1)["status"], "stopped")
            output.pop()
        with patch.dict(output[1]["response"]["body"], id=output[0]["response"]["body"]["id"]):
            self.assertEqual(self.call("--resume", rc=1)["code"], "duplicate_response")
        output[0]["response"]["body"]["model"] = "incorrect"
        self.assertEqual(self.call("--resume", rc=1)["code"], "model_mismatch")
        self.assertEqual(list((self.root / "records").iterdir()), [])
        self.client.upload.assert_called_once()

    def test_interruption_between_posts(self):
        self.client.upload.side_effect = KeyboardInterrupt
        self.assertEqual(self.call(rc=1)["code"], "interrupted")
        self.assertEqual(self.call("--resume", rc=1)["code"], "unconfirmed_do_not_resend")
        self.client.upload.assert_called_once()
        self.client.create_batch.assert_not_called()

    def test_unconfirmed_create_never_reposted(self):
        self.client.create_batch.side_effect = OSError("private-error")
        self.assertNotIn("private-error", str(self.call(rc=1)))
        self.assertEqual(self.call("--resume", rc=1)["code"], "unconfirmed_do_not_resend")
        self.client.upload.assert_called_once()
        self.client.create_batch.assert_called_once()
        self.client.get_batch.assert_not_called()

    def test_fsync_failure_blocks_create(self):
        with patch.object(os, "fsync", side_effect=[None, OSError()]):
            self.assertEqual(self.call(rc=1)["status"], "stopped")
        self.assertEqual(self.call("--resume", rc=1)["code"], "unconfirmed_do_not_resend")
        self.client.upload.assert_called_once()
        self.client.create_batch.assert_not_called()

    def test_partial_local_results_recovered_only_by_read(self):
        self.call()
        self.complete()
        with patch.object(os, "fsync", side_effect=[None, KeyboardInterrupt]):
            self.assertEqual(self.call("--resume", rc=1)["code"], "interrupted")
        self.assertEqual(len(list(self.root.glob("records/*/receipt.json"))), 2)
        self.assertEqual(self.call("--resume")["success"], 3)
        self.client.upload.assert_called_once()
        self.client.create_batch.assert_called_once()
        self.assertEqual(self.client.get_batch.call_count, 2)

    def test_corrupt_checkpoint(self):
        self.call()
        raw = self.progress.read_bytes()
        for corruption in (raw[:-3], raw.replace(b"batch_xyz", b"batch_abc"), raw + raw):
            self.progress.write_bytes(corruption)
            self.assertEqual(self.call("--resume", rc=1)["status"], "stopped")
        self.client.get_batch.assert_not_called()
        self.client.create_batch.assert_called_once()


if __name__ == "__main__":
    unittest.main()
