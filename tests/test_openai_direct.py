"""No credentials or network. Real CLI and controller, synthetic HTTPS and user profile."""
from contextlib import redirect_stdout, redirect_stderr
import http.client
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
    import openai_direct as api
finally:
    sys.path.pop(0)


class DirectTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.grant = self.home / "private" / "openai-grant.json"
        self.pause = self.grant.with_suffix(".paused")
        self.input = self.home / "brief.txt"
        self.input.write_text("Synthetic input", encoding="utf-8-sig")
        self.output = self.home / "result.json"
        self.mark = self.home / "result.json.started"
        unapproved = "dummy process override"
        self.enterContext(patch.dict(os.environ, OPENAI_API_KEY=unapproved, RESEARCH_WORKER="",
                                     OPENAI_BASE_URL="https://invalid.example/", SSLKEYLOGFILE=""))
        self.enterContext(patch.object(api.delegate, "PREFERENCES", self.home / "prefs.json"))
        self.enterContext(patch.object(api, "policy_path", return_value=self.grant))
        self.secret = "sk-" + "s" * 25
        self.key = self.enterContext(patch.object(api, "credential", return_value=self.secret))
        self.https = self.enterContext(patch.object(http.client, "HTTPSConnection"))
        self.conn = self.https.return_value
        self.reply = self.conn.getresponse.return_value.__enter__.return_value
        for name in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen"):
            denied = self.enterContext(patch(name, side_effect=AssertionError("offline only")))
            self.addCleanup(denied.assert_not_called)
        self.data = dict(id="resp_sample", object="response", status="completed",
                         model=api.TERRA + "-2026-12-01",
                         output=[dict(type="reasoning"), dict(type="message", role="assistant",
                                 status="completed", content=[dict(type="output_text", text="三")])],
                         usage={"total_tokens": 999})
        self.stub(200, self.data)
        self.auth = ["authorize", "--grant-only", "--no-paid-source", "--apply"]
        self.opts = ["request", "--model", api.TERRA, "--task", "extract", "--grant-only",
                     "--input", str(self.input), "--output", str(self.output)]
        self.live = self.opts + ["--apply", "--cleared-public"]

    def stub(self, status, data):
        raw = api.encode(data)
        self.reply.status = status
        self.reply.length = len(raw)
        self.reply.getheader.return_value = "application/json; charset=utf-8"
        self.reply.read.return_value = raw

    def call(self, argv, rc=0):
        with redirect_stdout(StringIO()) as output:
            code = api.main(argv)
        value = output.getvalue()
        for forbidden in (self.secret, "Synthetic input", "total_tokens", "private-message", "resp_sample"):
            self.assertNotIn(forbidden, value)
        self.assertEqual(code, rc, value)
        return json.loads(value)

    def test_preview_disconnected_and_flags_required(self):
        self.assertEqual(self.call(self.opts)["status"], "preview")
        self.assertEqual(self.call(self.opts + ["--apply"], 1)["code"], "clearance_required")
        with redirect_stderr(StringIO()):
            for args in ([v for v in self.live if v != "--grant-only"], self.auth[:-2] + ["--apply"]):
                with self.assertRaises(SystemExit):
                    self.call(args)
        self.assertFalse(self.mark.exists())
        self.key.assert_not_called()
        self.https.assert_not_called()

    def test_grant_required_and_bound_to_key(self):
        self.assertEqual(self.call(self.live, 1)["code"], "grant_not_bound")
        self.call(self.auth)
        before = self.grant.read_bytes()
        self.assertNotIn(self.secret.encode(), before)
        self.key.return_value = "different"
        self.assertEqual(self.call(self.live, 1)["code"], "grant_not_bound")
        self.assertEqual(self.call(self.auth, 1)["code"], "existing_grant_differs")
        self.assertEqual(before, self.grant.read_bytes())
        self.https.assert_not_called()

    def test_disabled_or_worker_never_uses_key(self):
        with patch.dict(os.environ, RESEARCH_WORKER="true"):
            self.call(self.auth, 1)
            self.call(self.live, 1)
        api.delegate.PREFERENCES.write_text('{"disabled":["openai-terra"]}', encoding="utf-8")
        self.assertEqual(self.call(self.live, 1)["code"], "provider_disabled")
        self.key.assert_not_called()
        self.https.assert_not_called()

    def test_mismatch_or_restricted_input(self):
        self.assertEqual(self.call(self.live + ["--model", api.ASTRA], 1)["code"], "model_task_mismatch")
        self.call(self.live + ["--max-output", "2000000"], 1)
        for content in ("", "a" * (api.INPUT_LIMIT + 1), "data /data/private/x", "name@example.org",
                        "password: test", "use " + self.secret):
            self.input.write_text(content, encoding="utf-8")
            self.call(self.live, 1)
        self.key.assert_not_called()
        self.https.assert_not_called()

    def test_official_endpoint_single_request_no_model_tools(self):
        self.call(self.auth)
        self.conn.request.side_effect = lambda *a, **kw: self.assertTrue(self.mark.is_file())
        result = self.call(self.live)
        self.assertEqual(result["actual_model"], self.data["model"])
        self.https.assert_called_once_with("api.openai.com", timeout=600)
        self.conn.request.assert_called_once()
        method, url, body, headers = self.conn.request.call_args.args
        self.assertEqual((method, url), ("POST", "/v1/responses"))
        self.assertEqual(headers["Authorization"], "Bearer " + self.secret)
        payload = json.loads(body)
        self.assertEqual(payload["input"], "Synthetic input")
        self.assertNotIn("tools", payload)
        self.assertIs(payload["store"], False)
        receipt = json.loads(self.output.read_bytes())
        self.assertEqual(receipt["text"], "三")
        self.assertEqual(receipt["response_id"], self.data["id"])
        self.assertNotIn("usage", receipt)
        self.assertNotIn("Synthetic input", self.mark.read_text())
        self.assertEqual(self.call(self.live, 1)["code"], "output_claimed")
        self.conn.request.assert_called_once()

    def test_credential_never_logged_or_sent_when_tls_logging_on(self):
        self.call(self.auth)
        with patch.dict(os.environ, SSLKEYLOGFILE="unsafe.log"):
            self.assertEqual(self.call(self.live, 1)["code"], "tls_logging_enabled")
        self.https.assert_not_called()

    def test_credit_or_payment_stop_survives_other_model_and_reauthorization(self):
        self.call(self.auth)
        self.stub(429, dict(error=dict(type="insufficient_quota", code="rate_limit_exceeded",
                                       message="private-message")))
        self.assertEqual(self.call(self.live, 1)["code"], "insufficient_quota")
        self.assertTrue(self.pause.is_file())
        self.assertEqual(self.call(self.auth, 1)["code"], "grant_paused")
        other = self.live + ["--model", api.ASTRA, "--task", "check", "--output", str(self.home / "new")]
        self.assertEqual(self.call(other, 1)["code"], "grant_paused")
        self.conn.request.assert_called_once()
        with self.assertRaises(api.GuardError):
            api.Client(api.TERRA, read_only=True).respond({})
        self.conn.request.assert_called_once()

    def test_exhausted_no_response_versus_rate_limit(self):
        self.call(self.auth)
        self.stub(429, dict(error=dict(code="rate_limit_exceeded")))
        self.assertEqual(self.call(self.live, 1)["code"], "rate_limit_exceeded")
        self.assertFalse(self.pause.exists())
        self.stub(429, dict(error=dict(code="credit_balance_exhausted")))
        other = self.live + ["--output", str(self.home / "independent")]
        self.assertEqual(self.call(other, 1)["code"], "credit_balance_exhausted")
        self.assertTrue(self.pause.exists())
        self.assertEqual(self.conn.request.call_count, 2)

    def test_known_payment_risk_when_interrupted(self):
        self.call(self.auth)
        self.reply.status = 402
        self.reply.read.side_effect = KeyboardInterrupt()
        self.assertEqual(self.call(self.live, 1)["code"], "interrupted")
        self.assertTrue(self.pause.exists())
        self.assertFalse(self.output.exists())

    def test_timeout_keeps_marker_never_redirects_or_resends(self):
        self.call(self.auth)
        self.conn.getresponse.side_effect = TimeoutError("private-message")
        result = self.call(self.live, 1)
        self.assertEqual((result["status"], result["delivery"]), ("stopped_do_not_resend", "unknown"))
        self.assertFalse(self.output.exists())
        self.assertFalse(self.pause.exists())
        self.assertEqual(self.call(self.live, 1)["code"], "output_claimed")
        self.conn.request.assert_called_once()

    def test_no_redirect_credentials_or_raw_errors(self):
        self.call(self.auth)
        self.stub(307, dict(error=dict(code="private-message", message=self.secret)))
        self.assertEqual(self.call(self.live, 1)["code"], "http_307")
        self.conn.request.assert_called_once()
        self.assertFalse(self.output.exists())

    def test_unverified_outputs(self):
        self.call(self.auth)
        client = api.Client(api.TERRA)
        for override in (dict(id="bad"), dict(status="incomplete"), dict(incomplete_details={}),
                         dict(model=api.ASTRA), dict(model=api.TERRA + "-other"), dict(output=[]),
                         dict(output=[dict(type="function_call")])):
            with self.assertRaises(api.GuardError):
                client.verify({**self.data, **override})
        self.data["output"][1]["content"][0]["text"] = self.secret
        self.stub(200, self.data)
        self.call(self.live, 1)
        self.assertFalse(self.output.exists())

    def test_batch_fixed_paths_and_expiry_and_no_other_traffic(self):
        self.call(self.auth)
        client = api.Client(api.TERRA)
        client.upload(b"{}\n")
        client.create_batch("file-in")
        client.get_batch("batch_1")
        client.download("file-out")
        calls = self.conn.request.call_args_list
        self.assertEqual([c.args[:2] for c in calls], [
            ("POST", "/v1/files"), ("POST", "/v1/batches"), ("GET", "/v1/batches/batch_1"),
            ("GET", "/v1/files/file-out/content")])
        self.assertIn(b"expires_after[seconds]", calls[0].args[2])
        self.assertIn(b"172800", calls[0].args[2])
        self.assertEqual(json.loads(calls[1].args[2])["output_expires_after"]["seconds"], 86400)
        for method in (client.download, client.get_batch, client.create_batch):
            with self.assertRaises(api.GuardError):
                method("file-../billing")
        self.assertEqual(self.conn.request.call_count, 4)


if __name__ == "__main__":
    unittest.main()
