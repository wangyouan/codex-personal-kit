"""SCNet identities only constrain delegation. All inputs and providers are offline."""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"))
try:
    import delegate
finally:
    sys.path.pop(0)

IDS = ("scnet-max", "scnet-glm-flash")


class SCNetPriorTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.pref = Path(tmp) / "research-orchestrator.json"
        self.enterContext(patch.object(delegate, "PREFERENCES", self.pref))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        for fn in ("_diagnose", "_brief", "request_text", "request_cli"):
            self.enterContext(patch.object(delegate, fn, side_effect=AssertionError(fn)))

    def invoke(self, status, *args):
        output = StringIO()
        with redirect_stdout(output):
            code = delegate.main(list(args))
        result = json.loads(output.getvalue())
        self.assertEqual(result["status"], status, result)
        self.assertEqual(code, 0 if status in ("preview", "checked") else 1)
        return [r["provider"] for r in result.get("routes", [])]

    def test_disabled_ids_do_not_change_ordinary_routes(self):
        args = ("--scope", "public", "--role", "code")
        ordinary = self.invoke("preview", *args)
        self.pref.write_text(json.dumps({"disabled": IDS}), encoding="utf-8")
        self.assertEqual(delegate._preferences()[1], set(IDS))
        self.assertEqual(self.invoke("preview", *args), ordinary)
        for prior in IDS:
            self.assertEqual(delegate._platform(prior), "scnet")
            self.invoke("provider_disabled", "--providers", prior, "--apply")
        self.pref.write_text('{"disabled":["scnet-other"]}', encoding="utf-8")
        self.invoke("invalid_preferences", *args)

    def test_no_new_destination_catalog_fallback_or_authorization(self):
        with patch.object(delegate, "_diagnose"):
            self.assertTrue(set(IDS).isdisjoint(self.invoke("checked", "--check")))
        routine = self.pref.with_name("research-orchestrator.routine.json")
        for prior in IDS:
            self.assertNotIn(prior, delegate.MODELS)
            for order in delegate.PUBLIC.values():
                self.assertNotIn(prior, order)
            self.invoke("invalid_request", "--check", "--providers", prior)
            self.invoke("invalid_request", "--scope", "approved", "--providers", "ollama," + prior, "--apply")
            self.pref.write_text(json.dumps({"public": {"code": [prior]}}), encoding="utf-8")
            self.invoke("invalid_preferences", "--scope", "public", "--role", "code")
            self.pref.write_text("{}", encoding="utf-8")
            routine.write_text(json.dumps({"providers": [prior]}), encoding="utf-8")
            self.invoke("invalid_preferences", "--scope", "routine", "--apply")

    def test_unknown_family_prevents_claiming_independence(self):
        for role in delegate.REVIEW_ROLES:
            self.invoke("no_route", "--scope", "public", "--role", role,
                        "--independent-of", "codebuddy,scnet-max", "--apply")
        self.invoke("invalid_request", "--scope", "public", "--role", "review",
                    "--independent-of", "scnet-max,unknown")
        for prior in IDS:
            self.invoke("invalid_request", "--role", "writing", "--independent-of", prior)
            self.invoke("invalid_request", "--check", "--role", "review", "--independent-of", prior)

    def test_glm_prior_filters_primary_and_fallback_even_if_now_disabled(self):
        self.pref.write_text('{"disabled":["scnet-glm-flash"]}', encoding="utf-8")
        args = ("--role", "review", "--scope", "approved", "--providers",
                "xmu-glm,xmu-m4,codebuddy-glm,codebuddy-kimi,agy-neon", "--independent-of")
        self.assertEqual(self.invoke("preview", *args, "scnet-glm-flash"),
                         ["xmu-m4", "codebuddy-kimi", "agy-neon"])
        self.assertEqual(self.invoke("preview", *args, "scnet-glm-flash,codebuddy"),
                         ["agy-neon"])
        self.invoke("no_route", "--scope", "approved", "--role", "check", "--providers",
                    "codebuddy-glm,xmu-glm", "--independent-of", "scnet-glm-flash", "--apply")


if __name__ == "__main__":
    unittest.main()
