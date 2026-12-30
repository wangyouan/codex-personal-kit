"""Offline contract. Never connect to a service or the user's DPAPI store."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import scnet_direct as direct
    from scnet_guard import MAX, FLASH
finally:
    sys.path.pop(0)

FAKE = "fake_key_hidden_in_errors"
TICKET = "fa" * 16
TEXT = "private-test-body"
FREE = "--scnet-free-only"
APPLY = ["--cleared-public", "--apply"]


def reply(model=MAX, content="2"):
    return dict(model=model, choices=[dict(finish_reason="stop",
                message=dict(role="assistant", content=content))],
                usage=dict(prompt_tokens=20, completion_tokens=10, total_tokens=30))


class DirectTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.source, self.target = self.base / "brief.txt", self.base / "result.json"
        self.source.write_text(TEXT, encoding="utf-8")
        self.base_args = ["request", "--input", str(self.source), "--task", "test"]
        self.write_args = self.base_args + ["--output", str(self.target)] + APPLY
        self.http = self.start(direct.http.client, "HTTPSConnection")
        self.guard = self.start(direct, "guard")
        self.guard.credential.return_value = FAKE
        self.guard.reserve.return_value = TICKET
        self.guard.complete.return_value = {"remaining": 100}
        self.pref = self.start(direct.delegate, "_preferences")
        self.pref.return_value = ({}, set())
        self.response = self.http.return_value.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.length = None
        self.response.getheader.return_value = "application/json; charset=utf-8"
        self.response.read.return_value = json.dumps(reply()).encode()

    def start(self, obj, name):
        handle = patch.object(obj, name)
        self.addCleanup(handle.stop)
        return handle.start()

    def call(self, args, model=MAX):
        out = StringIO()
        with redirect_stdout(out):
            code = direct.main(["--model", model, FREE, *args])
        raw = out.getvalue()
        for val in (TEXT, FAKE, "untrusted-error"):
            self.assertNotIn(val, raw)
        status = json.loads(raw)
        self.assertEqual(code, int(status["status"] in ("blocked", "stopped_do_not_resend")))
        return status

    def test_offline(self):
        self.assertEqual(self.call(self.base_args)["status"], "preview")
        self.assertEqual(self.call(["probe"], FLASH)["status"], "preview")
        self.guard.credential.assert_not_called()
        self.http.assert_not_called()

    def test_strict_option_pairs(self):
        from contextlib import redirect_stderr
        for argv in (["--model", MAX, "probe"], ["--model", "other", FREE, "probe"],
                     ["--model", MAX, FREE, "probe", "--input", str(self.source)],
                     ["--model", FLASH, FREE, "request", "--task", "review", "--input", "x"],
                     ["--model", MAX, FREE, "confirm", "--apply"],
                     ["--model", MAX, FREE, "activate", "--apply"]):
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                direct.main(argv)
        self.http.assert_not_called()

    def test_roles_scopes_and_input(self):
        for mode, model in direct.TASKS.items():
            args = [*self.base_args[:-1], mode]
            self.assertEqual(self.call(args, model)["status"], "preview")
            self.assertEqual(self.call(args, FLASH if model == MAX else MAX)["status"], "blocked")
        for body in (" ", "a" * 32769, "email@example.com", "ORBiS", "d:\\private\\data",
                     "authorization: bearer " + FAKE, "CSMAR 库", "api_key=" + FAKE):
            self.source.write_text(body, encoding="utf-8")
            self.assertEqual(self.call(self.write_args)["status"], "blocked")
        self.http.assert_not_called()
        self.guard.credential.assert_not_called()

    def test_missing_clearance_disabled_nested_or_no_output(self):
        for args in (self.base_args + APPLY, self.write_args[:-2] + ["--apply"],
                     ["probe", "--apply"]):
            self.assertEqual(self.call(args)["status"], "blocked")
        self.target.touch()
        self.assertEqual(self.call(self.write_args)["status"], "blocked")
        with patch.dict(os.environ, RESEARCH_WORKER="1"):
            self.assertEqual(self.call(["probe", *APPLY])["status"], "blocked")
        self.pref.return_value = ({}, {"scnet-max"})
        self.assertEqual(self.call(["probe", *APPLY])["status"], "blocked")
        self.guard.credential.assert_not_called()
        self.http.assert_not_called()

    def test_failed_reservation_never_sends(self):
        self.guard.reserve.side_effect = ValueError(FAKE)
        self.assertEqual(self.call(self.write_args)["status"], "blocked")
        self.http.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_request(self):
        def reserved(*args, **kwargs):
            self.http.assert_not_called()
            return TICKET
        self.guard.reserve.side_effect = reserved
        status = self.call(self.write_args)
        self.assertEqual(status["status"], "success")
        self.http.assert_called_once_with("api.scnet.cn", timeout=120)
        method, path, body, headers = self.http.return_value.request.call_args.args
        self.assertEqual((method, path), ("POST", "/api/llm/v1/chat/completions"))
        self.assertEqual(headers["Authorization"], "Bearer " + FAKE)
        self.assertEqual(json.loads(body), dict(model=MAX, messages=[{"role":"user","content":TEXT}],
                                                max_tokens=8192, stream=False))
        self.guard.reserve.assert_called_once_with(MAX, FAKE, len(body) + 8192 + 4096, False, body=body)
        self.guard.complete.assert_called_once_with(MAX, FAKE, False, 30, TICKET)
        receipt = json.loads(self.target.read_text(encoding="utf-8"))
        self.assertEqual(receipt["reservation_id"], TICKET)
        self.assertEqual(receipt["text"], "2")
        self.assertEqual(receipt["status"], "success")
        self.assertNotIn(FAKE, str(receipt))
        self.assertNotIn(TEXT, str(receipt))

    def test_probe_fixed_answer_and_model(self):
        for model, answer in ((FLASH, "天气"), (MAX, "2")):
            self.response.read.return_value = json.dumps(reply(model, answer)).encode()
            result = self.call(["probe", *APPLY], model)
            self.assertEqual(result["status"], "verified_probe")
            self.assertNotIn("text", result)
            self.guard.complete.assert_called_with(model, FAKE, True, 30, TICKET)
        self.response.read.return_value = json.dumps(reply(MAX, "incorrect")).encode()
        self.assertEqual(self.call(["probe", *APPLY])["status"], "stopped_do_not_resend")
        self.assertEqual(self.guard.complete.call_count, 2)

    def test_save_failure_reports_accounting_and_does_not_publish_or_repeat(self):
        def record(*args):
            self.assertFalse(self.target.exists())
            # Simulate another process creating the file after preflight.
            self.target.write_text("other worker", encoding="utf-8")
            return {"state":"active", "debited":30, "released":100, "remaining":456}
        self.guard.complete.side_effect = record
        report = self.call(self.write_args)
        self.assertEqual(report["status"], "stopped_do_not_resend")
        self.assertEqual((report["stage"], report["debited"], report["remaining"]), ("save",30,456))
        self.assertEqual(self.target.read_text(encoding="utf-8"), "other worker")
        self.guard.complete.assert_called_once_with(MAX, FAKE, False, 30, TICKET)
        self.guard.mark_stopped.assert_not_called()
        self.http.assert_called_once()

    def test_ledger_error_does_not_publish_output(self):
        self.guard.complete.side_effect = OSError(FAKE)
        result = self.call(self.write_args)
        self.assertEqual(result["status"], "stopped_do_not_resend")
        self.assertEqual(result["stage"], "ledger")
        self.assertEqual(result["reservation_id"], TICKET)
        self.guard.mark_stopped.assert_called_once_with(MAX, FAKE, TICKET, reason="ledger_write",
                                                       request_ref=None, suspend=False)
        self.assertFalse(self.target.exists())
        self.http.assert_called_once()

    def test_reconciliation_requires_confirmation_and_has_no_network(self):
        from contextlib import redirect_stderr
        fields = ["reconcile", "--checked", "2030-01-01T16:10:00+08:00",
                  "--debit", "30", "--reservation-id", TICKET, "--console-free-only",
                  "--no-charge", "--final-usage-verified"]
        for flag in ("--console-free-only","--no-charge","--final-usage-verified"):
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                self.call([f for f in fields if f != flag]+["--apply"])
        self.assertEqual(self.call(fields)["status"], "blocked")
        self.guard.reconcile.assert_not_called()
        self.guard.reconcile.return_value = {"remaining":456, "state":"active"}
        self.assertEqual(self.call(fields+["--apply"])["status"], "reconciled")
        self.guard.reconcile.assert_called_once_with(MAX, FAKE, fields[2], 30, TICKET)
        self.guard.reserve.assert_not_called()
        self.http.assert_not_called()

    def test_rejects_invalid_receipts(self):
        cases = [reply(FLASH), reply(MAX, ""), reply(MAX, FAKE),
                 reply(MAX, "<think>incomplete"), dict(reply(), error=FAKE)]
        for key, value in (("finish_reason", "length"), ("finish_reason","tool_calls"),
                           ("message", dict(role="assistant",content=TEXT,tool_calls=[{}]))):
            obj = reply()
            obj["choices"][0][key] = value
            cases.append(obj)
        for triple in ((1, 2, 8), (True, 1, 2), (2, 8193, 8195), (99999, 1, 100000)):
            cases.append(dict(reply(), usage=dict(zip(reply()["usage"], triple))))
        for data in cases:
            self.response.read.return_value = json.dumps(data).encode()
            self.assertEqual(self.call(self.write_args)["status"], "stopped_do_not_resend")
        self.assertEqual(self.http.call_count, len(cases))
        self.guard.complete.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_transport_no_retry_or_redirect(self):
        for status in (301, 307, 401, 402, 403, 429, 500, 503):
            self.response.status = status
            out = self.call(self.write_args)
            self.assertEqual(out["status"], "stopped_do_not_resend")
            self.assertEqual((out["code"], out["http_status"]), ("http_error", status))
            self.assertEqual(out["hold"], "safety_stop" if status in (401,402,403) else "frozen")
        self.response.status = 200
        self.response.read.side_effect = [b'{"a":1,"a":2}', b"0" * (direct.MAX_BYTES + 1),
                                          TimeoutError("untrusted-error")]
        for _ in range(3):
            self.assertEqual(self.call(self.write_args)["status"], "stopped_do_not_resend")
        self.assertEqual(self.http.call_count, 11)
        self.guard.complete.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_transport_phase_and_sanitized_errors(self):
        client = self.http.return_value
        for exc, code in ((socket.gaierror(FAKE), "dns"), (ssl.SSLError(FAKE), "tls"),
                          (TimeoutError(FAKE), "timeout"), (ConnectionRefusedError(FAKE), "connection_refused")):
            client.connect.side_effect = exc
            out = self.call(self.write_args)
            self.assertEqual((out["code"], out["phase"], out["delivery"]), (code, "connect", "not_sent"))
        client.request.assert_not_called()
        client.connect.side_effect = None
        client.getresponse.side_effect = ConnectionResetError(FAKE)
        out = self.call(self.write_args)
        self.assertEqual((out["code"], out["phase"], out["delivery"]),
                         ("connection_reset", "response_headers", "unknown"))
        client.getresponse.side_effect = None
        self.response.getheader.side_effect = lambda k, _: "application/json" if k == "Content-Type" else FAKE
        self.response.length = 40
        self.response.read.return_value = b"{}"
        out = self.call(self.write_args)
        self.assertEqual(out["code"], "short_read")
        self.assertNotIn("request_ref", out)
        self.response.length = None
        self.response.getheader.side_effect = lambda k, _: "application/json" if k == "Content-Type" else "a"*16
        self.response.read.return_value = b"untrusted-error"
        out = self.call(self.write_args)
        self.assertEqual((out["code"],out["request_ref"]), ("invalid_json", "a"*16))

    def test_migrate_only_exact_stopped_request_offline(self):
        args = ["isolate", "--reservation-id", TICKET]
        self.assertEqual(self.call(args)["status"], "blocked")
        self.guard.credential.assert_not_called()
        self.assertEqual(self.call(args + ["--apply"])["status"], "isolated")
        self.guard.isolate.assert_called_once_with(MAX, FAKE, TICKET)
        self.guard.reserve.assert_not_called()
        self.http.assert_not_called()

    def test_local_rejection_stage_has_no_delivery(self):
        self.source.write_text("email@example.com", encoding="utf-8")
        out = self.call(self.write_args)
        self.assertEqual((out["code"],out["stage"],out["delivery"]), ("input_restricted","input","not_sent"))
        self.source.write_text("public", encoding="utf-8")
        self.guard.reserve.side_effect = direct.GuardError("reservation_denied")
        out = self.call(self.write_args)
        self.assertEqual((out["code"],out["stage"],out["delivery"]), ("reservation_denied","reserve","not_sent"))
        self.http.assert_not_called()


if __name__ == "__main__":
    unittest.main()
