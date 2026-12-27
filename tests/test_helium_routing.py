"""Exercise the public Helium routes with local protocol fixtures only."""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import cli_workers
    import delegate
finally:
    sys.path.pop(0)


def events(model, error=None):
    result = ({"status": "ERROR", "error": {"code": error}} if error
              else {"status": "SUCCESS", "response": "NA,0,2", "num_turns": 1})
    return int(bool(error)), "\n".join(json.dumps(e) for e in (
        {"event": "init", "init": {"model": model}},
        {"event": "result", "result": result},
    ))


class HeliumRouting(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(delegate, "PREFERENCES", Path(tmp) / "preferences.json"))
        # Exercise an existing Helium-first machine independently of portable defaults.
        delegate.PREFERENCES.write_text(json.dumps({"public": {
            "execute": ["agy-helium", "xmu-m4", "codebuddy"],
            "extract": ["agy-helium-low", "agy-helium-medium", "xmu-glm"],
            "organize": ["agy-helium-medium", "agy-helium", "xmu-glm"],
        }}), encoding="utf-8")
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(delegate, "_brief", return_value="Extract A, B and C."))
        self.run = self.enterContext(patch.object(cli_workers, "_run"))
        self.text = self.enterContext(patch.object(delegate, "request_text", return_value={"text": "NA,0,2"}))
        for method in ("read_quota", "read_xmu_models"):
            self.enterContext(patch.object(delegate, method, side_effect=AssertionError("preflight")))

    def dispatch(self, role, providers=None):
        args = ["--role", role, "--apply"]
        if providers:
            args += ["--scope", "approved", "--providers", providers]
        else:
            args += ["--scope", "public"]
        out = StringIO()
        with redirect_stdout(out):
            delegate.main(args)
        report = json.loads(out.getvalue())
        return [(r["provider"], r["status"]) for r in report["routes"]]

    def test_quota_skips_shared_pool_and_does_not_persist(self):
        for role, first, second in (("extract", "agy-helium-low", "agy-helium-medium"),
                                    ("organize", "agy-helium-medium", "agy-helium")):
            with self.subTest(role=role):
                self.run.reset_mock()
                self.text.reset_mock()
                model = delegate.MODELS[first]
                self.run.side_effect = [events(model, "quota_exceeded"), events(model)]
                self.assertEqual(self.dispatch(role), [(first, "quota"), (second, "skipped_quota"),
                                                       ("xmu-glm", "success")])
                self.run.assert_called_once()
                self.text.assert_called_once()
                self.assertEqual(self.dispatch(role), [(first, "success")])
                self.assertEqual(self.run.call_count, 2)

    def test_rate_limit_uses_next_level_without_an_extra_generation(self):
        self.run.side_effect = [events("gemini-helium-low", 429), events("gemini-helium-medium")]
        self.assertEqual(self.dispatch("extract"), [("agy-helium-low", "rate_limited"),
                                                   ("agy-helium-medium", "success")])
        self.assertEqual(self.run.call_count, 2)
        self.text.assert_not_called()

    def test_no_permission_expansion_at_end_of_list_or_on_timeout(self):
        self.run.side_effect = [events("gemini-helium-high", "quota_exhausted"), RuntimeError("timeout")]
        self.assertEqual(self.dispatch("execute", "agy-helium,agy-neon"),
                         [("agy-helium", "quota"), ("agy-neon", "skipped_quota")])
        self.assertEqual(self.dispatch("execute"), [("agy-helium", "timeout")])
        self.assertEqual(self.run.call_count, 2)
        self.text.assert_not_called()

    def test_every_public_role_stays_on_authorized_models(self):
        for role, order in delegate.PUBLIC.items():
            with self.subTest(role=role):
                self.assertTrue(order)
                self.assertFalse(set(order) & delegate.PERSONAL.keys())
                self.assertNotIn("codebuddy-free", order)
                if role != "bulk":
                    self.assertFalse(any("flash" in delegate.MODELS[p] for p in order))
                self.assertTrue(all("sol" not in delegate.MODELS[p].split("-") for p in order))
