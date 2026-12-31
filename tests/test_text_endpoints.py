"""Offline tests for the fixed text providers. All transports and credentials are fake."""

import importlib.util
import json
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


SCRIPT = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts/text_endpoints.py"
spec = importlib.util.spec_from_file_location("text_endpoints", SCRIPT)
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

LOCAL = "qwen3.5:9b-q4_K_M"
CAMPUS = "glm-5.3-flash-local"
PROMPT = "只摘录数字「１２３」。\n保留中文。"
TOKEN = "fixture-secret"
TAG = {"name": LOCAL, "model": LOCAL, "details": {"format": "gguf"}}
CHAT = {"model": LOCAL, "message": {"content": "１２３"}, "done": True, "done_reason": "stop"}
CHOICE = {"message": {"content": "中文回复"}, "finish_reason": "stop"}
XMU = {
    "xmu": CAMPUS,
    "xmu-m4": "mm-m4",
    "xmu-glm": "glm-5.4",
    "xmu-deepseek": "deepseek-v4.1-flash",
    "xmu-kimi-flash": "kimi-k3.2-flash",
}


def response(data, status=200):
    mock = MagicMock(status=status, length=0)
    mock.__enter__.return_value = mock
    mock.read1.side_effect = [json.dumps(data, ensure_ascii=False).encode(), b""]
    return mock


