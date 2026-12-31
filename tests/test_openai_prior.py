"""Offline checks for OpenAI prior identities and local channel blocks."""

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

CHANNELS = ("openai-astra", "openai-terra")
PRIORS = (*CHANNELS, "codex")


class OpenAIPriorTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.pref = Path(tmp) / "research-orchestrator.json"
        self.routine = self.pref.with_name("research-orchestrator.routine.json")
        self.enterContext(patch.object(delegate, "PREFERENCES", self.pref))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        for fn in ("_diagnose", "_brief", "request_text", "request_cli", "read_quota", "read_xmu_models"):
            self.enterContext(patch.object(delegate, fn, side_effect=AssertionError(fn)))

    def invoke(self, status, *args):
        output = StringIO()
        with redirect_stdout(output):
            code = delegate.main(list(args))
        result = json.loads(output.getvalue())
        self.assertEqual(result["status"], status, result)
        self.assertEqual(code, 0 if status == "preview" else 1)
        return [r["provider"] for r in result.get("routes", [])]

    def test_channels_can_be_disabled_but_codex_is_only_a_prior(self):
        args = ("--scope", "public", "--role", "code")
        ordinary = self.invoke("preview", *args)
        for channel in CHANNELS:
            self.pref.write_text(json.dumps({"disabled": [channel]}), encoding="utf-8")
            self.assertEqual(delegate._preferences()[1], {channel})
            self.assertEqual(self.invoke("preview", *args), ordinary)
            self.invoke("provider_disabled", "--providers", channel, "--apply")
        for bad in ("codex", "openai", "openai-other"):
            self.pref.write_text(json.dumps({"disabled": [bad]}), encoding="utf-8")
            self.invoke("invalid_preferences", *args)

    def test_no_destination_fallback_or_authorization(self):
        self.assertTrue(set(PRIORS).isdisjoint(delegate.MODELS))
        for order in delegate.PUBLIC.values():
            self.assertTrue(set(PRIORS).isdisjoint(order))
        for prior in PRIORS:
            with self.subTest(prior=prior):
                for providers in (prior, "ollama," + prior):
                    self.invoke("invalid_request", "--scope", "approved", "--providers", providers, "--apply")
                self.pref.write_text(json.dumps({"public": {"code": [prior]}}), encoding="utf-8")
                self.invoke("invalid_preferences", "--scope", "public", "--role", "code")
                self.pref.write_text("{}", encoding="utf-8")
                self.routine.write_text(json.dumps({"providers": [prior]}), encoding="utf-8")
                self.invoke("invalid_preferences", "--scope", "routine", "--apply")

    def test_same_family_rejected_on_other_platforms_including_fallbacks(self):
        # Simulate two independent transports offering GPT without adding either to the router.
        self.pref.write_text(json.dumps({"disabled": CHANNELS}), encoding="utf-8")
        with patch.dict(delegate.MODELS, {"xmu-m4": "gpt-synthetic-a", "agy-neon": "gpt-synthetic-b"}):
            for prior in PRIORS:
                self.assertEqual(delegate._platform(prior), "openai")
                self.assertEqual(delegate._model_family(prior), "gpt")
                for role in delegate.REVIEW_ROLES:
                    with self.subTest(prior=prior, role=role):
                        args = ("--scope", "approved", "--role", role, "--independent-of", prior, "--providers")
                        self.assertEqual(self.invoke("preview", *args, "xmu-m4,ollama,agy-neon"), ["ollama"])
                        self.invoke("no_route", *args, "xmu-m4,agy-neon", "--apply")

    def test_mixed_priors_preserve_consent_and_review_restrictions(self):
        self.pref.write_text(json.dumps({"public": {"check": ["xmu-m4", "xmu-glm", "agy-helium"]},
                                         "disabled": ["openai-terra", "xmu-m4"]}), encoding="utf-8")
        self.routine.write_text('{"providers":["xmu-m4","xmu-glm"]}', encoding="utf-8")
        args = ("--scope", "routine", "--role", "check", "--independent-of")
        self.assertEqual(self.invoke("preview", *args, "codex,openai-astra,openai-terra"), ["xmu-glm"])
        for other in ("scnet-max", "scnet-glm-flash", "xmu-m4"):
            self.invoke("no_route", *args, "openai-terra," + other, "--apply")
        self.invoke("scope_denied", *args, "codex", "--providers", "agy-helium", "--apply")
        self.invoke("invalid_request", *args, "openai-astra,unknown")
        for prior in PRIORS:
            self.invoke("invalid_request", "--role", "writing", "--independent-of", prior)


if __name__ == "__main__":
    unittest.main()
