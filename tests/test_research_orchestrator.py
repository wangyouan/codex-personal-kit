"""Offline route, protocol, and disclosure checks. Never launch a CLI or HTTP request."""

from contextlib import redirect_stdout
from io import BytesIO, StringIO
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
    import cli_workers as cli
    import delegate
finally:
    sys.path.pop(0)

ANSWER = {"text": "7", "input_tokens": 42, "output_tokens": 1}
BRIEF = "计算 23−16。\n只用简报。"


def quota():
    groups = [{"buckets": [{"id": f"{pool}-{w}", "window": w, "remaining_fraction": 0.6}
                           for w in ("weekly", "5h")]} for pool in ("3p", "gemini")]
    return {"status": "SUCCESS", "command": {"name": "usage", "data": {"groups": groups}}}


def stream(step, model=None):
    return "\n".join(json.dumps(item) for item in (
        {"event": "init", "init": {"model": model}},
        {"event": "step_update", "step_update": step},
        {"event": "result", "result": {"status": "SUCCESS", "response": "7",
                                      "usage": {"input_tokens": 42, "output_tokens": 1}}},
    ))


class RoutingTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.preferences = Path(tmp) / "research-orchestrator.json"
        self.enterContext(patch.object(delegate, "PREFERENCES", self.preferences))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.run = self.enterContext(patch.object(cli, "_run", return_value=(0, json.dumps(quota()))))
        self.http = self.enterContext(patch.object(delegate, "request_text", return_value=ANSWER))
        self.catalog = self.enterContext(patch.object(delegate, "read_xmu_models",
                                                    return_value=set(delegate.XMU_MODELS.values())))
        self.read_brief = delegate._brief
        self.brief = self.enterContext(patch.object(delegate, "_brief", return_value=BRIEF))

    def invoke(self, *args, ok=True):
        output = StringIO()
        with redirect_stdout(output):
            code = delegate.main(list(args))
        self.assertEqual(code, 0 if ok else 1, output.getvalue())
        return json.loads(output.getvalue())

    def routine(self, *providers):
        path = self.preferences.with_name("research-orchestrator.routine.json")
        path.write_text(json.dumps({"providers": providers}), encoding="utf-8")
        return path

    def test_routine_needs_local_consent_and_preserves_role_order(self):
        self.preferences.write_text(json.dumps({
            "public": {"writing": ["xmu-glm", "codebuddy", "codebuddy-kimi"]},
            "disabled": ["codebuddy"],
        }), encoding="utf-8")
        args = ["--scope", "routine", "--role", "writing"]
        self.assertEqual([r["provider"] for r in self.invoke(*args)["routes"]], ["ollama"])
        self.routine()
        self.assertEqual([r["provider"] for r in self.invoke(*args)["routes"]], ["ollama"])
        self.routine("codebuddy-kimi", "codebuddy", "xmu-glm")
        self.assertEqual([r["provider"] for r in self.invoke(*args)["routes"]], ["xmu-glm", "codebuddy-kimi"])
        for provider, status in (("codebuddy", "provider_disabled"), ("agy-helium", "scope_denied"),
                                 ("xmu-glm,deepseek-pro", "scope_denied")):
            self.assertEqual(self.invoke(*args, "--providers", provider, "--apply", ok=False)["status"], status)
        self.assertEqual(self.invoke(*args, "--apply", ok=False)["status"], "output_required")
        for mode in ([], ["--scope", "local"], ["--scope", "campus"]):
            self.assertEqual(self.invoke(*mode, "--providers", "xmu-glm", "--apply", ok=False)["status"],
                             "scope_denied")
        self.routine("agy-neon")
        self.assertEqual(self.invoke(*args, "--apply", ok=False)["status"], "no_route")
        self.brief.assert_not_called()
        self.http.assert_not_called()
        self.run.assert_not_called()
        self.catalog.assert_not_called()

    def test_bad_routine_file_never_grants_access_or_breaks_local_routes(self):
        path = self.routine()
        for bad in ('{', '[]', '{}', '{"providers":"codebuddy"}', '{"providers":[[]]}',
                    '{"providers":["unknown"]}', '{"providers":["xmu-m4","xmu-m4"]}',
                    '{"providers":["deepseek-pro"]}', '{"providers":["claude-deepseek"]}',
                    '{"providers":["xmu-m4"],"extra":true}'):
            path.write_text(bad, encoding="utf-8")
            self.assertEqual(self.invoke("--scope", "routine", "--apply", ok=False)["status"],
                             "invalid_preferences")
            self.assertEqual(self.invoke()["routes"][0]["provider"], "ollama")
        self.brief.assert_not_called()
        self.http.assert_not_called()
        self.run.assert_not_called()

    def test_routine_fallback_uses_only_consented_providers_and_saves_privately(self):
        self.routine("xmu-glm", "codebuddy-kimi")
        self.brief.return_value = "虚构的未发表基金草稿节选"
        self.http.side_effect = RuntimeError("quota")
        self.run.return_value = 0, json.dumps({"type": "result", "is_error": False, "result": "private answer",
                                               "modelUsage": {"kimi-k3.1-pro": {}}})
        out = self.preferences.parent / "answer.txt"
        result = self.invoke("--scope", "routine", "--role", "writing", "--output", str(out), "--apply")
        self.assertEqual([r["provider"] for r in result["routes"]], ["xmu-glm", "codebuddy-kimi"])
        self.assertIn(self.brief.return_value, self.http.call_args.args[2])
        self.assertNotIn("private answer", str(result))
        self.assertNotIn(self.brief.return_value, str(result))
        self.assertEqual(out.read_text(encoding="utf-8"), "private answer")
        self.run.assert_called_once()
        self.catalog.assert_not_called()

    def test_one_routine_success_never_dispatches_a_second_review(self):
        self.routine("xmu-m4", "xmu-glm", "codebuddy")
        out = self.preferences.parent / "check.txt"
        result = self.invoke("--scope", "routine", "--role", "check", "--output", str(out), "--apply")
        self.assertEqual(result["provider"], "xmu-m4")
        self.assertEqual(len(result["routes"]), 1)
        self.http.assert_called_once()
        self.run.assert_not_called()
        self.catalog.assert_not_called()

    def test_independent_review_excludes_aliases_even_from_fallback(self):
        for previous, equivalent in (("xmu-m4", "codebuddy"), ("codebuddy", "xmu-m4"),
                                     ("xmu-glm", "codebuddy-glm"), ("codebuddy-glm", "xmu-glm"),
                                     ("agy-helium", "agy-helium-xhigh"), ("agy-helium-low", "agy-helium-high"),
                                     ("agy-neon", "agy-gemini"), ("deepseek-pro", "claude-deepseek")):
            args = ["--scope", "approved", "--role", "review", "--independent-of", previous, "--providers"]
            other = "ollama"
            routes = self.invoke(*args, f"{other},{equivalent}")["routes"]
            self.assertEqual([r["provider"] for r in routes], [other])
            self.assertEqual(self.invoke(*args, equivalent, "--apply", ok=False)["status"], "no_route")
        self.routine("codebuddy", "codebuddy-kimi", "codebuddy-glm", "agy-neon")
        routes = self.invoke("--scope", "routine", "--role", "review",
                             "--independent-of", "xmu-glm,codebuddy-kimi,xmu-m4")["routes"]
        self.assertEqual([r["provider"] for r in routes], ["agy-neon"])
        self.brief.assert_not_called()
        self.run.assert_not_called()
        self.http.assert_not_called()

    def test_two_reviews_use_actual_success_after_fallback_without_sharing_answers(self):
        self.routine("xmu-glm", "codebuddy-glm", "codebuddy", "codebuddy-kimi", "agy-neon")
        self.preferences.write_text(json.dumps({"public": {"review": [
            "codebuddy-kimi", "codebuddy", "codebuddy-glm", "agy-neon"]}}), encoding="utf-8")
        self.run.side_effect = [
            RuntimeError("rate_limited"),
            (0, json.dumps({"type": "result", "is_error": False, "result": "first private critique",
                            "modelUsage": {"minimax-m4": {}}})),
            (0, stream({"step_type": "agent_response"}, "gemini-4-neon-high")),
        ]
        args = ["--scope", "routine", "--role", "review", "--apply"]
        first = self.invoke(*args, "--independent-of", "xmu-glm", "--output", str(self.preferences.parent / "one"))
        self.assertEqual(first["provider"], "codebuddy")
        prior = "xmu-glm," + first["provider"]
        second = self.invoke(*args, "--independent-of", prior, "--output", str(self.preferences.parent / "two"))
        self.assertEqual(second["provider"], "agy-neon")
        self.assertEqual(self.run.call_count, 3)
        second_prompt = json.loads(self.run.call_args.args[2])["message"]["content"]
        self.assertEqual(self.run.call_args_list[1].args[2], second_prompt)
        self.assertNotIn("first private critique", second_prompt)
        self.http.assert_not_called()

    def test_review_filter_never_widens_scope_or_changes_a_writing_task(self):
        for args, status in (
            (["--role", "review", "--independent-of", "ollama"], "no_route"),
            (["--scope", "campus", "--role", "review", "--independent-of", "ollama"], "no_route"),
            (["--scope", "local", "--role", "review", "--providers", "xmu-m4,ollama",
              "--independent-of", "codebuddy"], "scope_denied"),
            (["--scope", "public", "--role", "review", "--independent-of", "unknown"], "invalid_request"),
            (["--scope", "public", "--role", "writing", "--independent-of", "codebuddy"], "invalid_request"),
        ):
            self.assertEqual(self.invoke(*args, "--apply", ok=False)["status"], status)
        self.brief.assert_not_called()
        self.run.assert_not_called()
        self.http.assert_not_called()

    def test_cross_platform_and_family_filters_apply_to_all_candidates(self):
        for prior, candidates, eligible in (
            ("xmu-m4", "xmu-glm,codebuddy,codebuddy-glm,agy-helium", ["codebuddy-glm", "agy-helium"]),
            ("xmu-kimi-flash", "xmu-m4,codebuddy-kimi,codebuddy-glm", ["codebuddy-glm"]),
            ("xmu", "xmu-m4,codebuddy-glm,codebuddy", ["codebuddy"]),
            ("xmu-deepseek", "deepseek-pro,codebuddy", ["codebuddy"]),
            ("codebuddy-glm", "codebuddy-kimi,xmu-glm,xmu-m4", ["xmu-m4"]),
            ("agy-neon", "agy-claude,agy-helium-high,codebuddy", ["codebuddy"]),
            ("xmu-m4,codebuddy-glm", "codebuddy-kimi,xmu-glm,agy-helium", ["agy-helium"]),
        ):
            with self.subTest(prior=prior):
                result = self.invoke("--scope", "approved", "--role", "review", "--providers", candidates,
                                     "--independent-of", prior)
                self.assertEqual([r["provider"] for r in result["routes"]], eligible)
        self.routine("xmu-m4", "xmu-glm", "codebuddy", "codebuddy-glm", "agy-helium")
        for role in ("check", "code-review"):
            review = self.invoke("--scope", "routine", "--role", role, "--independent-of", "xmu-m4")
            self.assertEqual([r["provider"] for r in review["routes"]], ["codebuddy-glm", "agy-helium"])
        self.routine("xmu-glm", "codebuddy")
        denied = self.invoke("--scope", "routine", "--role", "check", "--independent-of", "xmu-m4",
                             "--apply", ok=False)
        self.assertEqual(denied["status"], "no_route")
        self.brief.assert_not_called()
        self.run.assert_not_called()
        self.http.assert_not_called()

    def test_bulk_kimi_needs_own_authorization_and_shares_xmu_quota(self):
        args = ["--scope", "routine", "--role", "bulk"]
        self.routine("xmu-deepseek", "agy-helium-low")
        self.assertNotIn("xmu-kimi-flash", [r["provider"] for r in self.invoke(*args)["routes"]])
        denied = self.invoke(*args, "--providers", "xmu-kimi-flash", ok=False)
        self.assertEqual(denied["status"], "scope_denied")
        self.routine("xmu-deepseek", "xmu-kimi-flash", "agy-helium-low")
        self.http.side_effect = [RuntimeError("rate_limited"), ANSWER, RuntimeError("quota")]
        self.run.return_value = 0, stream({"step_type": "agent_response"}, "gemini-helium-low")
        out = self.preferences.parent
        first = self.invoke(*args, "--apply", "--output", str(out / "rate"))
        self.assertEqual(first["provider"], "xmu-kimi-flash")
        self.assertEqual(self.http.call_args.args[:2], ("xmu-kimi-flash", "kimi-k3.2-flash"))
        self.assertEqual(self.http.call_args.kwargs["max_tokens"], 4096)
        second = self.invoke(*args, "--apply", "--output", str(out / "quota"))
        self.assertEqual([r["status"] for r in second["routes"]], ["quota", "skipped_quota", "success"])
        self.assertEqual(second["provider"], "agy-helium-low")
        self.assertEqual(self.http.call_count, 3)
        self.run.assert_called_once()
        self.catalog.assert_not_called()

    def test_obvious_credentials_stop_before_routing_including_table_headers(self):
        self.routine("xmu-m4")
        out = self.preferences.parent / "answer.csv"
        for scope in ("routine", "public", "local"):
            for secret in ("Authorization: Bearer synthetic-test", 'api_key = "example-value"',
                           "-----BEGIN " + "PRIVATE KEY-----", "密码：synthetic-test", "令牌=demo123",
                           "sk-" + "x" * 30, '{"Authorization": "Basic example"}', "API key: demo123",
                           '{"password":"demo"}', "这里api_key=abcdef", "头部Authorization: Bearer test",
                           "这里sk-" + "x" * 24):
                self.brief.return_value = "虚构材料\n" + secret
                result = self.invoke("--scope", scope, "--output", str(out), "--apply", ok=False)
                self.assertEqual(result, {"status": "credential_detected"})
        self.brief.return_value = BRIEF
        table = self.preferences.parent / "input.csv"
        table.write_text("access_token=example-value,amount\nx,0\n", encoding="utf-8")
        result = self.invoke("--scope", "routine", "--table", str(table), "--output", str(out), "--apply", ok=False)
        self.assertEqual(result, {"status": "credential_detected"})
        self.assertFalse(out.exists())
        self.run.assert_not_called()
        self.http.assert_not_called()

    def test_references_to_credentials_are_not_the_credentials(self):
        self.routine("xmu-m4")
        for i, text in enumerate(('api_key = os.environ["EXAMPLE"]', "api_key = os.getenv('EXAMPLE')",
                                  "password = process.env.EXAMPLE", "password=$env:EXAMPLE",
                                  "重置密码：请使用学院网站的重置链接。", "notpassword=abcd1234")):
            self.brief.return_value = text
            out = self.preferences.parent / f"{i}.txt"
            self.assertEqual(self.invoke("--scope", "routine", "--output", str(out),
                                         "--apply")["provider"], "xmu-m4")

    def test_local_order_and_disabled_channels_do_not_expand_permissions(self):
        self.preferences.write_text(json.dumps({
            "disabled": ["agy-claude", "claude-deepseek"],
            "public": {"execute": ["xmu-m4", "codebuddy", "agy-helium"]},
        }), encoding="utf-8-sig")
        for args, expected in (
            ([], ["ollama"]), (["--scope", "campus"], ["xmu", "ollama"]),
            (["--scope", "public"], ["xmu-m4", "codebuddy", "agy-helium"]),
            (["--scope", "public", "--role", "english"], ["codebuddy-kimi", "agy-neon"]),
            (["--scope", "approved", "--providers", "codebuddy,xmu-m4"], ["codebuddy", "xmu-m4"]),
        ):
            self.assertEqual([r["provider"] for r in self.invoke(*args)["routes"]], expected)
        for mode in ("--apply", "--check"):
            for provider in ("agy-claude", "claude-deepseek", "xmu-m4,agy-claude"):
                report = self.invoke("--scope", "approved", "--providers", provider, mode, ok=False)
                self.assertEqual(report["status"], "provider_disabled")
        self.brief.assert_not_called()
        self.run.assert_not_called()
        self.http.assert_not_called()
        self.catalog.assert_not_called()
        self.assertFalse(any("claude" in r["provider"] for r in self.invoke("--check")["routes"]))

    def test_preferences_fail_closed_and_never_add_paid_routes(self):
        for config in ("{", "[]", '{"disabled":"agy-claude"}', '{"disable":[]}',
                       '{"public":{"review":["xmu"]}}', '{"public":{"execute":["deepseek-pro"]}}',
                       '{"public":{"execute":["xmu-m4","xmu-m4"]}}', '{"public":{"bad":[]}}'):
            self.preferences.write_text(config, encoding="utf-8")
            self.assertEqual(self.invoke("--scope", "public", "--apply", ok=False)["status"],
                             "invalid_preferences")
        self.preferences.write_text('{"disabled":["agy-helium","ollama"]}', encoding="utf-8")
        self.assertEqual(self.invoke("--apply", ok=False)["status"], "no_route")
        self.assertEqual(self.invoke("--scope", "public", "--providers", "agy-helium-high",
                                     "--apply", ok=False)["status"], "provider_disabled")
        self.brief.assert_not_called()
        self.run.assert_not_called()
        self.http.assert_not_called()

    def test_xmu_first_without_preflight_and_english_fallback(self):
        self.preferences.write_text('{"public":{"execute":["xmu-m4","codebuddy"]}}', encoding="utf-8")
        self.assertEqual(self.invoke("--scope", "public", "--apply")["provider"], "xmu-m4")
        self.run.assert_not_called()
        self.catalog.assert_not_called()
        self.http.side_effect = RuntimeError("quota")
        self.run.return_value = 0, json.dumps({"type": "result", "is_error": False, "result": "ok",
                                               "modelUsage": {"minimax-m4": {}}})
        self.assertEqual(self.invoke("--scope", "public", "--apply")["provider"], "codebuddy")
        self.run.side_effect = [
            (1, json.dumps({"type": "result", "is_error": True, "error": {"code": 429}})),
            (0, stream({"step_type": "agent_response"}, "gemini-4-neon-high"))]
        result = self.invoke("--scope", "public", "--role", "english", "--apply")
        self.assertEqual([r["provider"] for r in result["routes"]], ["codebuddy-kimi", "agy-neon"])

    def test_preview_and_check_do_not_read_or_delegate(self):
        self.assertEqual(self.invoke()["status"], "preview")
        self.run.assert_not_called()
        report = self.invoke("--providers", "agy-gemini,agy-claude,xmu,codebuddy", "--check")
        self.run.assert_called_once()
        self.assertEqual(self.run.call_args.args[1:3], (["usage", "--json"], ""))
        self.assertEqual([r["status"] for r in report["routes"]],
                         ["ready", "ready", "quota_unreported", "quota_unreported"])
        self.assertTrue(report["routes"][2]["listed"])
        self.brief.assert_not_called()
        self.http.assert_not_called()

    def test_default_local_and_no_implicit_escalation(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.invoke("--apply", "--output", str(Path(tmp) / "out.txt"))["provider"], "ollama")
        self.http.assert_called_once()
        self.http.reset_mock()
        self.brief.reset_mock()
        for name in ("xmu", "ollama,agy-claude", "codebuddy", "ollama,ollama", "unknown"):
            self.invoke("--providers", name, "--apply", ok=False)
        os.environ["RESEARCH_WORKER"] = "1"
        self.invoke("--apply", ok=False)
        self.run.assert_not_called()
        self.http.assert_not_called()
        self.brief.assert_not_called()

    def test_agy_explicit_refusals_try_next_once_without_usage_calls(self):
        self.run.side_effect = [
            (1, json.dumps({"event": "result", "result": {"status": "ERROR",
                                                        "error": {"code": code}}}))
            for code in ("RESOURCE_EXHAUSTED", "rate_limit_exceeded")
        ]
        report = self.invoke("--providers", "agy-claude,agy-gemini,ollama", "--scope", "public", "--apply")
        self.assertEqual([r["status"] for r in report["routes"]], ["quota", "rate_limited", "success"])
        self.assertEqual(report["provider"], "ollama")
        self.assertEqual(self.run.call_count, 2)
        for call in self.run.call_args_list:
            self.assertIn("--model", call.args[1])
            self.assertNotIn("usage", call.args[1])
        self.http.assert_called_once()
        self.assertNotIn(BRIEF, json.dumps(report, ensure_ascii=False))

    def test_partial_duplicate_disabled_and_invalid_windows(self):
        for change in (None, "duplicate", True, "1", float("nan"), -1, 2, 0, 0.099, 0.10):
            with self.subTest(change=change):
                data = quota()
                buckets = data["command"]["data"]["groups"][1]["buckets"]
                if change is None:
                    buckets.pop()
                elif change == "duplicate":
                    buckets.append(buckets[1])
                else:
                    buckets[1]["remaining_fraction"] = change
                status = cli.check_quota(data, "agy-gemini")["status"]
                self.assertEqual(status, {0: "quota", 0.099: "ready", 0.10: "ready"}.get(change, "quota_unknown"))
        buckets[0].update(disabled=True, remaining_fraction=1)
        self.assertEqual(cli.check_quota(data, "agy-gemini")["status"], "quota")
        buckets[0].update(disabled=False, remaining_fraction=0.01)
        self.assertEqual(cli.check_quota(data, "agy-gemini")["status"], "ready")

    def test_diagnostic_failure_does_not_block_a_later_request(self):
        self.run.return_value = 1, "not-json"
        report = self.invoke("--check", "--providers", "agy-claude")
        self.assertEqual(report["routes"][0]["status"], "quota_unknown")
        self.run.return_value = 0, stream({"step_type": "agent_response"}, delegate.MODELS["agy-claude"])
        self.assertEqual(self.invoke("--scope", "public", "--providers", "agy-claude", "--apply")["text"], "7")
        self.assertEqual(self.run.call_count, 2)

    def test_stdin_single_message_and_scoped_settings(self):
        self.run.return_value = 0, stream({"step_type": "agent_response"}, delegate.MODELS["agy-gemini"])
        self.run.reset_mock()
        report = self.invoke("--providers", "agy-gemini,ollama", "--scope", "public", "--apply")
        self.assertEqual(report["text"], "7")
        self.assertEqual(report["input_tokens"], 42)
        _, args, body, _ = self.run.call_args.args
        self.assertNotIn(BRIEF, str(args))
        self.assertNotIn("-p", args)
        self.assertEqual(len(body.splitlines()), 1)
        self.assertIn(BRIEF, json.loads(body)["message"]["content"])
        settings = json.loads(args[args.index("--settings") + 1])
        self.assertIs(settings["useG1Credits"], False)
        self.assertIn("command(*)", settings["permissions"]["deny"])
        self.http.assert_not_called()

    def test_no_retry_on_tools_partial_or_ambiguous_errors(self):
        for raw in (stream({"step_type": "tool_call", "tool_name": "read"}),
                    stream({"step_type": "agent_response", "subagent_info": {"name": "x"}}),
                    '{"event":"init"}', 'untrusted failure text quota 429'):
            self.run.return_value = 0, raw
            result = self.invoke("--providers", "agy-gemini,ollama", "--scope", "approved", "--apply", ok=False)
            self.assertEqual(result["status"], "stopped")
            self.assertNotIn("untrusted", str(result))
        self.http.assert_not_called()

    def test_codebuddy_and_confirmed_quota_fallback(self):
        result = {"type": "result", "is_error": False, "result": "ok", "modelUsage": {"minimax-m4": {}}}
        self.run.return_value = 0, '{"type":"system"}\n' + json.dumps(result)
        args = ["--providers", "codebuddy,ollama", "--scope", "public", "--apply"]
        self.assertEqual(self.invoke(*args)["provider"], "codebuddy")
        _, flags, body, _ = self.run.call_args.args
        self.assertEqual(flags[flags.index("--tools") + 1], "")
        self.assertIn(BRIEF, body)
        self.http.assert_not_called()
        result.update(is_error=True, error={"code": 429})
        self.run.return_value = 1, json.dumps(result)
        self.assertEqual(self.invoke(*args)["provider"], "ollama")

    def test_codebuddy_review_targets_strong_models(self):
        for role in ("review", "theory", "code", "writing"):
            order = [r["model"] for r in self.invoke("--scope", "public", "--role", role)["routes"]]
            self.assertIn("kimi-k3.1-pro", order)
            self.assertIn("minimax-m4", order)
            self.assertNotIn("hy4flash-free", order)
            for route in ("codebuddy-free", "codebuddy-kimi,codebuddy-free"):
                result = self.invoke("--scope", "approved", "--role", role, "--providers", route, "--apply", ok=False)
                self.assertEqual(result["status"], "invalid_request")
        self.run.assert_not_called()
        self.brief.assert_not_called()
        self.run.side_effect = [
            (1, json.dumps({"type": "result", "is_error": True, "error": {"code": "quota_exceeded"}})),
            (0, json.dumps({"type": "result", "is_error": False, "result": "review", "modelUsage": {"minimax-m4": {}}}))
        ]
        answer = self.invoke("--scope", "public", "--role", "review",
                             "--providers", "codebuddy-kimi,codebuddy", "--apply")
        self.assertEqual(answer["provider"], "codebuddy")
        self.assertEqual([r["model"] for r in answer["routes"]], ["kimi-k3.1-pro", "minimax-m4"])
        self.assertEqual(self.run.call_count, 2)
        self.http.assert_not_called()

    def test_personal_model_is_explicit_only_and_never_retried_via_other_client(self):
        for role in delegate.ROLES:
            self.assertFalse(set(delegate.PUBLIC[role]) & delegate.PERSONAL.keys())
        for provider in delegate.PERSONAL:
            for scope in ("campus", "local"):
                result = self.invoke("--scope", scope, "--providers", provider, "--apply", ok=False)
                self.assertEqual(result["status"], "scope_denied")
        args = ["--scope", "approved", "--role", "code", "--apply", "--providers"]
        result = self.invoke(*args, "deepseek-pro,claude-deepseek", ok=False)
        self.assertEqual(result["status"], "invalid_request")
        self.brief.assert_not_called()
        self.http.side_effect = [RuntimeError("quota"), ANSWER]
        result = self.invoke(*args, "deepseek-pro,xmu-m4")
        self.assertEqual(result["provider"], "xmu-m4")
        self.assertEqual(self.http.call_args_list[0].args[:2], ("deepseek-pro", "deepseek-v4-pro"))
        self.run.assert_not_called()
        self.catalog.assert_not_called()

    def test_all_role_budgets_preview_and_actual_transport(self):
        roles = {
            (4096, 150): ("bulk", "extract"),
            (8192, 300): ("execute", "organize", "check", "email"),
            (16384, 600): ("writing", "english", "data", "code"),
            (32768, 1200): ("theory", "review", "code-review"),
        }
        self.assertEqual({role for group in roles.values() for role in group}, set(delegate.ROLES))
        for (tokens, seconds), group in roles.items():
            for role in group:
                with self.subTest(role=role):
                    args = ["--scope", "approved", "--role", role, "--providers", "xmu-glm"]
                    preview = self.invoke(*args)["routes"][0]
                    result = self.invoke(*args, "--apply")["routes"][0]
                    for route in preview, result:
                        self.assertEqual((route["max_tokens"], route["timeout_seconds"]), (tokens, seconds))
                    self.assertIn("elapsed_seconds", result)
                    self.assertEqual(self.http.call_args.kwargs, {"max_tokens": tokens})
                    self.assertEqual(self.http.call_args.args[-1], seconds)
        self.catalog.assert_not_called()
        self.run.assert_not_called()

    def test_long_and_overrides_are_scoped_to_the_right_transport(self):
        args = ["--scope", "approved", "--role", "execute", "--long",
                "--providers", "xmu-m4,codebuddy,agy-helium,ollama,deepseek-pro"]
        routes = self.invoke(*args)["routes"]
        self.assertEqual([r["max_tokens"] for r in routes], [32768, None, None, None, 2048])
        self.assertEqual([r["timeout_seconds"] for r in routes], [1200] * 5)
        self.http.side_effect = [RuntimeError("quota")]
        self.run.return_value = 0, json.dumps({"type": "result", "is_error": False, "result": "ok",
                                               "modelUsage": {"minimax-m4": {}}})
        result = self.invoke(*args, "--xmu-max-tokens", "12288", "--timeout", "750", "--apply")
        self.assertEqual(result["provider"], "codebuddy")
        self.assertEqual(self.http.call_args.kwargs, {"max_tokens": 12288})
        self.assertEqual(self.run.call_args.args[-1], 750)
        self.assertFalse(result["routes"][-1]["finish_reason_confirmed"])
        self.assertFalse(self.run.call_args.kwargs)
        self.assertNotIn("12288", self.run.call_args.args[1])
        self.assertEqual(result["role"], "execute")
        self.assertEqual(self.invoke("--scope", "campus", "--long")["routes"][0]["provider"], "xmu")

    def test_bad_budget_stops_before_reading_or_sending(self):
        for opt, value in (("--timeout", "0"), ("--timeout", "1201"),
                           ("--xmu-max-tokens", "0"), ("--xmu-max-tokens", "32769")):
            result = self.invoke("--scope", "public", "--providers", "xmu-glm", opt, value, "--apply", ok=False)
            self.assertEqual(result["status"], "invalid_request")
        self.invoke("--scope", "public", "--providers", "codebuddy", "--xmu-max-tokens", "4096",
                    "--apply", ok=False)
        self.brief.assert_not_called()
        self.http.assert_not_called()
        self.run.assert_not_called()

    def test_truncation_reports_only_safe_metadata_without_resend(self):
        self.http.side_effect = delegate.TruncatedReply("output_limit", 32768)
        args = ["--scope", "approved", "--role", "review", "--providers", "xmu-glm,codebuddy", "--apply"]
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "reply.txt"
            result = self.invoke(*args, "--output", str(output), ok=False)
            self.assertFalse(output.exists())
        self.assertEqual(result["status"], "stopped")
        route, = result["routes"]
        self.assertEqual((route["truncation"], route["output_tokens"]), ("output_limit", 32768))
        self.assertNotIn("text", result)
        self.run.assert_not_called()

    def test_separate_approved_codebuddy_calls_obey_timeouts(self):
        for provider, model in (("codebuddy-kimi", "kimi-k3.1-pro"), ("codebuddy", "minimax-m4")):
            self.run.return_value = 0, json.dumps({"type": "result", "is_error": False, "result": model,
                                                  "modelUsage": {model: {}}})
            args = ["--scope", "approved", "--role", "review", "--providers", provider, "--apply"]
            result = self.invoke(*args)
            self.assertEqual(result["text"], model)
            self.assertEqual(len(result["routes"]), 1)
            self.assertEqual(self.run.call_args.args[-1], 1200)
            self.invoke(*args, "--timeout", "60")
            self.assertEqual(self.run.call_args.args[-1], 60)
        self.assertEqual(self.run.call_count, 4)
        self.http.assert_not_called()
        self.catalog.assert_not_called()

    def test_http_fallback_only_for_known_conditions(self):
        args = ["--providers", "xmu,ollama", "--scope", "approved", "--apply"]
        for reason in ("auth", "timeout", "invalid", "truncated", "sensitive raw error"):
            self.http.side_effect = RuntimeError(reason)
            result = self.invoke(*args, ok=False)
            self.assertNotIn("sensitive", str(result))
            self.assertEqual(len(result["routes"]), 1)
        self.http.side_effect = [RuntimeError("quota"), ANSWER]
        self.assertEqual(self.invoke(*args)["provider"], "ollama")

    def test_public_roles_select_the_expected_first_model_and_stop(self):
        expected = {"execute": "mm-m4", "organize": "glm-5.4",
                    "code": "mm-m4", "data": "mm-m4",
                    "review": "kimi-k3.1-pro", "check": "mm-m4", "code-review": "glm-5.4",
                    "theory": "gemini-4-neon-high", "writing": "glm-5.4", "email": "glm-5.4",
                    "english": "kimi-k3.1-pro", "extract": "glm-5.4",
                    "bulk": "deepseek-v4.1-flash"}
        self.assertEqual(set(expected), set(delegate.ROLES))
        for role, model in expected.items():
            with self.subTest(role=role):
                self.run.reset_mock()
                self.http.reset_mock()
                self.run.return_value = (0, json.dumps({"type": "result", "is_error": False,
                    "result": "ok", "modelUsage": {model: {}}}) if model in cli.CODEBUDDY_MODELS.values()
                    else stream({"step_type": "agent_response"}, model))
                args = [] if role == "execute" else ["--role", role]
                result = self.invoke("--scope", "public", *args, "--apply")
                if role in ("email", "writing", "extract", "organize"):
                    self.assertEqual(result["provider"], "xmu-glm")
                if role == "code-review":
                    self.assertEqual(result["provider"], "codebuddy-glm")
                self.assertEqual(result["role"], role)
                self.assertEqual(result["routes"][0]["model"], model)
                self.assertEqual(len(result["routes"]), 1)
                self.assertEqual(self.run.call_count + self.http.call_count, 1)
                if self.run.called:
                    flags = self.run.call_args.args[1]
                    self.assertEqual(flags[flags.index("--model") + 1], model)
                else:
                    self.assertEqual(self.http.call_args.args[1], model)
                    self.assertEqual(self.http.call_args.kwargs["max_tokens"], delegate.BUDGETS[role][0])
                self.catalog.assert_not_called()

    def test_long_reviews_filter_direct_fallback_and_respect_consent(self):
        self.preferences.write_text(json.dumps({"public": {"theory": ["xmu-m4", "agy-neon"]}}))
        self.routine("xmu-m4", "agy-neon")
        for role in ("review", "theory", "code-review", "check"):
            args = ["--role", role] + (["--long"] if role == "check" else [])
            routes = self.invoke("--scope", "public", *args)["routes"]
            self.assertTrue(routes)
            for route in routes:
                self.assertIn(route["provider"], cli.AGY_MODELS.keys() | cli.CODEBUDDY_MODELS.keys())
        self.assertEqual(self.invoke("--scope", "routine", "--role", "theory",
                                     "--independent-of", "agy-neon", ok=False)["status"], "no_route")
        self.run.side_effect = RuntimeError("unavailable")
        result = self.invoke("--scope", "public", "--role", "theory", "--apply", ok=False)
        self.assertEqual([r["provider"] for r in result["routes"]], ["agy-neon"])
        self.http.assert_not_called()
        self.catalog.assert_not_called()

    def test_no_flash_review_even_as_fallback_or_on_campus(self):
        for role in ("review", "theory", "code-review", "check", "code", "email", "writing", "english"):
            for scope in ("public", "campus", "local"):
                if scope != "public" and role in ("review", "theory", "code-review"):
                    self.assertEqual(self.invoke("--scope", scope, "--role", role, ok=False)["status"], "no_route")
                    continue
                report = self.invoke("--scope", scope, "--role", role)
                self.assertFalse(any("flash" in route["model"] for route in report["routes"]))
            for provider in ("xmu", "xmu-deepseek", "xmu-kimi-flash", "codebuddy-free"):
                self.invoke("--scope", "approved", "--role", role, "--providers", "codebuddy," + provider,
                            "--apply", ok=False)
        self.run.assert_not_called()
        self.http.assert_not_called()
        self.brief.assert_not_called()

    def test_helium_permissions_identity_and_no_implicit_fallback(self):
        for scope in ("campus", "local"):
            self.assertEqual(self.invoke("--providers", "agy-helium", "--scope", scope, "--apply",
                                         ok=False)["status"], "scope_denied")
        self.invoke("--scope", "approved", "--providers", "agy-helium,agy-helium-high", "--apply", ok=False)
        self.run.assert_not_called()
        for model in (None, "gemini-4-neon-low"):
            self.run.return_value = 0, stream({"step_type": "agent_response"}, model)
            report = self.invoke("--scope", "public", "--providers", "agy-helium,xmu-m4", "--apply", ok=False)
            self.assertEqual(report["routes"][0]["status"], "invalid")
            self.assertEqual(len(report["routes"]), 1)
        self.http.assert_not_called()
        with self.assertRaisesRegex(RuntimeError, "invalid"):
            cli.request_cli("agy-helium", "gemini-4-neon-low", BRIEF, 30)

    def test_csv_uses_local_values_and_rejects_unsupported_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "confidential.csv"
            path.write_text("group,amount\nprivate01,11\nprivate01,-11\n", encoding="utf-8")
            out = Path(tmp) / "result.csv"
            self.brief.side_effect = self.read_brief
            job = Path(tmp) / "job.txt"
            job.write_text("Group by group and sum amount", encoding="utf-8")
            args = ["--scope", "public", "--providers", "agy-helium", "--table", str(path), "--output", str(out), "--apply"]
            self.invoke(*args, "--input", str(path), ok=False)
            self.run.assert_not_called()
            with patch.object(delegate, "request_cli", return_value={"text": '{"op":"run"}'}) as ask:
                self.assertEqual(self.invoke(*args, "--input", str(job), ok=False)["status"], "table_failed")
                self.assertFalse(out.exists())
                ask.return_value = {"text": '{"op":"group","by":["group"],"sum":["amount"]}'}
                report = self.invoke(*args, "--input", str(job))
                self.assertEqual(report["table"]["output_rows"], 1)
                self.assertIn("private01,0", out.read_text(encoding="utf-8-sig"))
                self.assertNotIn("private01", str(report) + str(ask.call_args_list))
                self.assertNotIn(str(path), str(ask.call_args_list))
                self.invoke(*args, "--input", str(job), ok=False)
                self.assertEqual(ask.call_count, 2)
            self.http.assert_not_called()

    def test_scopes_cannot_expand_on_low_quota(self):
        for other in ("xmu-m4", "xmu-glm", "xmu-deepseek", "xmu-kimi-flash", "agy-claude", "codebuddy"):
            result = self.invoke("--scope", "campus", "--providers", "xmu," + other, "--apply", ok=False)
            self.assertEqual(result["status"], "scope_denied")
        self.invoke("--scope", "approved", "--apply", ok=False)
        self.brief.assert_not_called()
        with tempfile.TemporaryDirectory() as tmp:
            args = ["--scope", "campus", "--apply", "--output"]
            self.assertEqual(self.invoke(*args, str(Path(tmp) / "one.txt"))["provider"], "xmu")
            self.assertEqual(self.http.call_args.args[1], "glm-5.3-flash-local")
            self.http.side_effect = [RuntimeError("quota"), ANSWER]
            self.assertEqual(self.invoke(*args, str(Path(tmp) / "two.txt"))["provider"], "ollama")
        self.run.assert_not_called()
        self.catalog.assert_not_called()

    def test_whole_campus_pool_skipped_on_quota_then_agy_directly(self):
        self.http.side_effect = RuntimeError("quota")
        self.run.return_value = 0, stream({"step_type": "agent_response"}, delegate.MODELS["agy-claude"])
        result = self.invoke("--providers", "xmu-m4,xmu-glm,agy-claude", "--scope", "public", "--role", "review", "--apply")
        self.assertEqual([r["status"] for r in result["routes"]], ["quota", "skipped_quota", "success"])
        self.assertEqual(result["provider"], "agy-claude")
        self.http.assert_called_once()
        self.catalog.assert_not_called()
        self.run.assert_called_once()
        self.assertIn("--model", self.run.call_args.args[1])

    def test_model_limit_or_absence_only_skips_that_model(self):
        for cause in ("rate_limited", "unavailable"):
            self.http.side_effect = [RuntimeError(cause), ANSWER]
            result = self.invoke("--scope", "public", "--role", "writing", "--providers", "xmu-glm,xmu-m4", "--apply")
            self.assertEqual(result["provider"], "xmu-m4")
        self.catalog.assert_not_called()
        self.run.assert_not_called()

    def test_catalog_unavailable_has_no_bearing_on_live_tasks(self):
        self.catalog.side_effect = RuntimeError("unavailable")
        report = self.invoke("--check", "--providers", "xmu-m4")
        self.assertEqual(report["routes"][0]["status"], "catalog_unavailable")
        self.catalog.reset_mock()
        self.assertEqual(self.invoke("--scope", "public", "--role", "check", "--apply")["provider"], "xmu-m4")
        self.catalog.assert_not_called()

    def test_stdin_plain_brief_goes_directly_to_primary(self):
        self.brief.side_effect = self.read_brief
        with patch.object(sys, "stdin") as pipe, patch.object(delegate, "read_quota") as usage:
            pipe.isatty.return_value = False
            pipe.buffer = BytesIO(BRIEF.encode("utf-8"))
            result = self.invoke("--scope", "public", "--role", "check", "--apply")
            self.assertEqual(result["provider"], "xmu-m4")
            self.http.assert_called_once()
            self.assertIn(BRIEF, self.http.call_args.args[2])
            usage.assert_not_called()
            self.catalog.assert_not_called()

    def test_legacy_metadata_cannot_become_a_prompt(self):
        self.brief.side_effect = self.read_brief
        with patch.object(sys, "stdin") as pipe:
            pipe.isatty.return_value = False
            pipe.buffer = BytesIO(b'{"group":"0","wallet":"0","as_of":0,"personal":"0"}\n' + BRIEF.encode())
            self.invoke("--scope", "public", "--apply", ok=False)
        self.http.assert_not_called()
        self.run.assert_not_called()

    def test_code_review_can_mention_legacy_field_names(self):
        self.brief.side_effect = self.read_brief
        with patch.object(sys, "stdin") as pipe:
            pipe.isatty.return_value = False
            source = '核对以下代码\nkeys = {"as_of", "personal", "wallet", "group"}'
            pipe.buffer = BytesIO(source.encode())
            self.assertEqual(self.invoke("--scope", "public", "--role", "code-review", "--providers", "xmu-m4", "--apply")["status"], "success")
            self.assertIn(source, self.http.call_args.args[2])

    def test_no_route_does_not_reuse_last_failure(self):
        self.http.side_effect = [RuntimeError("quota"), RuntimeError("unavailable"), ANSWER]
        result = self.invoke("--scope", "public", "--role", "check", "--providers", "xmu-m4,xmu-glm,ollama", "--apply", ok=False)
        self.assertEqual(result["status"], "no_route")
        self.assertEqual(self.http.call_count, 2)
        result = self.invoke("--scope", "public", "--role", "check", "--apply")
        self.assertEqual(result["provider"], "xmu-m4")

    def test_explicit_check_scope_stays_local(self):
        self.invoke("--scope", "local", "--check")
        self.invoke("--scope", "local", "--check", "--providers", "xmu", ok=False)
        self.catalog.assert_not_called()
        self.run.assert_not_called()

    def test_restricted_scope_requires_output_before_reading_anything(self):
        for scope in ([], ["--scope", "local"], ["--scope", "campus"]):
            self.assertEqual(self.invoke(*scope, "--apply", ok=False)["status"], "output_required")
        self.brief.assert_not_called()
        self.http.assert_not_called()
        self.run.assert_not_called()

    def test_private_reply_stays_in_new_file_and_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "答复.txt"
            self.http.return_value = {"text": "private fixture", "output_tokens": 12}
            args = ["--scope", "campus", "--apply", "--output", str(path)]
            result = self.invoke(*args)
            self.assertEqual(path.read_text(encoding="utf-8"), "private fixture")
            self.assertTrue(result["saved"])
            self.assertNotIn("private fixture", str(result))
            self.assertEqual(self.invoke(*args, ok=False)["status"], "invalid_output")
            self.http.assert_called_once()

    def test_private_output_failure_does_not_replay_the_request_or_print_text(self):
        with tempfile.TemporaryDirectory() as folder, patch("builtins.open", side_effect=OSError):
            self.http.return_value = {"text": "private fixture"}
            result = self.invoke("--scope", "campus", "--apply", "--output",
                                      str(Path(folder) / "result.txt"), ok=False)
            self.assertEqual(result["status"], "output_failed")
            self.assertNotIn("private fixture", str(result))
            self.http.assert_called_once()