class TextEndpointTests(unittest.TestCase):
    def setUp(self):
        self.env = {"XMU_TOKEN_API_KEY": TOKEN, "HTTP_PROXY": "http://ignored.invalid"}
        platform = SimpleNamespace(name="nt", environ=self.env, F_OK=os.F_OK)
        self.enterContext(patch.object(api, "os", platform))
        self.which = self.enterContext(patch.object(api.shutil, "which",
                                                  return_value=str(Path.cwd().parent / "pwsh.exe")))
        self.run = self.enterContext(patch.object(api.subprocess, "run"))
        self.http = self.enterContext(patch.object(api.http.client, "HTTPConnection"))
        self.https = self.enterContext(patch.object(api.http.client, "HTTPSConnection"))

    def failure(self, code, provider="xmu", model=CAMPUS, prompt=PROMPT, timeout=30):
        with self.assertRaises(RuntimeError) as error:
            api.request_text(provider, model, prompt, timeout)
        self.assertEqual(error.exception.args, (code,))
        self.assertIsNone(error.exception.__context__)

    def test_fixed_pairs_only(self):
        for pair in (("ollama", CAMPUS), ("xmu", LOCAL), ("other", LOCAL), ("ollama", LOCAL + ":cloud")):
            self.failure("invalid", *pair)
        self.failure("invalid", timeout=0)
        self.failure("invalid", prompt="  ")
        self.http.assert_not_called()
        self.https.assert_not_called()
        self.run.assert_not_called()

    def test_personal_deepseek_has_separate_host_key_and_output_limit(self):
        personal = "test-personal"
        self.env["DEEPSEEK_API_KEY"] = personal
        conn = self.https.return_value
        conn.getresponse.return_value = response({"model": api.DEEPSEEK_MODEL, "choices": [CHOICE]})
        result = api.request_text("deepseek-pro", api.DEEPSEEK_MODEL, PROMPT, 30, max_tokens=8192)
        self.assertEqual(result["text"], "中文回复")
        self.run.assert_not_called()
        self.assertEqual(self.https.call_args.args, ("api.deepseek.com",))
        conn.request.assert_called_once()
        self.assertEqual(conn.request.call_args.args, ("POST", "/chat/completions"))
        opts = conn.request.call_args.kwargs
        self.assertEqual(opts["headers"]["Authorization"], "Bearer " + personal)
        self.assertEqual(json.loads(opts["body"])["max_tokens"], 2048)
        self.failure("invalid", "deepseek-pro", CAMPUS)
        self.failure("invalid", "xmu", api.DEEPSEEK_MODEL)
        for body, status, code in (({"choices": [CHOICE]}, 200, "invalid"),
                                   ({"model": "other", "choices": [CHOICE]}, 200, "invalid"),
                                   ({}, 402, "quota"), ({}, 429, "rate_limited"), ({}, 401, "auth")):
            conn.getresponse.return_value = response(body, status)
            self.failure(code, "deepseek-pro", api.DEEPSEEK_MODEL)

    def test_personal_key_missing_never_reuses_campus_key(self):
        self.run.return_value = SimpleNamespace(returncode=1, stdout=b"")
        self.failure("auth", "deepseek-pro", api.DEEPSEEK_MODEL)
        command = self.run.call_args.args[0][-1]
        self.assertIn("deepseek.credential.xml", command)
        self.assertNotIn("xmu-token", command)
        self.https.assert_not_called()

    def test_local_checks_tags_before_sending_content(self):
        conn = self.http.return_value
        conn.getresponse.side_effect = [
            response({"models": [{"name": "other:cloud"}, TAG]}),
            response(dict(CHAT, prompt_eval_count=12, eval_count=3)),
        ]
        result = api.request_text("ollama", LOCAL, PROMPT, 30)
        self.assertEqual(result, {"text": "１２３", "input_tokens": 12, "output_tokens": 3})
        for call in self.http.call_args_list:
            self.assertEqual(call.args, ("127.0.0.1", 11434))
            self.assertTrue(0 < call.kwargs["timeout"] <= 30)
        tags, chat = conn.request.call_args_list
        self.assertEqual(tags.args, ("GET", "/api/tags"))
        self.assertIsNone(tags.kwargs["body"])
        self.assertEqual(chat.args, ("POST", "/api/chat"))
        self.assertNotIn("Authorization", chat.kwargs["headers"])
        self.assertEqual(json.loads(chat.kwargs["body"]), {
            "model": LOCAL, "messages": [{"role": "user", "content": PROMPT}],
            "stream": False, "think": False,
        })
        self.https.assert_not_called()
        self.run.assert_not_called()

    def test_missing_cloud_remote_or_ambiguous_tag_never_gets_prompt(self):
        conn = self.http.return_value
        for models in ([], [TAG, TAG], [{"name": LOCAL}], [dict(TAG, model="other:cloud")],
                       [dict(TAG, remote_model="alias")], [dict(TAG, remote_host="https://remote.invalid")],
                       [dict(TAG, details={"format": "gguf", "cloud": True})], [dict(TAG, type="remote")]):
            with self.subTest(models=models):
                conn.reset_mock()
                conn.getresponse.return_value = response({"models": models})
                self.failure("unavailable", "ollama", LOCAL)
                conn.request.assert_called_once()
                self.assertIsNone(conn.request.call_args.kwargs["body"])

    def test_tag_lookup_spends_the_same_timeout_as_chat(self):
        conn = self.http.return_value
        conn.getresponse.return_value = response({"models": [TAG]})
        with patch.object(api.time, "monotonic", side_effect=[0, 1, 2, 3, 31]):
            self.failure("timeout", "ollama", LOCAL)
        conn.request.assert_called_once()
        self.assertIsNone(conn.request.call_args.kwargs["body"])

    def test_local_partial_or_remote_reply(self):
        for extra, code in (({"done": False}, "truncated"), ({"done_reason": "length"}, "truncated"),
                            ({"remote_model": "alias"}, "invalid"), ({"model": "alias"}, "invalid")):
            self.http.return_value.getresponse.side_effect = [
                response({"models": [TAG]}), response(dict(CHAT, **extra)),
            ]
            self.failure(code, "ollama", LOCAL)

    def test_local_chat_must_confirm_model_independently_of_tags(self):
        conn = self.http.return_value
        tag = {"name": LOCAL, "details": TAG["details"]}
        conn.getresponse.side_effect = [response({"models": [tag]}), response(CHAT)]
        self.assertEqual(api.request_text("ollama", LOCAL, PROMPT, 30)["text"], "１２３")
        missing = {key: value for key, value in CHAT.items() if key != "model"}
        for body in (missing, dict(missing, name=LOCAL), dict(CHAT, model=None)):
            with self.subTest(body=body):
                conn.getresponse.side_effect = [response({"models": [TAG]}), response(body)]
                self.failure("invalid", "ollama", LOCAL)

    def test_campus_request(self):
        conn = self.https.return_value
        conn.getresponse.return_value = response({
            "model": CAMPUS, "choices": [CHOICE], "usage": {"prompt_tokens": 0, "completion_tokens": 7},
        })
        result = api.request_text("xmu", CAMPUS, PROMPT, 30)
        self.assertEqual(result, {"text": "中文回复", "input_tokens": 0, "output_tokens": 7})
        self.assertEqual(self.https.call_args.args, ("token.xmu.edu.cn",))
        self.assertTrue(0 < self.https.call_args.kwargs["timeout"] <= 30)
        call = conn.request.call_args
        self.assertEqual(call.args, ("POST", "/v1/chat/completions"))
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer " + TOKEN)
        self.assertEqual(json.loads(call.kwargs["body"]), {
            "model": CAMPUS, "messages": [{"role": "user", "content": PROMPT}], "stream": False,
        })
        self.run.assert_not_called()
        self.http.assert_not_called()

    def test_campus_models_match_exact_id_and_owner_only(self):
        conn = self.https.return_value
        rows = [
            {"id": CAMPUS, "owned_by": "GLM"}, {"id": "mm-m4", "owned_by": "minimax"},
            {"id": "glm-5.4", "owned_by": "GLM"}, {"id": "deepseek-v4.1-flash", "owned_by": "DeepSeek"},
            {"id": "kimi-k3.2-flash", "owned_by": "Kimi"},
        ]
        conn.getresponse.return_value = response({"data": rows + [{"id": "new", "owned_by": "GLM"}]})
        self.assertEqual(api.read_xmu_models(), set(XMU.values()))
        self.assertEqual(self.https.call_args.args, ("token.xmu.edu.cn",))
        self.assertTrue(0 < self.https.call_args.kwargs["timeout"] <= 15)
        call = conn.request.call_args
        self.assertEqual(call.args, ("GET", "/v1/models"))
        self.assertIsNone(call.kwargs["body"])
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer " + TOKEN)
        conn.getresponse.return_value = response({"data": [
            dict(rows[0], owned_by="glm"), dict(rows[1], owned_by="MiniMax"),
            dict(rows[2], id="GLM-5.4"), {"id": "deepseek-v4.1-flash"}, None,
            dict(rows[4], owned_by="kimi"), dict(rows[4], id="kimi-k3.2"), {"id": "kimi-k3.2-flash"},
        ]})
        self.assertEqual(api.read_xmu_models(), set())

    def test_campus_discovery_redacts_errors(self):
        conn = self.https.return_value
        for reply, code in ((response({"data": TOKEN}), "invalid"), (response({}, 401), "auth"),
                            (response({"error": {"code": "insufficient_balance"}}, 403), "quota"),
                            (TimeoutError(TOKEN), "timeout")):
            conn.getresponse.side_effect = [reply]
            with self.assertRaises(RuntimeError) as error:
                api.read_xmu_models()
            self.assertEqual(error.exception.args, (code,))
            self.assertIsNone(error.exception.__context__)

    def test_fixed_campus_models_and_output_cap(self):
        self.assertEqual(api.XMU_MODELS, XMU)
        conn = self.https.return_value
        for provider, model in XMU.items():
            conn.getresponse.return_value = response({"model": model, "choices": [CHOICE]})
            result = api.request_text(provider, model, PROMPT, 30, max_tokens=512)
            self.assertEqual(result["text"], "中文回复")
            self.assertEqual(self.https.call_args.args, ("token.xmu.edu.cn",))
            call = conn.request.call_args
            self.assertEqual(call.args, ("POST", "/v1/chat/completions"))
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer " + TOKEN)
            self.assertEqual(json.loads(call.kwargs["body"]), {
                "model": model, "max_tokens": 512, "stream": False,
                "messages": [{"role": "user", "content": PROMPT}],
            })
            for other in XMU.values():
                if other != model:
                    self.failure("invalid", provider, other)
        for cap in (0, -1, True, "512", 0.5):
            with self.assertRaisesRegex(RuntimeError, "^invalid$"):
                api.request_text("xmu", CAMPUS, PROMPT, 30, max_tokens=cap)
        self.assertEqual(conn.request.call_count, len(XMU))
        local = self.http.return_value
        local.getresponse.side_effect = [response({"models": [TAG]}), response(CHAT)]
        api.request_text("ollama", LOCAL, PROMPT, 30, max_tokens=512)
        self.assertNotIn("max_tokens", json.loads(local.request.call_args.kwargs["body"]))

    def test_campus_quota_errors_are_explicit_and_never_from_generated_text(self):
        conn = self.https.return_value
        for status, data, code in (
            (403, {"error": {"code": "insufficient_user_quota", "message": TOKEN}}, "quota"),
            (403, {"error": {"message": "当前令牌额度不足，请充值"}}, "quota"),
            (403, {"error": "Forbidden"}, "auth"),
            (200, {"error": {"type": "insufficient_quota"}}, "quota"),
            (200, {"error": {"code": 429}}, "rate_limited"),
            (200, {"code": "quota_exceeded"}, "quota"),
            (200, {"error": {"code": "rate_limit_exceeded"}}, "rate_limited"),
            (200, {"error": {"message": "unrelated error mentions insufficient_balance"}}, "failed"),
            (500, {"error": {"code": "insufficient_quota"}}, "failed"),
        ):
            conn.reset_mock()
            conn.getresponse.return_value = response(data, status)
            self.failure(code, "xmu-m4", "mm-m4")
            conn.request.assert_called_once()
        content = '余额不足 {"error":{"code":"insufficient_quota"}}'
        choice = dict(CHOICE, message={"content": content})
        conn.getresponse.return_value = response({"model": CAMPUS, "choices": [choice]})
        self.assertEqual(api.request_text("xmu", CAMPUS, PROMPT, 30)["text"], content)

    def test_distinguishes_exhausted_pool_throttling_and_model_rejection(self):
        conn = self.https.return_value
        for status, error, expected in (
            (429, {"code": "insufficient_quota"}, "quota"),
            (429, {"code": 429, "type": "insufficient_quota"}, "quota"),
            (429, {"code": "rate_limit_exceeded"}, "rate_limited"),
            (429, {"code": "rate_limit_exceeded", "message": "当前用户额度不足"}, "rate_limited"),
            (429, {"message": "当前用户额度不足"}, "quota"),
            (429, {"code": 429, "message": "当前账户额度已用尽"}, "quota"),
            (429, {"message": "insufficient account quota"}, "quota"),
            (429, {"message": "insufficient quota"}, "rate_limited"),
            (429, {}, "rate_limited"),
            (403, {"code": "model_not_allowed"}, "unavailable"),
            (404, {"code": "model_not_found"}, "unavailable"),
            (503, {"type": "no_provider"}, "unavailable"),
            (503, {"message": "no_provider"}, "failed"),
            (503, {"code": "rate_limit_exceeded"}, "failed"),
            (403, {"code": "ip_not_allowed"}, "auth"),
            (403, {"code": "other"}, "auth"),
            (401, {"code": "model_not_allowed"}, "auth"),
        ):
            with self.subTest(status=status, error=error):
                conn.reset_mock()
                conn.getresponse.return_value = response({"error": dict(error, detail=TOKEN + PROMPT)}, status)
                self.failure(expected)
                conn.request.assert_called_once()

    def test_contradictory_replies_never_cause_redelivery(self):
        conn = self.https.return_value
        for status in (200, 400, 403, 429):
            for code, expected in (("request_timeout", "timeout"), ("invalid_api_key", "auth"), (500, "failed")):
                conn.getresponse.return_value = response({"error": {"code": code, "type": "insufficient_quota"}}, status)
                self.failure(expected)
        for status, data, expected in (
            (403, {"error": {"code": "unknown", "message": "额度不足"}}, "auth"),
            (200, {"model": CAMPUS, "choices": [], "code": "quota_exceeded"}, "invalid"),
            (200, {"model": CAMPUS, "choices": [CHOICE], "error": {"code": 429}}, "failed"),
            (429, {"model": CAMPUS, "choices": [CHOICE]}, "failed"),
        ):
            conn.getresponse.return_value = response(data, status)
            self.failure(expected)

    def test_error_bodies_are_bounded_and_partial_codes_are_not_trusted(self):
        conn = self.https.return_value
        for status, expected in ((403, "auth"), (429, "rate_limited"), (503, "failed")):
            reply = conn.getresponse.return_value = response({}, status)
            reply.length = api._MAX_ERROR_BYTES + 1
            self.failure(expected)
            reply.read1.assert_not_called()
            reply.length = None
            reply.read1.side_effect = [b"{" * (api._MAX_ERROR_BYTES + 1)]
            self.failure(expected)
            reply.read1.assert_called_once_with(api._MAX_ERROR_BYTES + 1)
            reply.read1.side_effect = [b'{"error":{"code":"no_provider"', b""]
            self.failure(expected)

    def test_never_returns_reasoning_fields_or_raw_thoughts(self):
        conn = self.https.return_value
        for content in ("正文", " <think>\n私有\n</think>\n正文", "<THINKING>私有</THINKING>正文"):
            message = {"content": content, "reasoning_content": "私有", "thinking": "私有"}
            conn.getresponse.return_value = response({
                "model": XMU["xmu-deepseek"], "choices": [dict(CHOICE, message=message)],
            })
            result = api.request_text("xmu-deepseek", XMU["xmu-deepseek"], PROMPT, 30)
            self.assertEqual(result, {"text": "正文", "input_tokens": None, "output_tokens": None})
        for content in ("<think>私有", "私有</think>正文", "<think>私有</think>", "<|channel|>analysis 私有"):
            choice = dict(CHOICE, message={"content": content})
            conn.getresponse.return_value = response({"model": CAMPUS, "choices": [choice]})
            self.failure("invalid")

    def test_dpapi_fallback_is_private_and_optional_usage(self):
        self.env.clear()
        self.run.return_value = SimpleNamespace(returncode=0, stdout=TOKEN.encode())
        self.https.return_value.getresponse.return_value = response({"model": CAMPUS, "choices": [CHOICE]})
        result = api.request_text("xmu", CAMPUS, PROMPT, 30)
        self.assertEqual(result, {"text": "中文回复", "input_tokens": None, "output_tokens": None})
        argv = self.run.call_args.args[0]
        self.assertIn("xmu-token.credential.xml", argv[-1])
        self.assertNotIn(TOKEN, " ".join(argv))
        self.assertNotIn(PROMPT, " ".join(argv))
        self.assertEqual(self.run.call_args.kwargs["stdout"], api.subprocess.PIPE)
        self.assertEqual(self.run.call_args.kwargs["stderr"], api.subprocess.DEVNULL)
        self.run.return_value = SimpleNamespace(returncode=1)
        self.failure("auth")
        self.https.assert_called_once()

    def test_rejects_malformed_token_before_connecting(self):
        self.env["XMU_TOKEN_API_KEY"] = TOKEN + "\r\nInjected: value"
        self.failure("auth")
        self.run.assert_not_called()
        self.https.assert_not_called()

    def test_rejects_untrusted_powershell_location(self):
        self.env.clear()
        for path in ("pwsh.exe", str(Path.cwd() / "pwsh.exe"), str(Path.cwd() / "bin" / "pwsh.exe"),
                     str(Path.cwd().parent / Path.cwd().name / ".venv" / "Scripts" / "pwsh.exe")):
            self.which.return_value = path
            self.failure("unavailable")
        self.run.assert_not_called()
        self.https.assert_not_called()

    def test_no_redirect_or_error_body_disclosure(self):
        conn = self.https.return_value
        for status, code in ((307, "failed"), (401, "auth"), (402, "quota"),
                             (404, "unavailable"), (500, "failed"), (504, "timeout")):
            conn.reset_mock()
            reply = response({"error": TOKEN + PROMPT}, status)
            conn.getresponse.return_value = reply
            self.failure(code)
            conn.request.assert_called_once()
            reply.read1.assert_not_called()

    def test_transport_failure_is_retryable_only_before_post(self):
        conn = self.https.return_value
        conn.connect.side_effect = ConnectionRefusedError(TOKEN)
        self.failure("unavailable")
        conn.request.assert_not_called()
        conn.connect.side_effect = None
        conn.request.side_effect = BrokenPipeError(PROMPT)
        self.failure("failed")
        conn.request.side_effect = None
        conn.getresponse.side_effect = api.http.client.RemoteDisconnected(TOKEN + PROMPT)
        self.failure("failed")
        conn.getresponse.side_effect = None
        conn.getresponse.return_value = response({})
        conn.getresponse.return_value.read1.side_effect = [b"{", api.http.client.IncompleteRead(b"x")]
        self.failure("failed")
        self.http.return_value.getresponse.return_value = response({}, 503)
        self.failure("unavailable", "ollama", LOCAL)

    def test_chunk_limits_and_partial_body(self):
        conn = self.https.return_value
        reply = conn.getresponse.return_value = response({})
        reply.read1.side_effect = [b"123", b"456", b""]
        with patch.object(api, "_MAX_RESPONSE_BYTES", 5):
            self.failure("truncated")
        self.assertEqual(reply.read1.call_count, 2)
        reply.read1.side_effect = [b"123", b"456", b""]
        with patch.object(api.time, "monotonic", side_effect=[0, 1, 2, 3, 4, 31]):
            self.failure("timeout")
        self.assertEqual(reply.read1.call_count, 4)
        conn.getresponse.return_value = response({"model": CAMPUS, "choices": [CHOICE]})
        conn.getresponse.return_value.length = 1
        self.failure("truncated")

    def test_campus_json_requires_exact_reported_model(self):
        conn = self.https.return_value
        for provider, model in XMU.items():
            claim = dict(CHOICE, message={"content": model})
            for fields in ({}, {"model": None}, {"model": ""}, {"model": model.upper()}, {"model": TOKEN}):
                with self.subTest(provider=provider, fields=fields):
                    conn.getresponse.return_value = response({"choices": [claim], **fields})
                    self.failure("invalid", provider, model)

    def test_rejects_campus_tool_calls(self):
        conn = self.https.return_value
        for extra in ({"tool_calls": [{"id": "call"}]}, {"function_call": {"name": "run"}}):
            choice = dict(CHOICE, message=dict(CHOICE["message"], **extra))
            conn.getresponse.return_value = response({"model": CAMPUS, "choices": [choice]})
            self.failure("invalid")

    def test_long_budget_wire_and_redacted_length_evidence(self):
        conn = self.https.return_value
        for count, saved in ((32768, 32768), (-1, None), (True, None), (TOKEN, None)):
            choice = dict(CHOICE, finish_reason="length", message={"content": PROMPT})
            conn.getresponse.return_value = response({
                "model": "glm-5.4", "choices": [choice], "usage": {"completion_tokens": count},
            })
            with self.assertRaises(api.TruncatedReply) as failure:
                api.request_text("xmu-glm", "glm-5.4", PROMPT, 600, max_tokens=32768)
            self.assertEqual(json.loads(conn.request.call_args.kwargs["body"])["max_tokens"], 32768)
            self.assertEqual(vars(failure.exception), {"kind": "output_limit", "output_tokens": saved})
            self.assertIsNone(failure.exception.__context__)

    def stream(self, *chunks, done=True, provider="xmu-glm"):
        frames = [": keepalive"] + ["data: " + json.dumps(c, ensure_ascii=False) for c in chunks]
        if done:
            frames.append("data: [DONE]")
        raw = ("\r\n\r\n".join(frames) + "\r\n\r\n").encode()
        split = raw.find("长".encode()) + 1 if "长".encode() in raw else 21
        conn = self.https.return_value
        reply = conn.getresponse.return_value = response({})
        reply.read1.side_effect = [raw[:split], raw[split:], b""]
        return api.request_text(provider, (XMU | api.XMU_OC_MODELS)[provider], PROMPT, 600, max_tokens=32768)

    def test_opencode_campus_model_and_stream_identity(self):
        expected = {
            "xmu-kimi-pro": ("kimi-k3.1-pro", "Kimi"),
            "xmu-doubao-pro": ("doubao-seed-2-1-pro", "Doubao"),
            "xmu-doubao-turbo": ("doubao-seed-2-1-turbo", "Doubao"),
            "xmu-qwen-max": ("qwen3.8-max", "Qwen"),
            "xmu-glm53": ("glm-5.3", "GLM"),
        }
        self.assertEqual(api.XMU_MODELS, XMU)
        self.assertEqual(api.XMU_OC_MODELS, {p: m for p, (m, _) in expected.items()})
        for provider, (model, owner) in expected.items():
            with self.subTest(provider=provider):
                self.assertEqual(api.XMU_OC_FAMILIES[provider], owner.casefold())
                frames = [{"model": model, "choices": [{"delta": {"content": "长回答"}}]},
                          {"choices": [{"delta": {}, "finish_reason": "stop"}]}]
                self.assertEqual(self.stream(*frames, provider=provider)["text"], "长回答")
                frames[1]["model"] = "glm-5.4"
                with self.assertRaises(RuntimeError):
                    self.stream(*frames, provider=provider)

    def test_stream_accepts_id_on_generation_or_control_frames(self):
        provider = "xmu-kimi-flash"
        frames = [
            {"choices": [{"delta": {"role": "assistant"}}]},
            {"choices": [{"delta": {"content": "长回答"}}]},
            {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        ]
        for index in range(len(frames)):
            with self.subTest(index=index):
                chunks = frames.copy()
                chunks[index] = dict(chunks[index], model=XMU[provider])
                self.assertEqual(self.stream(*chunks, provider=provider)["text"], "长回答")

    def test_stream_rejects_missing_id_metadata_only_or_any_conflict(self):
        valid = "glm-5.4"
        part = {"choices": [{"delta": {"content": valid}}]}
        end = {"choices": [{"delta": {}, "finish_reason": "stop"}]}
        usage = {"choices": [], "usage": {"completion_tokens": 3}}
        empty = {"model": valid, "choices": [{"delta": {}}]}
        for frames in (
            [part, end],
            [part, end, dict(usage, model=valid)],
            [empty, part, end],
            [dict(part, model=TOKEN), dict(end, model=valid)],
            [dict(part, model=valid), dict(end, model=None)],
            [dict(part, model=valid), end, dict(usage, model=TOKEN)],
        ):
            with self.subTest(frames=frames), self.assertRaisesRegex(RuntimeError, "^invalid$") as error:
                self.stream(*frames)
            self.assertIsNone(error.exception.__context__)

    def test_stream_pre_generation_errors_remain_explicit_without_model(self):
        for code, expected in (("insufficient_quota", "quota"), (429, "rate_limited")):
            with self.subTest(code=code), self.assertRaises(RuntimeError) as error:
                self.stream({"error": {"code": code}})
            self.assertEqual(error.exception.args, (expected,))

    def test_stream_chunks_and_reasoning_do_not_leak(self):
        result = self.stream(
            {"choices": [{"delta": {"role": "assistant", "reasoning_content": TOKEN}}]},
            {"model": "glm-5.4", "choices": [{"index": 0, "delta": {"content": "长"}}]},
            {"choices": [{"delta": {"content": "回答"}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 5000}})
        self.assertEqual(result, {"text": "长回答", "input_tokens": 7, "output_tokens": 5000})
        request = json.loads(self.https.return_value.request.call_args.kwargs["body"])
        self.assertTrue(request["stream"])
        self.assertTrue(request["stream_options"]["include_usage"])
        self.assertEqual(request["max_tokens"], 32768)

    def test_partial_streams_never_trigger_resend_or_success(self):
        part = {"model": "glm-5.4", "choices": [{"delta": {"content": "长" + TOKEN}}]}
        end = {"choices": [{"delta": {}, "finish_reason": "stop"}]}
        for chunks, done, status in (
            ([part], True, "truncated"),
            ([part, end], False, "truncated"),
            ([part, end, end], True, "invalid"),
            ([part, {"error": {"code": "insufficient_quota"}}], True, "failed"),
            ([part, dict(end, model="different")], True, "invalid"),
            ([part, {"choices": [{"delta": {"tool_calls": [1]}}]}, end], True, "invalid"),
            ([part, {"choices": [{"delta": {}, "finish_reason": "length"}]}], True, "truncated"),
        ):
            with self.subTest(status=status, done=done), self.assertRaises(RuntimeError) as error:
                self.stream(*chunks, done=done)
            self.assertEqual(error.exception.args, (status,))
            self.assertNotIn(TOKEN, str(vars(error.exception)))
            self.assertIsNone(error.exception.__context__)
        self.assertEqual(self.https.return_value.request.call_count, 7)

    def test_stream_overhead_has_separate_budget_from_visible_text(self):
        end = {"model": "glm-5.4", "choices": [{"delta": {"content": "长"}, "finish_reason": "stop"}]}
        with patch.object(api, "_MAX_RESPONSE_BYTES", 3):
            self.assertEqual(self.stream(end)["text"], "长")
        with patch.object(api, "_MAX_RESPONSE_BYTES", 2), self.assertRaises(api.TruncatedReply) as error:
            self.stream(end)
        self.assertEqual(error.exception.kind, "response_size")

    def test_transport_truncation_is_not_a_token_limit(self):
        conn = self.https.return_value
        for length, kind in ((1, "short_read"), (api._MAX_STREAM_BYTES + 1, "response_size")):
            conn.getresponse.return_value = response({"model": "mm-m4", "choices": [CHOICE]})
            conn.getresponse.return_value.length = length
            with self.assertRaises(api.TruncatedReply) as failure:
                api.request_text("xmu-m4", "mm-m4", PROMPT, 600, max_tokens=32768)
            self.assertEqual(failure.exception.kind, kind)

    def test_malformed_and_truncated_replies(self):
        conn = self.https.return_value
        for choice, code in ((dict(CHOICE, finish_reason="length"), "truncated"),
                             (dict(CHOICE, message={"content": " "}), "invalid"), ({}, "invalid")):
            conn.getresponse.return_value = response({"model": CAMPUS, "choices": [choice]})
            self.failure(code)
        conn.getresponse.return_value.read1.side_effect = [(TOKEN + PROMPT).encode(), b""]
        self.failure("invalid")
        conn.getresponse.side_effect = TimeoutError(TOKEN + PROMPT)
        self.failure("timeout")
        conn.getresponse.side_effect = OSError(TOKEN + PROMPT)
        self.failure("failed")


if __name__ == "__main__":
    unittest.main()
