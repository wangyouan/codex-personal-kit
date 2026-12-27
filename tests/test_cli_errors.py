"""Offline CLI protocol fixtures. No provider, balance check or model is contacted."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import cli_workers as cli
finally:
    sys.path.pop(0)

AGY = ("agy-gemini", "gemini-4-neon-low")
BUDDY = ("codebuddy", "minimax-m4")
BRIEF = 'API Error: 429\n{"error":{"code":"insufficient_quota"}}'


def agy(**fields):
    return json.dumps({"event": "result", "result": {"status": "ERROR", **fields}})


def buddy(**fields):
    return json.dumps({"type": "result", "is_error": True, **fields})


def buddy_events(*events):
    return "\n".join(json.dumps(event) if isinstance(event, dict) else event for event in events)


class CliErrors(unittest.TestCase):
    def setUp(self):
        self.run = self.enterContext(patch.object(cli, "_run"))

    def failure(self, worker, raw, expected):
        self.run.return_value = 1, raw
        with self.assertRaises(RuntimeError) as failed:
            cli.request_cli(*worker, BRIEF, 30)
        self.assertEqual(failed.exception.args, (expected,))

    def test_final_length_flag_prevents_publishing_partial_codebuddy_text(self):
        result = {"type": "result", "model": BUDDY[1], "is_error": False, "result": "private fragment",
                  "usage": {"output_tokens": 32000}}
        for field in ("stop_reason", "finish_reason"):
            self.run.return_value = 0, json.dumps({**result, field: "max_output_tokens"})
            with self.assertRaises(cli.TruncatedReply) as error:
                cli.request_cli(*BUDDY, BRIEF, 600)
            self.assertEqual(error.exception.output_tokens, 32000)
            self.assertNotIn("private fragment", str(error.exception))

    def test_agy_partial_generation_cannot_trigger_fallback_or_delivery(self):
        for kind in ("agent_response", "planner_response", "thinking"):
            step = {"event": "step_update", "step_update": {"step_type": kind}}
            self.failure(AGY, buddy_events(step, agy(error={"code": 429})), "failed")
            step["step_update"]["finish_reason"] = "length"
            self.failure(AGY, buddy_events(step, agy(status="SUCCESS", response=BRIEF)), "truncated")
        self.failure(AGY, agy(status="SUCCESS", stop_reason="max_tokens", response=BRIEF), "truncated")
        self.failure(AGY, agy(response=BRIEF, error={"code": 429}), "failed")

    def test_buddy_continuation_and_missing_finish_reason(self):
        def part(id_, kind):
            return {"type": "assistant", "message": {"model": BUDDY[1], "id": id_,
                    "content": [{"type": kind}], "stop_reason": None}}

        result = buddy(is_error=False, result="last part")
        thought, text = part("a", "thinking"), part("a", "text")
        self.run.return_value = 0, buddy_events(thought, text, result)
        self.assertFalse(cli.request_cli(*BUDDY, BRIEF, 30)["finish_reason_confirmed"])
        self.failure(BUDDY, buddy_events(text, part("b", "text"), result), "truncated")
        self.failure(BUDDY, buddy_events(text, {"type": "user"}, result), "truncated")
        cancelled = buddy(is_error=False, result="partial", finish_reason="cancelled")
        self.failure(BUDDY, buddy_events(text, cancelled), "failed")
        text["message"]["stop_reason"] = "end_turn"
        self.run.return_value = 0, buddy_events(thought, text, result)
        self.assertTrue(cli.request_cli(*BUDDY, BRIEF, 30)["finish_reason_confirmed"])

    def test_only_terminal_error_codes_trigger_fallback(self):
        for worker, envelope in ((AGY, agy), (BUDDY, buddy)):
            for fields, expected in (
                ({"error": {"code": 429, "type": "insufficient_quota"}}, "quota"),
                ({"error": {"status": "RESOURCE_EXHAUSTED"}}, "quota"),
                ({"error": {"reason": "QUOTA_EXCEEDED", "message": "secret"}}, "quota"),
                ({"error": "insufficient_balance"}, "quota"),
                ({"error_code": "QUOTA_EXHAUSTED"}, "quota"),
                ({"error": {"code": 429}}, "rate_limited"),
                ({"error": {"type": "rate_limit_error"}}, "rate_limited"),
                ({"error": {"status_code": "429"}}, "rate_limited"),
                ({"error": {"code": "model_not_found"}}, "unavailable"),
                ({"error": {"code": "DEADLINE_EXCEEDED", "message": "Quota exceeded"}}, "timeout"),
                ({"error": {"code": 401, "message": "API Error: 429"}}, "auth"),
                ({"error": {"code": 500, "message": "Quota exceeded"}}, "failed"),
                ({"error": {"code": "unknown", "message": "API Error: 429"}}, "failed"),
                ({"error": {"message": "secret 429 quota exceeded"}}, "failed"),
                ({"error": {"message": "timeout waiting for quota reset"}}, "failed"),
            ):
                with self.subTest(worker=worker, fields=fields):
                    self.failure(worker, envelope(**fields), expected)

    def test_only_exact_error_messages_in_failure_fields(self):
        self.failure(AGY, agy(error="You have exhausted your quota on this model."), "quota")
        self.failure(AGY, agy(error={"message": "Quota exceeded"}), "quota")
        self.failure(BUDDY, buddy(result="API Error: 429 Too Many Requests"), "rate_limited")
        self.failure(BUDDY, buddy(result="免费额度已用尽"), "quota")
        self.failure(BUDDY, buddy(result=BRIEF), "failed")
        self.failure(BUDDY, buddy(result="Quota exceeded", error="secret"), "failed")
        self.failure(BUDDY, buddy(subtype="error_max_turns", result="Quota exceeded"), "failed")
        self.failure(BUDDY, buddy(is_error="true", error={"code": 429}), "failed")
        self.failure(AGY, agy(response="Quota exceeded"), "failed")
        self.failure(AGY, agy(status="CANCELLED", error={"code": 429}), "failed")
        self.failure(AGY, "API Error: 429", "invalid")

    def test_success_is_never_an_error_and_no_preflight_is_run(self):
        for worker, raw in (
            (AGY, agy(status="SUCCESS", model=AGY[1], response=BRIEF, error={"code": 429})),
            (BUDDY, buddy(is_error=False, result=BRIEF, modelUsage={BUDDY[1]: {}}, error={"code": 429})),
        ):
            self.run.reset_mock()
            self.run.return_value = 0, raw
            self.assertEqual(cli.request_cli(*worker, BRIEF, 30)["text"], BRIEF)
            self.run.assert_called_once()
            self.assertNotIn("usage", self.run.call_args.args[1])
            self.failure(worker, raw, "invalid")

    def test_neon_cannot_confirm_its_own_identity_in_the_answer(self):
        self.run.return_value = 0, agy(status="SUCCESS", response=AGY[1])
        with self.assertRaisesRegex(RuntimeError, "invalid"):
            cli.request_cli(*AGY, BRIEF, 30)

    def test_nonterminal_events_never_supply_an_error_or_allow_tool_replay(self):
        for kind in ("user_input", "agent_response"):
            step = {"event": "step_update", "step_update": {"step_type": kind, "error": {"code": 429}}}
            self.failure(AGY, json.dumps(step) + "\n" + agy(), "failed")
        step = {"event": "step_update", "step_update": {"step_type": "tool_call"}}
        self.failure(AGY, json.dumps(step) + "\n" + agy(error=429), "unexpected_step")
        for kind in ("tool_use", "tool_result"):
            event = {"type": "assistant", "message": {"content": [{"type": kind}]}}
            self.failure(BUDDY, buddy_events(event, buddy(error=429)), "unexpected_step")

    def test_buddy_checks_actual_serving_model_and_terminal_event(self):
        init = {"type": "system", "subtype": "init", "model": BUDDY[1]}
        update = {"type": "system", "subtype": "usage_update"}
        thought = {"type": "assistant", "message": {"model": BUDDY[1], "content": [{"type": "thinking"}]}}
        answer = {"type": "assistant", "message": {"model": BUDDY[1], "content": [{"type": "text", "text": BRIEF}]}}
        result = buddy(is_error=False, subtype="success", result=BRIEF, modelUsage={BUDDY[1]: {}})
        self.run.return_value = 0, buddy_events(init, update, thought, answer, update, result)
        self.assertEqual(cli.request_cli(*BUDDY, BRIEF, 30)["text"], BRIEF)
        self.failure(BUDDY, buddy_events(init, answer, buddy(result="Quota exceeded")), "failed")
        self.failure(BUDDY, buddy_events(init, answer, result, result), "invalid")
        self.failure(BUDDY, buddy_events(init, buddy(is_error=False, result="no identity")), "invalid")
        wrong = {"type": "assistant", "message": {"model": "hy4flash-free"}}
        self.failure(BUDDY, buddy_events(init, wrong, result), "invalid")
        self.failure(BUDDY, buddy_events(init, answer, buddy(is_error=False, result="ok",
                     modelUsage={"hy4flash-free": {}})), "invalid")
        answer["message"]["stop_reason"] = "max_tokens"
        self.failure(BUDDY, buddy_events(init, answer, result), "truncated")

    def test_codebuddy_provider_and_model_must_match(self):
        models = {"codebuddy": "minimax-m4", "codebuddy-glm": "glm-5.4",
                  "codebuddy-free": "hy4flash-free", "codebuddy-kimi": "kimi-k3.1-pro"}
        self.assertEqual(cli.CODEBUDDY_MODELS, models)
        for provider, model in models.items():
            self.run.reset_mock()
            for other in (*models.values(), "other-model"):
                if other != model:
                    self.failure((provider, other), "", "invalid")
            self.run.assert_not_called()
            self.run.return_value = 0, buddy(is_error=False, result="ok", modelUsage={model: {}})
            self.assertEqual(cli.request_cli(provider, model, BRIEF, 30)["text"], "ok")
            self.run.assert_called_once()
            args = self.run.call_args.args[1]
            self.assertEqual(args[args.index("--model") + 1], model)
            self.assertEqual(args[args.index("--output-format") + 1], "stream-json")
            self.assertIn("--verbose", args)
            self.assertNotIn(BRIEF, str(args))


class CliExecution(unittest.TestCase):
    def test_claude_uses_isolated_deepseek_environment_and_verifies_the_model(self):
        model = "deepseek-v4-pro"
        response = buddy_events(
            {"type": "system", "subtype": "init", "model": model},
            {"type": "system", "subtype": "thinking_tokens"},
            {"type": "assistant", "message": {"model": model, "content": [{"type": "thinking"}]}},
            {"type": "assistant", "message": {"model": model, "content": [{"type": "text", "text": "ok"}]}},
            buddy(is_error=False, subtype="success", result="ok", modelUsage={model: {}}),
        )
        personal = "personal-fixture"
        parent = {"ANTHROPIC_BASE_URL": "https://example.invalid",
                  "DEEPSEEK_API_KEY": personal, "XMU_TOKEN_API_KEY": "<token>"}
        with patch.dict(os.environ, parent), patch.object(cli, "_trusted_file", return_value="claude"), \
                patch.object(cli, "deepseek_token", return_value=personal), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, response.encode())) as run:
            answer = cli.request_cli("claude-deepseek", model, BRIEF, 30)
            self.assertEqual(answer["text"], "ok")
            run.assert_called_once()
            argv = run.call_args.args[0]
            opts = run.call_args.kwargs
            env = opts["env"]
            self.assertIn("--bare", argv)
            self.assertIn("--no-session-persistence", argv)
            self.assertIn("--strict-mcp-config", argv)
            self.assertEqual(argv[argv.index("--tools") + 1], "")
            self.assertEqual(argv[argv.index("--max-turns") + 1], "1")
            self.assertNotIn(personal, str(argv))
            self.assertNotIn(BRIEF, str(argv))
            self.assertEqual(opts["input"], BRIEF.encode())
            self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], personal)
            self.assertEqual(env["ANTHROPIC_BASE_URL"], "https://api.deepseek.com/anthropic")
            self.assertEqual(env["CLAUDE_CONFIG_DIR"], opts["cwd"])
            self.assertFalse(Path(opts["cwd"]).exists())
            self.assertFalse({"DEEPSEEK_API_KEY", "XMU_TOKEN_API_KEY", "ANTHROPIC_API_KEY"} & env.keys())
            self.assertEqual(os.environ["ANTHROPIC_BASE_URL"], "https://example.invalid")
            run.return_value.stdout = response.replace(model, "different-model").encode()
            with self.assertRaisesRegex(RuntimeError, "^invalid$"):
                cli.request_cli("claude-deepseek", model, BRIEF, 30)

    def test_missing_claude_does_not_read_personal_key(self):
        with patch.object(cli, "_trusted_file", return_value=None), patch.object(cli, "deepseek_token") as key:
            with self.assertRaisesRegex(RuntimeError, "^unavailable$"):
                cli.request_cli("claude-deepseek", "deepseek-v4-pro", BRIEF, 30)
            key.assert_not_called()

    def test_child_drops_api_keys_and_never_uses_paid_credits(self):
        keys = {"GEMINI_API_KEY": "<token>", "GOOGLE_API_KEY": "<token>"}
        success = subprocess.CompletedProcess([], 0, agy(status="SUCCESS", model=AGY[1], response="ok").encode())
        with patch.dict(os.environ, keys), patch.object(cli, "_program", return_value=["fixture"]), \
                patch.object(subprocess, "run", return_value=success) as run:
            self.assertEqual(cli.request_cli(*AGY, BRIEF, 30)["text"], "ok")
            run.assert_called_once()
            argv = run.call_args.args[0]
            self.assertFalse(keys.keys() & run.call_args.kwargs["env"].keys())
            self.assertIs(json.loads(argv[argv.index("--settings") + 1])["useG1Credits"], False)

    def test_partial_timeout_output_is_discarded(self):
        timeout = subprocess.TimeoutExpired(["fixture"], 30, output=agy(error=429).encode())
        with patch.object(cli, "_program", return_value=["fixture"]), \
                patch.object(subprocess, "run", side_effect=timeout) as run:
            with self.assertRaisesRegex(RuntimeError, "^timeout$"):
                cli.request_cli(*AGY, BRIEF, 30)
            run.assert_called_once()
