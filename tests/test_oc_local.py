"""No provider traffic. Loopback gateway, lockout, authorization and final delivery."""
from contextlib import redirect_stdout
import http.client
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"))
try:
    import local_opencode as oc
    import oc_bridge as bridge
finally:
    sys.path.pop(0)


class LocalTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.brief = self.dir / "in.txt"
        self.brief.write_bytes(b"Calculate 10+27")
        self.job = self.dir / "j1"
        self.enterContext(patch.object(oc.delegate, "_preferences", return_value=({}, set())))
        self.enterContext(patch.object(oc, "executable", return_value="offline"))
        self.launch = self.enterContext(patch.object(bridge, "launch"))

    def run_job(self, *args, provider="xmu-m4", task="check"):
        out = StringIO()
        with redirect_stdout(out):
            oc.main(["--input", str(self.brief), "--job-dir", str(self.job),
                     "--provider", provider, "--task", task, *args])
        return json.loads(out.getvalue())

    def test_no_consent_no_process(self):
        self.assertEqual(self.run_job()["status"], "preview")
        for args, opts in [(("--apply",), {}), ((), dict(provider="openai-astra")),
                           ((), dict(provider="scnet-max", task="test")),
                           (("--independent-of", "xmu-glm"), {}),
                           (("--independent-of", "codebuddy"), {}),
                           (("--independent-of", "scnet-max"), {}),
                           (("--ids", "a,a"), {})]:
            self.assertEqual(self.run_job(*args, **opts)["status"], "blocked")
        self.launch.assert_not_called()
        self.assertFalse(self.job.exists())

    def test_pro_and_full_models_are_public_oc_only(self):
        families = {"xmu-kimi-pro": "kimi", "xmu-doubao-pro": "doubao",
                    "xmu-doubao-turbo": "doubao", "xmu-qwen-max": "qwen", "xmu-glm53": "glm"}
        for key, family in families.items():
            result = self.run_job(provider=key)
            self.assertEqual((result["platform"], result["family"]), ("xmu", family))
            self.assertIn(key, oc.delegate.PRIOR_ONLY)
            self.assertNotIn(key, oc.delegate.MODELS)
            self.assertEqual(self.run_job("--independent-of", "xmu-m4", provider=key)["code"],
                             "not_independent")
            with patch.object(oc.delegate, "_preferences", return_value=({}, {key})):
                self.assertEqual(self.run_job(provider=key)["code"], "provider_disabled")
        for p, prior in (("xmu-kimi-pro", "codebuddy-kimi"), ("xmu-glm53", "codebuddy-glm")):
            self.assertEqual(self.run_job("--independent-of", prior, provider=p)["code"], "not_independent")
        self.launch.assert_not_called()

    def simulate(self, terminal=True):
        def run(exe, mid, prompt, invoke, events):
            result = invoke()
            parts = [{"type": "step_start"}, {"type": "text", "part": {"text": result["text"]}}]
            if terminal:
                parts.append({"type": "step_finish", "part": {"reason": "stop"}})
            events.write_bytes(b"\n".join(json.dumps(dict(e, sessionID="ses_1")).encode() for e in parts))
        self.launch.side_effect = run
        with patch.object(oc.oc_sources.endpoints, "request_text", return_value={"text": "37"}) as request:
            result = self.run_job("--apply", "--cleared-public")
            self.assertEqual(request.call_count, 1)
            self.assertEqual(request.call_args.args[2], self.brief.read_text())
            self.assertEqual(self.run_job("--apply", "--cleared-public")["status"], "blocked")
            self.assertEqual(request.call_count, 1)
        return result

    def test_duplicate_job(self):
        self.assertEqual(self.simulate()["status"], "success")
        self.assertEqual(json.loads((self.job / "result.json").read_bytes())["text"], "37")

    def test_unconfirmed_cli_retains_partial(self):
        result = self.simulate(False)
        self.assertEqual(result["code"], "missing_finish")
        self.assertEqual(result["status"], "stopped_do_not_resend")
        self.assertTrue((self.job / "source.partial.json").is_file())
        self.assertFalse((self.job / "result.json").exists())

    def test_no_secret_in_process(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "<token>", "XMU_TOKEN_API_KEY": "<token>",
                                     "OPENCODE_CONFIG": "dummy", "SystemRoot": "C:/Windows"}):
            with bridge.Bridge("test", "question", None) as b:
                env = bridge.environment(self.dir, b)
                self.assertTrue({"OPENAI_API_KEY", "XMU_TOKEN_API_KEY", "OPENCODE_CONFIG"}.isdisjoint(env))
                self.assertNotIn("<token>", env.values())
                self.assertNotIn("dummy", env.values())
                self.assertNotIn(b.token, json.dumps(bridge.config(b.server_port, b.mid)))
                self.assertEqual(b.server_address[0], "127.0.0.1")

    def test_reject_wrong_model_history_and_tools(self):
        req = dict(model="test", stream=True, messages=[dict(role="user", content="question")])
        for update in (dict(model="other"), dict(messages=req["messages"]*2), dict(tools=[{}]),
                       dict(messages=[dict(role="user", content="other")])):
            with self.assertRaises(ValueError):
                bridge.validate(json.dumps(req | update).encode(), "test", "question")

    def test_only_one_authenticated_request(self):
        calls = []
        def invoke():
            calls.append(1)
            return dict(status="success", text="ok")
        with bridge.Bridge("test", "question", invoke) as b:
            t = threading.Thread(target=b.serve_forever, args=(0.02,), daemon=True)
            t.start()
            try:
                req = dict(model="test", stream=True, messages=[dict(role="user",content="question")])
                for auth, status in (("wrong", 403), (b.token, 200), (b.token, 400)):
                    client = http.client.HTTPConnection(*b.server_address, timeout=3)
                    try:
                        client.request("POST", "/v1/chat/completions", json.dumps(req),
                                       {"Authorization": "Bearer " + auth})
                        try:
                            with client.getresponse() as response:
                                self.assertEqual(response.status, status)
                                response.read()
                        except (ConnectionAbortedError, ConnectionResetError):
                            # Windows may reset an early rejection with an unread POST body.
                            if status == 200:
                                raise
                    finally:
                        client.close()
            finally:
                b.shutdown()
                t.join(2)
            self.assertEqual(calls, [1])
            self.assertTrue(b.extra)
