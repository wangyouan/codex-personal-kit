"""Offline contract tests. Use real dispatch and verification, fake every transport."""
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "scripts/oc_mcp"),
                                str(ROOT / "skills/research-orchestrator/scripts"), *sys.path]):
    import provider as p


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.job = self.base / "run1"
        self.prompt = "合成题 20+17？"
        self.prefs = self.enterContext(patch.object(p.oc.delegate, "_preferences", return_value=({}, set())))
        self.enterContext(patch.object(p.oc, "executable", return_value="fake"))
        self.enterContext(patch.object(socket.socket, "connect", side_effect=AssertionError))
        self.enterContext(patch.object(p.oc.gpt, "dispatch", side_effect=AssertionError))
        self.enterContext(patch.object(p.oc.oc_sources.sc, "run", side_effect=AssertionError))
        self.enterContext(patch.object(p.oc.oc_sources.endpoints, "request_text", side_effect=AssertionError))
        self.source = p.oc.oc_sources.run
        self.applications = []
        self.enterContext(patch.object(p.oc.oc_sources, "run", side_effect=self.offline))
        self.enterContext(patch.object(p.oc.oc_bridge, "launch", side_effect=self.fake_cli))
        self.original = p.oc.dispatch
        self.dispatch = self.enterContext(patch.object(p.oc, "dispatch", wraps=self.original))
        self.answer = "37"

    def approved(self, *args, **kwargs):
        return p.execute(*args, **kwargs, still_authorized=lambda: True)

    def offline(self, provider, task, raw, work, *, apply, max_output=None):
        if not apply:
            return self.source(provider, task, raw, work, apply=False, max_output=max_output)
        self.applications.append((provider, task, raw))
        result = dict(status="success", provider=provider, model=p.MODELS[provider],
                      finish_reason="stop", text=self.answer)
        if provider.startswith("openai-"):
            result.update(response_id="resp_demo", finish_reason="completed",
                          model=result["model"] + "-2026-12-01")
        elif provider.startswith("scnet-"):
            result["reservation_id"] = "a" * 32
        return result

    def fake_cli(self, exe, model, prompt, invoke, events):
        result = invoke()
        stream = [dict(type="step_start"), dict(type="text", part=dict(text=result["text"])),
                  dict(type="step_finish", part=dict(reason="stop"))]
        events.write_bytes(b"\n".join(json.dumps(dict(sessionID="ses_1", **e)).encode() for e in stream))

    def test_explicit_routes_and_dual_finish(self):
        routes = {"openai-astra": "check", "openai-terra": "extract", "scnet-max": "test",
                  "scnet-glm-flash": "classify", "xmu-m4": "check", "xmu-glm": "organize"}
        self.assertEqual(routes.keys(), p.MODELS.keys())
        for name, task in routes.items():
            with self.subTest(name=name):
                info = p.preview(name, task, self.prompt)
                self.assertEqual(info["status"], "preview", info)
                self.assertEqual(info["model"], p.MODELS[name])
                gpt = name.startswith("openai-")
                out = self.approved(name, task, self.prompt, self.base / name)
                self.assertEqual(out, dict(status="success", answer=self.answer, provider=name,
                                           model=p.MODELS[name] + ("-2026-12-01" if gpt else ""),
                                           provider_finish="completed" if gpt else "stop", local_finish="stop"))
                args = self.dispatch.call_args.args[0]
                self.assertTrue(args.apply and args.cleared_public)
                self.assertIs(args.grant_only, gpt)
                self.assertIs(args.scnet_free_only, name.startswith("scnet-"))
                self.assertEqual(self.applications[-1], (name, task, self.prompt.encode()))
        self.assertEqual(len(self.applications), 6)
        self.assertEqual(self.dispatch.call_count, 6)

    def test_preflight_denies(self):
        for name, task, text, prior in [
            ("openai-auto", "check", "x", None), ("xmu", "check", "x", None),
            ("openai-terra", "check", "x", None), ("scnet-max", "classify", "x", None),
            ("openai-astra", "check", "x", "codex"), ("scnet-max", "test", "x", "codex"),
            ("xmu-glm", "check", "x", "scnet-glm-flash"), ("xmu-m4", "check", "x", "bad"),
            ("xmu-m4", "check", "password=ExampleSyntheticOnly", None),
            ("xmu-m4", "check", "  ", None), ("xmu-m4", "check", "a" * 16385, None),
        ]:
            with self.subTest(name=name, task=task, prior=prior):
                out = self.approved(name, task, text, self.job, prior)
                self.assertEqual(out["status"], "blocked", out)
                self.assertEqual(out["delivery"], "not_sent")
        self.prefs.return_value = ({}, {"xmu-m4"})
        self.assertEqual(p.preview("xmu-m4", "check", self.prompt)["code"], "provider_disabled")
        self.dispatch.assert_not_called()
        self.assertEqual(list(self.base.iterdir()), [])

    def test_refuse_reuse_or_ambiguous_paths(self):
        self.job.mkdir()
        existing = self.base / "used.brief"
        existing.write_bytes(b"do not replace")
        for job in [self.job, self.base / "used", Path("relative"), self.base / ".." / "other",
                    self.base / "OneDrive" / "job", self.base / "foo.bar"]:
            self.assertEqual(self.approved("xmu-m4", "code", self.prompt, job)["status"], "blocked")
        self.assertEqual(existing.read_bytes(), b"do not replace")
        self.dispatch.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows share flags")
    def test_deny_modification_while_dispatching(self):
        def locked(args):
            with self.assertRaises(PermissionError):
                args.input.write_bytes(b"changed")
            with self.assertRaises(PermissionError):
                args.input.unlink()
            return self.original(args)
        self.dispatch.side_effect = locked
        out = self.approved("xmu-m4", "code", self.prompt, self.job, prior="codex")
        self.assertEqual(out["status"], "success", out)
        self.assertEqual(self.dispatch.call_args.args[0].independent_of, "codex")

    def test_failure_redacted_no_retry(self):
        self.dispatch.return_value = dict(status="blocked", code="credential_sandbox",
                                          stage="credential", delivery="not_sent", text="private")
        self.assertEqual(self.approved("scnet-max", "test", self.prompt, self.job),
                         dict(status="blocked", code="credential_sandbox",
                              stage="credential", delivery="not_sent"))
        self.dispatch.assert_called_once()
        self.dispatch.side_effect = p.GuardError("private_value")
        self.assertEqual(self.approved("scnet-max", "test", self.prompt, self.base / "second"),
                         dict(status="stopped_do_not_resend", code="guard_rejected",
                              stage="controller", delivery="unknown"))
        self.assertEqual(self.dispatch.call_count, 2)

    def test_incomplete_or_mismatched_receipts(self):
        for n, (name, key, value) in enumerate([
            ("started.json", "sha256", "wrong"), ("source.partial.json", "model", "other"),
            ("source.partial.json", "finish_reason", "length"),
            ("source.partial.json", "response_id", "resp_different"),
            ("result.json", "text", "changed"), ("status.json", "session_id", "other"),
            ("events.partial.jsonl", None, None), ("status.json", None, None),
        ]):
            with self.subTest(name=name, key=key):
                def corrupt(args):
                    result = self.original(args)
                    path = args.job_dir / name
                    if key is not None:
                        path.write_bytes(json.dumps(json.loads(path.read_bytes()) | {key: value}).encode())
                    elif name.endswith(".jsonl"):
                        path.write_bytes(path.read_bytes().rsplit(b"\n", 1)[0])
                    else:
                        path.unlink()
                    return result
                self.dispatch.side_effect = corrupt
                out = self.approved("openai-astra", "check", self.prompt, self.base / f"run{n}")
                self.assertEqual(out, dict(status="stopped_do_not_resend", stage="receipt",
                                           code="receipt_mismatch", delivery="response_received"))
                self.assertEqual(len(self.applications), n + 1)

    def test_sensitive_mock_response(self):
        self.answer = "password=ExampleSyntheticOnly"
        out = self.approved("xmu-m4", "check", self.prompt, self.job)
        self.assertEqual(out["status"], "stopped_do_not_resend")
        self.assertNotIn("answer", out)

    def test_consent_is_a_required_keyword(self):
        with self.assertRaises(TypeError):
            p.execute("xmu-m4", "check", self.prompt, self.job)
        with self.assertRaises(TypeError):
            p.execute("xmu-m4", "check", self.prompt, self.job, None, lambda: True)
        self.dispatch.assert_not_called()

    def test_cancel_or_disconnect_before_dispatch_and_before_apply(self):
        original = p.oc.oc_sources.run
        for n, checks in enumerate([[False], [ConnectionError("private")], [1],
                                    [True, False], [True, BrokenPipeError("private")], [True, None]]):
            with self.subTest(n=n):
                job = self.base / f"cancel{n}"
                self.dispatch.reset_mock()
                authorized = Mock(side_effect=checks)
                out = p.execute("scnet-max", "test", self.prompt, job, still_authorized=authorized)
                self.assertEqual(out, dict(status="blocked", stage="controller",
                                           code="cancelled_before_send", delivery="not_sent"))
                self.assertEqual(authorized.call_count, len(checks))
                self.assertEqual(self.dispatch.call_count, len(checks)-1)
                self.assertIs(p.oc.oc_sources.run, original)
                self.assertEqual(self.applications, [])
                if len(checks) == 2:
                    status = json.loads((job / "status.json").read_bytes())
                    self.assertEqual(status["code"], "cancelled_before_send")
                    self.assertEqual(status["delivery"], "not_sent")

    def test_duplicate_callback_cannot_call_source_twice(self):
        def duplicate(exe, model, prompt, invoke, events):
            invoke()
            invoke()
        p.oc.oc_bridge.launch.side_effect = duplicate
        authorized = Mock(return_value=True)
        original = p.oc.oc_sources.run
        out = p.execute("openai-astra", "check", self.prompt, self.job, still_authorized=authorized)
        self.assertEqual(out["status"], "stopped_do_not_resend")
        self.assertEqual(out["code"], "duplicate_request")
        self.assertNotEqual(out["delivery"], "not_sent")
        self.assertEqual(authorized.call_count, 2)
        self.assertEqual(len(self.applications), 1)
        self.assertIs(p.oc.oc_sources.run, original)

    def test_restore_after_dispatch_exception(self):
        original = p.oc.oc_sources.run
        self.dispatch.side_effect = KeyboardInterrupt
        out = self.approved("xmu-m4", "check", self.prompt, self.job)
        self.assertEqual(out["delivery"], "unknown")
        self.assertIs(p.oc.oc_sources.run, original)


if __name__ == "__main__":
    unittest.main()
