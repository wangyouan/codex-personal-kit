"""Offline checker tests. Set FORMAL_ECON_DIR to exercise a real Lean toolchain."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures/formalecon"
HELPER = HERE.parent / "skills/formal-econ-lean/scripts/verify.py"
spec = importlib.util.spec_from_file_location("formal_checker", HELPER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class Checker(unittest.TestCase):
    def test_exact_dependency_list(self):
        self.assertEqual(checker.audit("'A.p' does not depend on any axioms", "A.p"), [])
        self.assertEqual(checker.audit("'A.p' depends on axioms: [propext,\n Quot.sound]", "A.p"),
                         ["Quot.sound", "propext"])
        for bad in ("sorryAx", "extra", "Lean.ofReduceBool"):
            with self.assertRaises(ValueError):
                checker.audit(f"'A.p' depends on axioms: [propext, {bad}]", "A.p")

    def test_missing_duplicate_and_different_declaration(self):
        good = "'A.p' does not depend on any axioms"
        for output in ("", good + "\n" + good, good.replace("A.p", "Axp")):
            with self.assertRaises(ValueError):
                checker.audit(output, "A.p")

    def test_no_commands_in_identifiers(self):
        for name in ("", "a b", "t\n#eval 1", "A..B", "X --", "p\n"):
            with self.assertRaises(ValueError):
                checker.probe(name)

    def test_incomplete_external_installation(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            checker.checkout(tmp)


@unittest.skipUnless(os.environ.get("FORMAL_ECON_DIR"), "Optional local Lean installation")
class LeanIntegration(unittest.TestCase):
    def invoke(self, path, *names):
        args = [sys.executable, "-B", "-X", "utf8", str(HELPER), "--source", str(path)]
        for name in names:
            args.extend(["--decl", name])
        result = subprocess.run(args, capture_output=True, encoding="utf-8", timeout=280)
        return result, json.loads(result.stdout)

    def test_credit_counterexample_and_repair_windows_newlines(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "credit.lean"
            src = (FIXTURES / "Credit.lean").read_text(encoding="utf-8")
            path.write_bytes(src.replace("\n", "\r\n").encode("utf-8-sig"))
            result, data = self.invoke(path, "Credit.counterexample", "Credit.increase_iff")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(data["status"], "declarations_checked")
            self.assertEqual(data["axioms"]["Credit.counterexample"], [])
            self.assertIn("Credit.increase_iff", data["axioms"])

    def test_untrusted_dependencies_and_non_theorem(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.lean"
            for source, cause in (
                ("theorem t : False := by sorry", "sorryAx"),
                ("axiom extra : False\ntheorem t : False := extra", "extra"),
                ("def t := 3", "expected theorem"),
            ):
                path.write_text("import Lean\n" + source + "\n", encoding="utf-8")
                result, data = self.invoke(path, "t")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(data["status"], "incomplete")
                self.assertIn(cause, data["reason"] + result.stderr)
