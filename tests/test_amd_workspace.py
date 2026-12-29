"""Offline CLI contract for the public-copy AMD workspace launcher."""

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
    import amd_workspace
    import delegate
finally:
    sys.path.pop(0)

HELP = b"wyaamd-server001\nusage: amd-oc workspace --cleared-public\n"
JOB = "ws-0123456789abcdef"
PRIOR = "ws-aaaaaaaaaaaaaaaa"
FREE_ONLY = "--scnet-free-only"
PROMPT = "合成任务\n核对算式 $(literal)"
ANSWER = "已修正合成算式。"
LOG = "synthetic-log-body"
RAW = "untrusted-remote-output"
DIFF = ("diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n"
        "@@ -1 +1 @@\n-print(35)\n+print(37)\n")


def request(**fields):
    return dict({"project": "demo", "mode": "agent", "model": "mm-m4", "long": False,
                 "prompt": PROMPT, "files": {"src/a.py": "print(35)\n", "logs/x.log": LOG}}, **fields)


def result(**fields):
    return dict({"status": "success", "passed": True, "job": JOB, "project": "demo",
                 "mode": "agent", "model": "mm-m4", "tools": ["read", "edit"], "steps": 4,
                 "answer": ANSWER, "patch": DIFF}, **fields)


def encode(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def reply(body, code=0):
    data = body if isinstance(body, bytes) else encode(body)
    return subprocess.CompletedProcess(["ssh"], code, data, RAW.encode())


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = self.root / "local request.json"
        self.source.write_bytes(encode(request()))
        self.output = self.root / "new answer.json"
        self.pref = self.root / "test-policy.json"
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(delegate, "PREFERENCES", self.pref))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("no network")))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("no child processes")))
        self.ssh = self.enterContext(patch.object(subprocess, "run", side_effect=[]))
        self.stdin = self.enterContext(TextIOWrapper(BytesIO(encode(request())), encoding="utf-8"))
        self.enterContext(patch.object(sys, "stdin", self.stdin))
        self.apply = ("--apply", "--cleared-public", "--input", str(self.source),
                      "--output", str(self.output))

    def invoke(self, expected, *args):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = amd_workspace.main(list(args))
        report = json.loads(output.getvalue())
        if expected is None:
            self.assertEqual(code, 1, report)
            self.assertNotIn(report["status"], ("preview", "checked", "success"))
        else:
            self.assertEqual(code, 0, report)
            self.assertEqual(report["status"], expected)
        for hidden in ("合成任务", "$(literal)", "print(35)", "print(37)", LOG, ANSWER, RAW,
                       self.source.name, self.output.name, str(self.root)):
            self.assertNotIn(hidden, str(report))
        return report

    def reject_local(self, body):
        self.source.write_bytes(body if isinstance(body, bytes) else encode(body))
        self.invoke(None, *self.apply)
        self.ssh.assert_not_called()
        self.assertFalse(self.output.exists())

    def submit(self, response, *flags, success=False):
        self.ssh.reset_mock()
        self.ssh.side_effect = [reply(HELP), response]
        report = self.invoke("success" if success else None, *self.apply, *flags)
        self.assertEqual(self.ssh.call_count, 2)
        if not success:
            self.assertFalse(self.output.exists())
        return report

    def test_preview_is_offline_redacted_and_validates_request(self):
        self.source.write_bytes(encode({"project": "demo", "prompt": PROMPT}))
        report = self.invoke("preview", "--input", str(self.source))
        self.assertEqual(report["model"], "mm-m4")
        self.invoke("preview", "--input", "-", "--output", str(self.output))
        self.source.write_bytes(encode(request(prompt="password=synthetic")))
        self.invoke(None, "--input", str(self.source))
        self.ssh.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_public_clearance_and_unused_destination_required_before_ssh(self):
        self.invoke(None, "--apply", "--output", str(self.output), "--input", str(self.source))
        self.invoke(None, "--apply", "--cleared-public", "--input", str(self.source))
        self.output.write_bytes(b"other task")
        self.invoke(None, *self.apply)
        self.assertEqual(self.output.read_bytes(), b"other task")
        self.ssh.assert_not_called()

    def test_disabled_candidates_invalid_preferences_and_nested_worker(self):
        for model, provider in (("mm-m4", "xmu-m4"), ("glm-5.4", "xmu-glm")):
            self.pref.write_bytes(encode({"disabled": [provider]}))
            self.reject_local(request(model=model))
        self.pref.write_bytes(b"{")
        self.reject_local(request())
        self.pref.write_bytes(b"{}")
        os.environ["RESEARCH_WORKER"] = "1"
        self.reject_local(request())
        self.invoke(None, "--check")
        self.ssh.assert_not_called()

    def test_scnet_model_and_free_only_flag_must_match_before_ssh(self):
        default = request()
        del default["model"]
        for body, flags in ((default, (FREE_ONLY,)), (request(), (FREE_ONLY,)),
                            (request(model="glm-5.4"), (FREE_ONLY,)), (request(model="SCNet-Max"), ())):
            with self.subTest(model=body.get("model"), flags=flags):
                self.source.write_bytes(encode(body))
                report = self.invoke(None, *self.apply, *flags)
                self.assertEqual(report["status"], "model_and_free_only_mismatch")
                self.ssh.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_scnet_explicit_selection_uses_public_clearance_and_exact_model(self):
        body = request(model="SCNet-Max")
        self.source.write_bytes(encode(body))
        report = self.invoke(None, "--apply", FREE_ONLY, "--input", str(self.source), "--output", str(self.output))
        self.assertEqual(report["status"], "public_clearance_required")
        preview = self.invoke("preview", FREE_ONLY, "--input", str(self.source))
        self.assertEqual((preview["platform"], preview["model"]), ("scnet", "SCNet-Max"))
        self.ssh.assert_not_called()
        self.submit(reply(result(model="SCNet-Pro")), FREE_ONLY)
        report = self.submit(reply(result(model="SCNet-Max")), FREE_ONLY, success=True)
        self.assertEqual((report["provider"], report["model"]), ("scnet-max", "SCNet-Max"))
        self.assertEqual(json.loads(self.ssh.call_args.kwargs["input"]), body)

    def test_scnet_grant_auth_and_service_failures_never_retry_or_switch_model(self):
        body = request(model="SCNet-Max")
        self.source.write_bytes(encode(body))
        # Expiry and insufficient remaining credit share one server error.
        safe = ("free-grant-blocked", "free-grant-missing", "unsafe-grant", "request-refused")
        for reason in (*safe, "http_401", "http_403", "http_402", "http_429", "http_503", "upstream"):
            with self.subTest(reason=reason):
                failure = {"status": "failed", "passed": False, "error": reason, "raw_extra": RAW}
                report = self.submit(reply(failure, code=1), FREE_ONLY)
                self.assertEqual(report["status"], "stopped_do_not_resend")
                self.assertEqual(report.get("reason"), reason if reason in safe else None)
                self.assertNotIn("raw_extra", report)
                check, run = self.ssh.call_args_list
                self.assertEqual(check.kwargs["input"], b"")
                self.assertEqual(json.loads(run.kwargs["input"]), body)
        for failure in (reply(b"429 " + RAW.encode(), code=1), subprocess.TimeoutExpired("ssh", 960)):
            with self.subTest(failure=failure):
                report = self.submit(failure, FREE_ONLY)
                self.assertEqual(report["status"], "unconfirmed_do_not_resend")
                self.assertEqual(json.loads(self.ssh.call_args.kwargs["input"]), body)

    def test_scnet_resume_requires_same_model_and_prior_job(self):
        body = request(model="SCNet-Max", resume=PRIOR)
        del body["files"]
        self.reject_local(body)
        mismatch = {"status": "failed", "passed": False, "error": "resume mismatch"}
        report = self.submit(reply(mismatch, code=1), FREE_ONLY)
        self.assertEqual(report["reason"], "resume mismatch")
        self.submit(reply(result(model="mm-m4", resume=PRIOR)), FREE_ONLY)
        self.submit(reply(result(model="SCNet-Max", resume="ws-bbbbbbbbbbbbbbbb")), FREE_ONLY)
        self.submit(reply(result(model="SCNet-Max", resume=PRIOR)), FREE_ONLY, success=True)
        self.assertEqual(json.loads(self.ssh.call_args.kwargs["input"]), body)
        saved = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual((saved["model"], saved["resume"], saved["job"]), ("SCNet-Max", PRIOR, JOB))

    def test_only_verified_fields_survive_extra_remote_output(self):
        row = result(raw_extra={"events": [RAW], "stderr": RAW})
        report = self.submit(reply(row), success=True)
        saved = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(saved["answer"], ANSWER)
        self.assertNotIn("raw_extra", report)
        self.assertNotIn("raw_extra", saved)
        self.assertNotIn(RAW, str(saved))

    def test_reject_invalid_json_unknown_fields_and_unapproved_options(self):
        for raw in (b"\xff", b"[]", b"{", encode(request()) + b"\n{}",
                    b'{"project":"first",' + encode(request())[1:],
                    b'{"project":"demo","prompt":"ok","files":{"x.py":"a","x.py":"b"}}'):
            with self.subTest(raw=raw[:20]):
                self.reject_local(raw)
        for fields in ({"project": "../demo"}, {"project": "a" * 49}, {"mode": "run"},
                       {"model": "local"}, {"model": "kimi-k3.2-flash"}, {"model": "SCNet-Pro"},
                       {"long": 1}, {"scope": "private"}, {"prompt": "  "}, {"prompt": "x" * 64001},
                       {"files": ["src/"]}, {"files": {"x.py": None}}, {"resume": PRIOR}):
            with self.subTest(field=next(iter(fields))):
                self.reject_local(request(**fields))

    def test_reject_unsafe_paths_collisions_and_import_limits(self):
        for name in ("../x.py", "src/../x.py", "/x.py", r"C:\x.py", r"src\x.py", ".git/x.py",
                     "src/.env", "src/AGENTS.md", "credentials.txt", "raw/x.py", "data.db",
                     "data.dta", "data.csv", "src/", "a/" * 8 + "x.py"):
            with self.subTest(name=name):
                self.reject_local(request(files={name: "sample"}))
        for files in ({"x.py": "", "X.py": ""}, {"x.py": "", "X.py/y.py": ""},
                      {f"{i}.py": "" for i in range(65)}, {"x.py": "值" * 88000},
                      {f"{i}.py": "v" * 220000 for i in range(5)}):
            with self.subTest(count=len(files)):
                self.reject_local(request(files=files))

    def test_sensitive_prompt_and_file_body_blocked_before_ssh(self):
        for text in ("\0", "password=synthetic", "Authorization: Bearer example12345",
                     "private@example.org", "请核对WRDS数据", "来自CSMAR的记录",
                     r"D:\local\sample", "/home/user/example"):
            with self.subTest(text=text):
                self.reject_local(request(prompt=text))
                self.reject_local(request(files={"logs/x.log": text}))

    def test_check_never_reads_or_sends_request(self):
        self.ssh.side_effect = [reply(HELP)]
        self.invoke("checked", "--check")
        self.ssh.assert_called_once()
        self.assertEqual(self.stdin.buffer.tell(), 0)
        self.assertEqual(self.ssh.call_args.kwargs["input"], b"")
        self.assertIn("workspace --help", self.ssh.call_args.args[0][-1])

    def test_synthetic_data_placeholder_does_not_grant_server_paths(self):
        sample = request(prompt="示例 /data/example 仅作占位符",
                         files={"src/demo.py": "path = '/data/example/sample.txt'\n"})
        self.source.write_bytes(encode(sample))
        self.invoke("preview", "--input", str(self.source))
        for value in ("/data/exampleX", "/data/disk1/db", "/data/example/../disk1/d",
                      "/data/example/database/a", "/data/example/WRDS/a", "/data/example/ /data/disk2/test"):
            self.reject_local(request(files={"src/demo.py": value}))

    def test_workspace_relative_data_paths_do_not_authorize_private_sources(self):
        sample = request(prompt="检查 src/data/example.py 和 tests/data/cases.py",
                         files={"src/data/example.py": "path = 'fixtures/data/sample.txt'\n",
                                "tests/data/cases.py": "# src/data/example.py\n"})
        self.source.write_bytes(encode(sample))
        self.invoke("preview", "--input", str(self.source))
        self.ssh.assert_not_called()
        for path in ("src/data/原始库/a", "src/data/database/a", "src/data/WRDS/a",
                     "不能读取/data/disk2/real.csv", "src/data/raw/a", "../data/sample.txt",
                     "/data/disk1/private.txt", "src/data/example.py 和 /data/disk1/sample.txt"):
            with self.subTest(path=path):
                self.reject_local(request(prompt=path))
                self.reject_local(request(files={"src/demo.py": f"path = '{path}'\n"}))

    def test_preflight_failure_never_sends_request(self):
        for failure in (reply(HELP, code=255), reply(b"other\n" + HELP),
                        reply(HELP.replace(b"workspace", b"run")),
                        reply(HELP.replace(b"--cleared-public", b"")),
                        PermissionError(RAW), subprocess.TimeoutExpired("ssh", 25)):
            with self.subTest(failure=failure):
                self.ssh.reset_mock()
                self.ssh.side_effect = [failure]
                self.invoke(None, *self.apply)
                self.ssh.assert_called_once()
                self.assertEqual(self.ssh.call_args.kwargs["input"], b"")
                self.assertFalse(self.output.exists())

    def test_fixed_ssh_commands_single_line_stdin_and_verified_local_result(self):
        self.ssh.side_effect = [reply(HELP), reply(result())]
        self.invoke("success", "--apply", "--cleared-public", "--input", "-", "--output", str(self.output))
        check, run = self.ssh.call_args_list
        for call in (check, run):
            argv = call.args[0]
            self.assertIn("StrictHostKeyChecking=yes", argv)
            self.assertIn("BatchMode=yes", argv)
            self.assertIn("user@172.16.10.68", argv)
            self.assertIn("wyaamd-server001", argv[-1])
            for hidden in ("demo", "src/a.py", "$(literal)", str(self.root)):
                self.assertNotIn(hidden, str(argv))
            self.assertEqual(call.kwargs["stderr"], subprocess.DEVNULL)
        self.assertEqual(check.kwargs["input"], b"")
        self.assertTrue(run.args[0][-1].endswith("/home/user/.local/bin/amd-oc workspace --cleared-public"))
        self.assertEqual(run.kwargs["timeout"], 960)
        wire = run.kwargs["input"]
        self.assertEqual(len(wire.splitlines()), 1)
        self.assertEqual(json.loads(wire.decode("utf-8")), request())
        saved = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual((saved["job"], saved["answer"], saved["patch"]), (JOB, ANSWER, DIFF))
        self.assertNotIn(RAW, str(saved))

    def test_resume_uses_prior_job_only_and_does_not_reimport_files(self):
        body = request(model="glm-5.4", resume=PRIOR, long=True)
        del body["files"]
        for prior in ("", "../" + PRIOR, PRIOR.upper(), PRIOR + "f"):
            self.reject_local(dict(body, resume=prior))
        self.source.write_bytes(encode(body))
        self.submit(reply(result(model="glm-5.4", resume="ws-bbbbbbbbbbbbbbbb")))
        self.submit(reply(result(model="glm-5.4", resume=PRIOR, job=PRIOR)))
        self.submit(reply(result(model="glm-5.4", resume=PRIOR)), success=True)
        self.assertEqual(json.loads(self.ssh.call_args.kwargs["input"]), body)

    def test_diagnose_requires_read_only_result(self):
        self.source.write_bytes(encode(request(mode="diagnose")))
        clean = result(mode="diagnose", patch="", tools=["glob", "grep", "read"])
        self.submit(reply(dict(clean, patch=DIFF)))
        self.submit(reply(dict(clean, tools=["read", "edit"])))
        self.submit(reply(dict(clean, tools=["shell"], tests=[{"command": "amd-test check src/a.py", "exit": 0}])))
        self.submit(reply(clean), success=True)

    def test_shell_requires_one_bounded_command_record_per_invocation(self):
        check = {"command": "amd-test check src/a.py", "exit": 0}
        test = {"command": "amd-test test src/a.py", "exit": 0}
        row = result(tools=["read", "edit", "shell"])
        self.submit(reply(row))
        self.submit(reply(result(tests=[check])))
        for tests in ([], [check, test], [dict(test, exit=False)], [dict(test, exit=1)],
                      [dict(test, command="python src/a.py")], [dict(test, command="amd-test test ../x.py")],
                      [dict(test, command="amd-test test logs/x.py")],
                      [dict(test, command="amd-test check src/a.py && echo extra")]):
            with self.subTest(tests=tests):
                self.submit(reply(dict(row, tests=tests)))

    def test_last_exit_must_pass_for_each_distinct_command(self):
        check = {"command": "amd-test check src/a.py", "exit": 0}
        test = {"command": "amd-test test src/a.py", "exit": 0}
        failed = dict(check, exit=1)
        other_file = dict(check, command="amd-test check src/b.py")
        self.source.write_bytes(encode(request(files={"src/a.py": "print(35)\n", "src/b.py": "pass\n"})))
        for tests in ([failed, test], [failed, other_file], [check, failed, test]):
            with self.subTest(tests=tests):
                self.submit(reply(result(tools=["read", "edit"] + ["shell"] * len(tests), tests=tests)))
        tests = [failed, test, check]
        self.submit(reply(result(tools=["read", "shell", "edit", "shell", "shell"],
                                 tests=tests, steps=6, exit=0, resume="")), success=True)
        self.assertEqual(json.loads(self.output.read_text(encoding="utf-8"))["tests"], tests)

    def test_chinese_shell_paths_allow_only_safe_relative_python_files(self):
        self.source.write_bytes(encode(request(files={"示例/核对_数字.py": "pass\n"})))
        for path in ("示例/核对 数字.py", "示例/核对;数字.py", "示例/../核对.py", "/示例/核对.py"):
            with self.subTest(path=path):
                tests = [{"command": "amd-test check " + path, "exit": 0}]
                self.submit(reply(result(tools=["shell"], tests=tests, patch="")))
        tests = [{"command": f"amd-test {action} 示例/核对_数字.py", "exit": 0}
                 for action in ("check", "test")]
        self.submit(reply(result(tools=["shell", "shell"], tests=tests, patch="")), success=True)
        self.assertEqual(json.loads(self.output.read_text(encoding="utf-8"))["tests"], tests)

    def test_no_resubmission_or_save_after_ambiguous_or_failed_execution(self):
        for failure in (subprocess.TimeoutExpired("ssh", 960, output=RAW.encode()), PermissionError(RAW),
                        reply(result(), code=1), reply(RAW.encode()), reply(b"\xff"),
                        reply(encode(result()) + b"\n" + encode(result())),
                        reply(b'{"passed":false,' + encode(result())[1:])):
            with self.subTest(failure=failure):
                self.submit(failure)

    def test_result_must_match_identity_model_and_success_contract(self):
        for fields in ({"status": "failed"}, {"passed": False}, {"passed": 1}, {"project": "other"},
                       {"job": "../" + JOB}, {"job": JOB.upper()}, {"mode": "diagnose"},
                       {"model": "glm-5.4"}, {"model": "SCNet-Max"}, {"answer": " "},
                       {"answer": "password=synthetic"}, {"tools": [RAW]}, {"steps": True},
                       {"steps": -1}, {"steps": 26}, {"tools": ["read"] * 65}, {"exit": 1},
                       {"patch": None}):
            with self.subTest(fields=fields):
                self.submit(reply(result(**fields)))

    def test_reject_unsafe_patch_headers_targets_and_content(self):
        for body in (DIFF.replace("src/a.py", "../x.py"), DIFF.replace("src/a.py", "logs/x.py"),
                     DIFF.replace("src/a.py", "x.log"), DIFF.replace("src/a.py", ".git/x.py"),
                     DIFF.replace("+++ b/src/a.py", "+++ b/../x.py"),
                     DIFF.replace("--- a/src/a.py", "--- a/../x.py"),
                     DIFF + DIFF.replace("src/a.py", "private/x.py"),
                     DIFF.replace("print(37)", "password=synthetic")):
            with self.subTest(body=body):
                self.submit(reply(result(patch=body)))

    def test_output_created_during_run_is_preserved(self):
        def responses():
            yield reply(HELP)
            self.output.write_bytes(b"other task")
            yield reply(result())

        self.ssh.side_effect = responses()
        self.invoke(None, *self.apply)
        self.assertEqual(self.ssh.call_count, 2)
        self.assertEqual(self.output.read_bytes(), b"other task")


if __name__ == "__main__":
    unittest.main()