class BoundaryTests(unittest.TestCase):
    def test_never_use_project_executable(self):
        self.assertIsNone(cli._trusted_file("agy.exe"))
        self.assertIsNone(cli._trusted_file(Path.cwd() / "skills-manifest.toml"))

    def test_bounded_utf8_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.txt"
            path.write_text(BRIEF, encoding="utf-8-sig")
            self.assertEqual(delegate._brief(path), BRIEF)
            for body in (b"", b"  ", b"\x00", b"\xff", b"a" * (delegate.MAX_BYTES + 1)):
                path.write_bytes(body)
                with self.assertRaises(ValueError):
                    delegate._brief(path)

    def test_child_has_no_research_keys_or_project_working_directory(self):
        with patch.dict(os.environ, {"XMU_TOKEN_API_KEY": "<token>"}), \
                patch.object(cli, "_program", return_value=["simulated"]), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, b"ok")) as proc:
            self.assertEqual(cli._run(False, [], BRIEF, 25), (0, "ok"))
            opts = proc.call_args.kwargs
            self.assertNotIn("XMU_TOKEN_API_KEY", opts["env"])
            self.assertNotEqual(Path(opts["cwd"]), Path.cwd())
            self.assertFalse(Path(opts["cwd"]).exists())
            self.assertEqual(opts["input"], BRIEF.encode())
