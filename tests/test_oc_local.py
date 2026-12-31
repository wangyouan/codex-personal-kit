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
        self.preferences = self.enterContext(patch.object(oc.delegate, "_preferences", return_value=({}, set())))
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

    def test_grant_selector_resolves_all_tasks_offline(self):
        with patch.object(oc.gpt, "credential") as key, patch.object(oc.gpt, "policy_path") as policy:
            for name, model, tasks in (
                ("openai-astra", "gpt-6.3-astra", ("theory", "review", "check", "code-review", "code")),
                ("openai-terra", "gpt-6.1-terra", ("extract", "classify", "organize", "evidence")),
            ):
                for task in tasks:
                    with self.subTest(task=task):
                        result = self.run_job("--grant-only", provider="openai-auto", task=task)
                        self.assertEqual(result, self.run_job("--grant-only", provider=name, task=task))
                        self.assertEqual((result["status"], result["provider"], result["model"],
                                          result["platform"], result["family"]),
                                         ("preview", name, model, "openai", "gpt"))
            key.assert_not_called()
            policy.assert_not_called()
        self.assertNotIn("openai-auto", oc.delegate.MODELS)
        self.assertNotIn("openai-auto", oc.delegate.PRIOR_ONLY)
        self.launch.assert_not_called()
        self.assertFalse(self.job.exists())

    def test_grant_selector_enforces_exclusions_and_consent(self):
        flags = ("--grant-only", "--apply", "--cleared-public")
        for task, provider in (("review", "openai-astra"), ("evidence", "openai-terra")):
            opts = dict(provider="openai-auto", task=task)
            for prior in ("codex", "openai-astra", "openai-terra", "xmu-m4,codex"):
                result = self.run_job(*flags, "--independent-of", prior, **opts)
                self.assertEqual(result["code"], "not_independent")
            self.assertEqual(self.run_job(*flags[1:], **opts)["code"], "grant_only_required")
            self.assertEqual(self.run_job(*flags[:-1], **opts)["code"], "clearance_required")
            self.assertEqual(self.run_job(*flags, "--scnet-free-only", **opts)["status"], "blocked")
            self.preferences.return_value = ({}, {provider})
            self.assertEqual(self.run_job(*flags, **opts)["code"], "provider_disabled")
            self.preferences.return_value = ({}, set())
        self.assertEqual(self.run_job(*flags, provider="openai-auto", task="writing")["code"],
                         "model_task_mismatch")
        self.assertEqual(self.run_job(*flags, provider="xmu-m4")["code"], "grant_provider_mismatch")
        self.brief.write_bytes(b"/data/private/fixture")
        self.assertEqual(self.run_job(*flags, provider="openai-auto")["code"], "input_restricted")
        self.launch.assert_not_called()
        self.assertFalse(self.job.exists())

    def test_grant_selector_records_actual_source_and_never_replays(self):
        policy = self.dir / "profile.json"
        policy.write_bytes(oc.gpt.encode(oc.gpt.policy(oc.gpt.binding_for("fixture-key"))) + b"\n")
        model = "gpt-6.1-terra"
        def run(exe, mid, prompt, invoke, events):
            self.assertEqual(mid, model)
            result = invoke()
            if result["status"] != "success":
                raise oc.GuardError("controller_stop")
            parts = [{"type": "step_start"}, {"type": "text", "part": {"text": result["text"]}},
                     {"type": "step_finish", "part": {"reason": "stop"}}]
            events.write_bytes(b"\n".join(json.dumps(dict(e, sessionID="ses_fixture")).encode() for e in parts))

        self.launch.side_effect = run
        self.enterContext(patch.object(oc.gpt, "policy_path", return_value=policy))
        self.enterContext(patch.object(oc.gpt, "credential", return_value="fixture-key"))
        respond = self.enterContext(patch.object(oc.gpt.Client, "respond"))
        respond.return_value = dict(object="response", model=model, id="resp_example", status="completed",
                                    output=[dict(type="message", role="assistant", status="completed",
                                                 content=[dict(type="output_text", text="37")])])
        def send():
            return self.run_job("--grant-only", "--cleared-public", "--apply", "--independent-of", "xmu-m4",
                                provider="openai-auto", task="evidence")

        self.assertEqual(send()["status"], "success")
        for file in ("started.json", "status.json", "result.json"):
            saved = json.loads((self.job / file).read_bytes())
            self.assertEqual((saved["provider"], saved["model"]), ("openai-terra", model))
        self.assertEqual(send()["status"], "blocked")
        self.job = self.dir / "paused"
        policy.with_suffix(".paused").touch()
        self.assertEqual(send()["code"], "grant_paused")
        respond.assert_called_once()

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

    def test_local_denial_only_before_controller(self):
        msg = "Transport: EACCES: Unable to connect. sentinel"
        raw = json.dumps({"type": "error", "error": {"message": msg}})

        def fail(exe, mid, prompt, invoke, events):
            events.write_text(raw, encoding="utf-8")
            if self.job.name == "after":
                invoke()
            raise oc.GuardError("cli_exit")

        self.launch.side_effect = fail
        with patch.object(oc.oc_sources.endpoints, "request_text", return_value={"text": "37"}) as request:
            result = self.run_job("--apply", "--cleared-public")
            request.assert_not_called()
            self.assertEqual((result["stage"], result["code"], result["cli_code"]),
                             ("local_bridge", "loopback_access_denied", "cli_exit"))
            self.assertEqual((result["status"], result["delivery"], result["provider_finish"]),
                             ("blocked", "not_sent", "unknown"))
            self.assertNotIn("sentinel", json.dumps(result))
            self.assertFalse((self.job / "result.json").exists())
            self.job = self.dir / "after"
            late = self.run_job("--apply", "--cleared-public")
            self.assertEqual((late["status"], late["code"], late["delivery"]),
                             ("stopped_do_not_resend", "cli_exit", "response_received"))
            self.assertEqual(request.call_count, 1)

    def test_do_not_infer_denial_from_ambiguous_cli_output(self):
        path = self.dir / "events"
        self.assertFalse(oc.oc_events.loopback_denied(path))
        msg = "Transport: EACCES: Unable to connect"
        error = json.dumps({"type": "error", "error": {"message": msg}})
        for raw in [msg, error[:-1], error + "\n" + error, error.replace("EACCES", "ECONNREFUSED"),
                    error.replace('"type": "error"', '"type": "text"'), " " * 65536 + error]:
            path.write_bytes(raw.encode())
            self.assertFalse(oc.oc_events.loopback_denied(path))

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
