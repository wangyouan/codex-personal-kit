"""Exercise preflight with disposable modules, without audio, GPU, or a model."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/audio-transcribe-archive/scripts/transcribe.py"


class AudioPreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = self.root / "test 模型"
        self.model.mkdir()
        for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.json"):
            (self.model / name).write_bytes(b"{}")
        shutil.copyfile(SCRIPT, self.root / SCRIPT.name)

    def modules(self, folder):
        for name in ("av", "faster_whisper", "ctranslate2"):
            (folder / f"{name}.py").write_text(
                "__version__ = 'fixture'\ndef get_cuda_device_count(): return 0\n",
                encoding="utf-8",
            )

    def check(self, *args, mode="--check"):
        env = dict(os.environ, TEMP=str(self.root), TMP=str(self.root), TMPDIR=str(self.root))
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-E", "-S", SCRIPT.name,
             mode, "--model", self.model.name, "--output-dir", "unused", *args],
            cwd=self.root, env=env, capture_output=True, encoding="utf-8", timeout=15,
        )
        self.assertFalse((self.root / "unused").exists())
        return result

    def test_reports_all_missing_or_empty_inputs(self):
        (self.model / "model.bin").write_bytes(b"")
        (self.model / "tokenizer.json").unlink()
        result = self.check("--libs", "not-here")
        self.assertEqual(result.returncode, 2)
        for text in ("model.bin", "tokenizer.json", "not-here", "av", "faster_whisper", "ctranslate2"):
            self.assertIn(text, result.stderr)

    def test_cpu_environment_does_not_require_temp_packages_or_cuda(self):
        self.modules(self.root)
        result = self.check("--device", "cpu")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["device"], "cpu")
        self.assertIsNone(report["cuda_devices"])
        self.assertEqual(report["ctranslate2"], "fixture")
        self.assertEqual(self.check("--device", "cpu", "--libs", "not-here").returncode, 2)

    def test_runtime_check_skips_model_and_ignores_stale_temp_modules(self):
        self.modules(self.root)
        stale = self.root / "lv-audio-libs"
        stale.mkdir()
        (stale / "av.py").write_text("raise ImportError('stale')", encoding="utf-8")
        (self.model / "model.bin").unlink()
        result = self.check("--device", "cpu", mode="--check-runtime")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(json.loads(result.stdout)["model"])
        self.assertIn("model.bin", self.check("--device", "cpu").stderr)
        forced = self.check("--device", "cpu", "--libs", str(stale), mode="--check-runtime")
        self.assertEqual(forced.returncode, 2)
        self.assertIn("stale", forced.stderr)

    def test_target_libs_and_no_implicit_cpu_fallback(self):
        libs = self.root / "test libs"
        libs.mkdir()
        self.modules(libs)
        result = self.check("--libs", libs.name)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--device cpu", result.stderr)
        self.assertEqual(self.check("--libs", libs.name, "--device", "cpu").returncode, 0)


if __name__ == "__main__":
    unittest.main()
