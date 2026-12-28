"""Offline acceptance tests for the restricted AMD OpenCode handoff."""

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO, TextIOWrapper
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
    import amd_oc
    import amd_result
    import delegate
finally:
    sys.path.pop(0)

JOB = "20261228T104207+0800-ab_123xy"
NEXT = "20261228T104212+0800-n9ra6u1p"
HELP = b"wyaamd-server001\nusage: amd-oc run {code,data,writing,bulk,kimi,campus} --cleared-public\n"
BRIEF = "合成简报 100 - 8 = ?\n仅返回结果 $(literal)"
ANSWER = "剩余 92 行。\n"
RAW = "synthetic-raw-log"


def result(model="mm-m4", job=JOB, **fields):
    return dict({"job": job, "mode": "run", "model": model, "exit": 0,
                 "http": [200], "error": "", "finish": "stop", "passed": True}, **fields)


def limited(code):
    return result("deepseek-v4.1-flash", http=[code], error=f"http_{code}",
                  exit=1, passed=False, finish="")


def reply(*rows, code=0):
    out = b"\n".join(row if isinstance(row, bytes) else json.dumps(row).encode() for row in rows)
    return subprocess.CompletedProcess(["ssh"], code, out, RAW.encode())


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.output = self.root / "answer.txt"
        self.pref = self.root / "test-policy.json"
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(delegate, "PREFERENCES", self.pref))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("no network")))
        self.ssh = self.enterContext(patch.object(subprocess, "run", side_effect=AssertionError("unexpected SSH")))
        self.stdin = self.enterContext(TextIOWrapper(BytesIO(BRIEF.encode()), encoding="utf-8"))
        self.enterContext(patch.object(sys, "stdin", self.stdin))
        self.source = self.root / "local brief.txt"
        self.source.write_bytes(BRIEF.encode("utf-8-sig"))

    def invoke(self, expected, *args):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = amd_oc.main(list(args))
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], expected, report)
        self.assertEqual(code, 0 if expected in ("checked", "preview", "success") else 1)
        for hidden in ("合成简报", "$(literal)", ANSWER.strip(), RAW, self.source.name):
            self.assertNotIn(hidden, str(report))
        return report

    def submit(self, expected, role="code", *responses):
        self.ssh.reset_mock()
        self.ssh.side_effect = [reply(HELP), *responses] if responses else AssertionError("unexpected SSH")
        report = self.invoke(expected, "--apply", "--role", role, "--cleared-public",
                             "--input", str(self.source), "--output", str(self.output))
        if expected != "success":
            self.assertFalse(self.output.exists())
        return report

    def test_preview_clearance_and_destination_before_reading_or_connecting(self):
        args = ("--role", "bulk")
        preview = self.invoke("preview", *args)
        self.assertEqual(preview["candidates"], ["xmu-deepseek", "xmu-kimi-flash"])
        self.assertEqual(preview["scope"], "public")
        self.invoke("public_clearance_required", *args, "--apply", "--output", str(self.output))
        self.invoke("new_output_required", *args, "--apply", "--cleared-public")
        self.output.write_bytes(b"keep")
        self.invoke("new_output_required", *args, "--apply", "--cleared-public",
                    "--output", str(self.output))
        self.assertEqual(self.output.read_bytes(), b"keep")
        self.assertEqual(self.stdin.buffer.tell(), 0)
        self.ssh.assert_not_called()

    def test_blocked_primary_or_fallback_invalid_policy_and_nested_worker(self):
        for provider in ("xmu-deepseek", "xmu-kimi-flash"):
            self.pref.write_text(json.dumps({"disabled": [provider]}), encoding="utf-8")
            self.submit("provider_disabled", "bulk")
            self.ssh.assert_not_called()
        self.pref.write_bytes(b"{")
        self.submit("invalid_preferences")
        self.ssh.assert_not_called()
        os.environ["RESEARCH_WORKER"] = "1"
        self.invoke("nested_worker_denied", "--check")
        self.ssh.assert_not_called()

    def test_restricted_launcher_does_not_offer_review_or_free_form_commands(self):
        for role in ("review", "smoke", "local", "scnet", "code && echo unexpected"):
            with self.subTest(role=role), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                amd_oc.main(["--role", role, "--apply", "--cleared-public", "--output", str(self.output)])
            self.assertNotEqual(err.exception.code, 0)
        self.assertEqual(self.stdin.buffer.tell(), 0)
        self.ssh.assert_not_called()

    def test_reject_bad_briefs_before_ssh(self):
        for body in ("   ", "\0", "例" * 8001, "public@example.org", "password=example", "/data/example/",
                     "src/data/example.py",
                     r"D:\local\paper", "/home/user/a", "CSMAR", "WRDS", b"\xff",
                     "请核对WRDS数据", "来自CSMAR的样本"):
            with self.subTest(prefix=body[:12]):
                self.source.write_bytes(body if isinstance(body, bytes) else body.encode())
                self.submit("invalid_or_sensitive_brief")
                self.ssh.assert_not_called()

    def test_legacy_account_prefix_rejected_before_ssh(self):
        prefix = '{"group":"0","wallet":"0","as_of":0,"personal":"0"}'
        with TextIOWrapper(BytesIO(("  " + prefix + "\n" + BRIEF).encode("utf-8-sig")), encoding="utf-8") as pipe:
            with patch.object(sys, "stdin", pipe):
                self.invoke("invalid_or_sensitive_brief", "--apply", "--role", "code",
                            "--cleared-public", "--output", str(self.output))
        self.ssh.assert_not_called()

    def test_public_https_and_unicode_separator_preserved_in_brief(self):
        body = '公开说明 https://example.org/reports/summary\u2028核对代码 {"as_of","personal","wallet","group"}'
        self.source.write_bytes(body.encode())
        evidence = {"result": result(), "answer": ANSWER, "skills": []}
        self.submit("success", "code", reply(result()), reply(evidence))
        self.assertEqual(self.ssh.call_args_list[1].kwargs["input"], body.encode())

    def test_check_and_mismatched_preflight_never_send_input(self):
        self.ssh.side_effect = [reply(HELP)]
        self.invoke("checked", "--check")
        self.assertEqual(self.stdin.buffer.tell(), 0)
        self.assertEqual(self.ssh.call_args.kwargs["input"], b"")
        for bad in (reply(HELP, code=255), reply(b"other\n" + HELP),
                    reply(HELP.replace(b"--cleared-public", b"")), reply(HELP.replace(b"kimi", b"")),
                    subprocess.TimeoutExpired("ssh", 25)):
            self.ssh.reset_mock()
            self.ssh.side_effect = [bad]
            self.invoke("host_or_launcher_failed", "--apply", "--role", "data",
                        "--cleared-public", "--input", str(self.source), "--output", str(self.output))
            self.ssh.assert_called_once()
            self.assertEqual(self.ssh.call_args.kwargs["input"], b"")
            self.assertFalse(self.output.exists())

    def test_strict_host_and_stdin_only_brief_then_verified_answer(self):
        body = "值" * 8000
        self.source.write_bytes(body.encode("utf-8-sig"))
        row = result(http=[200, 200])
        report = self.submit("success", "data", reply(row),
                             reply({"result": row, "answer": ANSWER, "skills": ["data-quality"]}))
        self.assertEqual(self.output.read_text(encoding="utf-8"), ANSWER)
        self.assertEqual(report["skills"], ["data-quality"])
        check, run, probe = self.ssh.call_args_list
        for call in (check, run, probe):
            argv = call.args[0]
            self.assertIn("StrictHostKeyChecking=yes", argv)
            self.assertIn("BatchMode=yes", argv)
            self.assertIn("user@172.16.10.68", argv)
            self.assertIn("wyaamd-server001", argv[-1])
            self.assertNotIn("值", str(argv))
            self.assertNotIn(str(self.root), str(argv))
            self.assertEqual(call.kwargs["stderr"], subprocess.DEVNULL)
        self.assertEqual(check.kwargs["input"], b"")
        self.assertIn("run --help", check.args[0][-1])
        self.assertEqual(run.kwargs["input"], body.encode())
        self.assertTrue(run.args[0][-1].endswith("/home/user/.local/bin/amd-oc run data --cleared-public"))
        self.assertTrue(probe.args[0][-1].endswith(JOB))
        self.assertNotIn(body.encode(), probe.kwargs["input"])

    def test_success_uses_actual_xmu_provider_and_filters_independent_review(self):
        for role, model, provider, family, alias in (
            ("code", "mm-m4", "xmu-m4", "minimax", "codebuddy"),
            ("writing", "glm-5.4", "xmu-glm", "glm", "codebuddy-glm"),
            ("campus", "glm-5.3-flash-local", "xmu", "glm", "codebuddy-glm"),
            ("kimi", "kimi-k3.2-flash", "xmu-kimi-flash", "kimi", "codebuddy-kimi"),
            ("bulk", "deepseek-v4.1-flash", "xmu-deepseek", "deepseek", "deepseek-pro"),
        ):
            with self.subTest(role=role):
                self.output = self.root / role
                row = result(model)
                report = self.submit("success", role, reply(row),
                                     reply({"result": row, "answer": ANSWER, "skills": []}))
                self.assertEqual((report["platform"], report["provider"], report["family"], report["model"]),
                                 ("xmu", provider, family, model))
                self.assert_review_filter(report, alias)

    def assert_review_filter(self, report, alias):
        output = StringIO()
        with redirect_stdout(output):
            code = delegate.main(["--scope", "approved", "--role", "review",
                                  "--independent-of", report["provider"], "--providers",
                                  f"xmu-m4,xmu-glm,{alias},agy-helium"])
        self.assertEqual(code, 0)
        self.assertEqual([r["provider"] for r in json.loads(output.getvalue())["routes"]], ["agy-helium"])

    def test_only_initial_bulk_402_or_429_allows_one_kimi_attempt(self):
        second = result("kimi-k3.2-flash", NEXT)
        for code in (402, 429):
            self.output = self.root / str(code)
            report = self.submit("success", "bulk", reply(limited(code), second),
                                 reply({"result": second, "answer": ANSWER, "skills": []}))
            self.assertEqual(report["jobs"], [JOB, NEXT])
            self.assertEqual(report["provider"], "xmu-kimi-flash")
            self.assert_review_filter(report, "codebuddy-kimi")
            self.assertTrue(self.ssh.call_args.args[0][-1].endswith(NEXT))
            self.assertEqual([c.kwargs["input"] for c in self.ssh.call_args_list].count(BRIEF.encode()), 1)
        self.output = self.root / "rejected"
        first = limited(429)
        for rows in ((limited(401), second), (limited(403), second), (limited(500), second),
                     (dict(first, http=[200, 429]), second), (dict(first, finish="length"), second),
                     (dict(first, error="timeout"), second), (dict(first, passed=True), second),
                     (first, dict(second, job=JOB)), (first, result("glm-5.4", NEXT)),
                     (first, second, second), (second,)):
            with self.subTest(rows=rows):
                self.submit("unconfirmed_do_not_resend", "bulk", reply(*rows))
                self.assertEqual(self.ssh.call_count, 2)

    def test_ambiguous_or_incomplete_run_never_retried_or_saved(self):
        for failure in (subprocess.TimeoutExpired("ssh", 245, output=RAW.encode()), OSError(RAW),
                        reply(RAW.encode()), reply(result(job="../bad")), reply(result(mode="smoke")),
                        reply(result("glm-5.4")), reply(result(), result(job=NEXT))):
            self.submit("unconfirmed_do_not_resend", "code", failure)
            self.assertEqual(self.ssh.call_count, 2)
        for failure in (reply(result(), code=1), reply(result(finish="length")), reply(result(http=[])),
                        reply(result(http=[200, 403])), reply(result(passed=False)),
                        reply(result(error="timeout")), reply(result(exit=1))):
            self.submit("stopped", "code", failure)
            self.assertEqual(self.ssh.call_count, 2)

    def test_result_must_agree_with_run_and_be_complete(self):
        evidence = {"result": result(), "answer": ANSWER, "skills": []}
        for bad in (reply(evidence, code=1), reply(dict(evidence, result=result(job=NEXT))),
                    reply(dict(evidence, answer="  ")), reply(dict(evidence, answer="UPSTREAM_ERROR")),
                    reply(dict(evidence, answer="password=example"))):
            self.submit("unverified_result", "code", reply(result()), bad)
            self.assertEqual(self.ssh.call_count, 3)
        self.submit("unconfirmed_do_not_resend", "code", reply(result()), subprocess.TimeoutExpired("ssh", 25))
        self.assertEqual(self.ssh.call_count, 3)

    def test_probe_cannot_echo_arbitrary_logs_as_skill_names(self):
        for skills in ([RAW], ["data-quality", RAW], {"data-quality": RAW}, [{"output": RAW}], RAW):
            with self.subTest(skills=skills):
                evidence = {"result": result(), "answer": ANSWER, "skills": skills}
                self.submit("unverified_result", "code", reply(result()), reply(evidence))
                self.assertEqual(self.ssh.call_count, 3)

    def test_output_created_during_run_is_preserved(self):
        def responses():
            yield reply(HELP)
            yield reply(result())
            self.output.write_bytes(b"other task")
            yield reply({"result": result(), "answer": ANSWER, "skills": []})

        self.ssh.side_effect = responses()
        self.invoke("output_failed", "--role", "code", "--apply", "--cleared-public",
                    "--output", str(self.output))
        self.assertEqual(self.ssh.call_args_list[1].kwargs["input"], BRIEF.encode())
        self.assertEqual(self.output.read_bytes(), b"other task")


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.job = self.root / JOB
        self.job.mkdir()
        self.start = {"type": "step_start"}
        self.text = {"type": "text", "part": {"text": ANSWER.strip()}}
        self.stop = {"type": "step_finish", "part": {"reason": "stop"}}
        (self.job / "result.json").write_text(json.dumps(result()), encoding="utf-8")
        (self.job / "answer.txt").write_text(ANSWER, encoding="utf-8")
        (self.job / "stderr.log").write_text(RAW, encoding="utf-8")
        self.events(self.start, self.text, self.stop)

    def events(self, *events):
        lines = (json.dumps(event, ensure_ascii=False) for event in events)
        (self.job / "events.jsonl").write_text("\n".join(lines), encoding="utf-8")

    def tool(self, tool="skill", status="completed", name="data-quality"):
        state = {"input": {"name": name}, "status": status, "output": RAW}
        return {"type": "tool_use", "part": {"tool": tool, "state": state}}

    def test_only_final_text_and_skill_names_returned(self):
        self.events(self.start, {"type": "text", "part": {"text": RAW}}, self.tool(),
                    {"type": "step_finish", "part": {"reason": "tool-calls"}},
                    self.start, self.text, self.stop)
        self.assertEqual(amd_result.collect(self.root, JOB),
                         {"result": result(), "answer": ANSWER, "skills": ["data-quality"]})

    def test_literal_unicode_line_separator_does_not_split_jsonl_event(self):
        answer = "合成数据\u2028剩余 92 行。"
        (self.job / "answer.txt").write_text(answer, encoding="utf-8")
        self.events(self.start, {"type": "text", "part": {"text": answer}}, self.stop)
        self.assertEqual(amd_result.collect(self.root, JOB)["answer"], answer)

    def test_job_identity_and_run_success_required(self):
        for job in ("../" + JOB, JOB + "/..", JOB + " extra"):
            with self.assertRaises(ValueError):
                amd_result.collect(self.root, job)
        for row in (result(job=NEXT), result(mode="smoke"), result(passed=False),
                    result(http=[]), result(http=[200, 429]), result(finish="length"),
                    result(exit=1), result(exit=False), result(error="timeout"), result(log=RAW)):
            with self.subTest(row=row), self.assertRaises(ValueError):
                (self.job / "result.json").write_text(json.dumps(row), encoding="utf-8")
                amd_result.collect(self.root, JOB)

    def test_oversized_answer_or_unexpected_hard_link_fails_closed(self):
        path = self.job / "answer.txt"
        path.write_bytes(ANSWER.encode() + b" " * 131072)
        with self.assertRaises(ValueError):
            amd_result.collect(self.root, JOB)
        path.write_text(ANSWER, encoding="utf-8")
        (self.root / "another-job-answer.txt").hardlink_to(path)
        with self.assertRaises(ValueError):
            amd_result.collect(self.root, JOB)

    def test_incomplete_events_wrong_answer_and_disallowed_tools(self):
        start, text, stop = self.start, self.text, self.stop
        for events in ((text, stop), (start, text), (start, stop), (start, text, stop, text),
                       (start, text, stop, self.tool()), (start, text, stop, stop),
                       (start, text, stop, start, text, stop),
                       (start, text, {"type": "step_finish", "part": {"reason": "length"}}),
                       (start, {"type": "text", "part": {"text": RAW}}, stop),
                       (start, {"type": "error"}, text, stop),
                       (start, self.tool(tool="shell"), text, stop),
                       (start, self.tool(name="other"), text, stop),
                       (start, self.tool(status="error"), text, stop)):
            with self.subTest(events=events), self.assertRaises(ValueError):
                self.events(*events)
                amd_result.collect(self.root, JOB)


if __name__ == "__main__":
    unittest.main()
