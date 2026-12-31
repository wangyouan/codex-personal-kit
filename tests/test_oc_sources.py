"""Offline source contract. No user preferences, ledgers, credentials or sockets."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"))
try:
    import oc_sources as oc
finally:
    sys.path.pop(0)


BRIEF = "Only return 37.\n".encode()
TICKET = "ab" * 16


def chat(model, reason="stop", text="37"):
    return dict(model=model, choices=[dict(finish_reason=reason, message=dict(role="assistant", content=text))],
                usage=dict(prompt_tokens=5, completion_tokens=2, total_tokens=7))


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        mock = self.enterContext
        self.net = mock(patch("http.client.HTTPSConnection", side_effect=AssertionError("no connections")))
        self.pref = mock(patch.object(oc.delegate, "_preferences", return_value=({}, set())))
        self.xmu = mock(patch.object(oc.endpoints, "_exchange", return_value=chat("mm-m4")))
        self.guard = mock(patch.object(oc.sc, "guard"))
        self.guard.credential.return_value = "fake-secret"
        self.guard.reserve.return_value = TICKET
        self.guard.complete.return_value = dict(remaining=123, debited=7)
        self.scnet = mock(patch.object(oc.sc, "exchange", return_value=chat("SCNet-Max")))
        self.key = mock(patch.object(oc.gpt, "credential", return_value="fake-secret"))
        self.policy = self.folder / "mock-policy.json"
        mock(patch.object(oc.gpt, "policy_path", return_value=self.policy))
        self.gpt = mock(patch.object(oc.gpt.Client, "respond"))

    def tearDown(self):
        self.net.assert_not_called()

    def invoke(self, provider, task, raw=BRIEF, **kwargs):
        result = oc.run(provider, task, raw, self.folder, apply=kwargs.pop("apply", True), **kwargs)
        for forbidden in ("remaining", "debited", "reservation\"", "tokens\"", "fake-secret", "private error"):
            self.assertNotIn(forbidden, json.dumps(result))
        return result

    def bind(self):
        self.policy.write_bytes(oc.gpt.encode(oc.gpt.policy(oc.gpt.binding_for("fake-secret"))) + b"\n")
        self.gpt.return_value = dict(object="response", id="resp_example", status="completed",
                                     model="gpt-6.3-astra-2026-12-31",
                                     output=[dict(type="message", role="assistant", status="completed",
                                                  content=[dict(type="output_text", text="37")])])

    def test_preview_never_claims_or_calls(self):
        tasks = {"openai-astra": "check", "openai-terra": "extract", "scnet-max": "structure",
                 "xmu-doubao-turbo": "extract", "xmu-glm53": "check", "xmu-kimi-pro": "review",
                 "xmu-qwen-max": "theory", "xmu-doubao-pro": "review",
                 "scnet-glm-flash": "classify", "xmu": "bulk", "xmu-m4": "review",
                 "xmu-glm": "check", "xmu-deepseek": "extract", "xmu-kimi-flash": "organize"}
        self.assertEqual(set(tasks), set(oc.MODELS))
        for provider, task in tasks.items():
            for _ in range(2):
                self.assertEqual(self.invoke(provider, task, apply=False),
                                 dict(status="preview", provider=provider, model=oc.MODELS[provider]))
        self.assertFalse(list(self.folder.iterdir()))
        for mock in self.key, self.guard.credential, self.scnet, self.xmu, self.gpt:
            mock.assert_not_called()

    def test_scopes_and_materials(self):
        for p, task in (("scnet-max", "structure"), ("openai-astra", "check"), ("xmu-m4", "review")):
            for raw in (b"secret: fake-secret", b"/data/private/a", b"", b"\0", b"\xff"):
                self.assertEqual(self.invoke(p, task, raw)["status"], "blocked")
            with patch.dict(os.environ, RESEARCH_WORKER="1"):
                self.assertEqual(self.invoke(p, task)["code"], "nested_delegation")
            self.pref.return_value = ({}, {p})
            self.assertEqual(self.invoke(p, task)["code"], "provider_disabled")
            self.pref.return_value = ({}, set())
        self.assertFalse(list(self.folder.iterdir()))
        self.key.assert_not_called()
        self.guard.credential.assert_not_called()
        self.xmu.assert_not_called()

    def test_budgets_and_roles(self):
        for p, task, cap in (("openai-astra", "extract", None), ("openai-terra", "extract", 255),
                             ("scnet-max", "review", None), ("scnet-glm-flash", "classify", 256),
                             ("xmu-glm", "check", 32769), ("xmu-m4", "execute", True),
                             ("xmu", "review", None), ("xmu-deepseek", "code-review", None),
                             ("xmu-kimi-flash", "theory", None), ("unlisted", "review", None)):
            with self.subTest(provider=p, task=task):
                self.assertEqual(self.invoke(p, task, max_output=cap)["status"], "blocked")
        self.assertFalse(list(self.folder.iterdir()))

    def test_gpt_original_and_dated_model(self):
        self.bind()
        result = self.invoke("openai-astra", "check", max_output=512)
        self.assertEqual(result, dict(provider="openai-astra", model="gpt-6.3-astra-2026-12-31",
                                      response_id="resp_example", status="success", finish_reason="completed", text="37"))
        self.gpt.assert_called_once_with(dict(model="gpt-6.3-astra", input=BRIEF.decode(), store=False,
                                               max_output_tokens=512, reasoning=dict(effort="high")))
        self.assertTrue((self.folder / "receipt.json.started").exists())

    def test_gpt_unbound(self):
        self.assertEqual(self.invoke("openai-astra", "check")["code"], "grant_not_bound")
        self.gpt.assert_not_called()

    def test_gpt_paused(self):
        self.bind()
        self.policy.with_suffix(".paused").touch()
        self.assertEqual(self.invoke("openai-astra", "check")["code"], "grant_paused")
        self.gpt.assert_not_called()

    def test_gpt_incomplete(self):
        self.bind()
        self.gpt.return_value["status"] = "incomplete"
        report = self.invoke("openai-astra", "check")
        self.assertEqual(report["status"], "stopped_do_not_resend")
        self.assertNotIn("text", report)
        self.assertEqual(report["code"], "incomplete_response")
        self.gpt.assert_called_once()

    def test_scnet_canonical_body_and_settlement(self):
        result = self.invoke("scnet-max", "structure")
        self.assertEqual(result, dict(provider="scnet-max", model="SCNet-Max", status="success",
                                      finish_reason="stop", reservation_id=TICKET, text="37"))
        expected, _ = oc.sc.prepare("SCNet-Max", False, "structure", raw=BRIEF)
        self.assertEqual(self.scnet.call_args.args[1], expected)
        self.assertEqual(self.guard.reserve.call_args.kwargs["body"], expected)
        self.guard.complete.assert_called_once_with("SCNet-Max", "fake-secret", False, 7, TICKET)

    def test_scnet_reserve_block(self):
        self.guard.reserve.side_effect = oc.GuardError("grant_near_expiry")
        report = self.invoke("scnet-max", "test")
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["delivery"], "not_sent")
        self.assertEqual(report["code"], "grant_near_expiry")
        self.scnet.assert_not_called()

    def test_scnet_failed_hold_and_no_retry(self):
        self.scnet.side_effect = TimeoutError("private error")
        result = self.invoke("scnet-max", "test")
        self.assertEqual(result["status"], "stopped_do_not_resend")
        self.assertEqual(result["hold"], "frozen")
        self.assertEqual(result["reservation_id"], TICKET)
        self.assertEqual(result["code"], "timeout")
        self.assertEqual(self.invoke("scnet-max", "test")["code"], "output_claimed")
        self.scnet.assert_called_once()
        self.guard.mark_stopped.assert_called_once()
        self.guard.complete.assert_not_called()

    def test_xmu_exact_prompt_and_no_fallback(self):
        report = self.invoke("xmu-m4", "check", max_output=512)
        self.assertEqual(report, dict(provider="xmu-m4", model="mm-m4", text="37",
                                      finish_reason="stop", status="success"))
        payload = self.xmu.call_args.args[3]
        self.assertEqual(payload["messages"], [dict(role="user", content=BRIEF.decode())])
        self.assertEqual(payload["max_tokens"], 512)
        self.assertEqual(self.invoke("xmu-glm", "check")["code"], "output_claimed")
        self.xmu.assert_called_once()

    def test_xmu_mismatch(self):
        self.xmu.return_value = chat("substituted-model")
        result = self.invoke("xmu-m4", "check")
        self.assertEqual(result["status"], "stopped_do_not_resend")
        self.assertNotIn("text", result)
        self.xmu.assert_called_once()

    def test_xmu_truncated(self):
        self.xmu.return_value = chat("mm-m4", "length", "private error")
        result = self.invoke("xmu-m4", "check")
        self.assertEqual(result["status"], "stopped_do_not_resend")
        self.assertEqual(result["truncation"], "output_limit")
        self.assertNotIn("text", result)
        self.xmu.assert_called_once()


if __name__ == "__main__":
    unittest.main()
