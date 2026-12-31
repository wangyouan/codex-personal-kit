"""Validate the published examples against the MCP and controller, offline."""
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/research-orchestrator"
with patch.object(sys, "path", [str(ROOT / "scripts/oc_mcp"), str(SKILL / "scripts"), *sys.path]):
    import runtime
    import service


class GuideContract(unittest.TestCase):
    def test_example_inputs_are_distinct_and_accepted(self):
        guide = (SKILL / "references/opencode-mcp.md").read_text("utf-8")
        examples = [json.loads(s) for s in re.findall(r"```json\n(.*?)\n```", guide, re.S)]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "state").mkdir()
            broker = service.Broker(root, {"owner": "test-fixture"})
            schema = next(t["inputSchema"] for t in broker.tools() if t["name"] == "public_brief")
        properties = schema["properties"]
        self.assertEqual({obj["provider"] for obj in examples}, set(properties["provider"]["enum"]))
        self.assertEqual(len({obj["job_id"].lower() for obj in examples}), len(examples))
        with patch.object(runtime.provider.oc.delegate, "_preferences", return_value=({}, set())), \
                patch.object(runtime.provider.oc, "dispatch", side_effect=AssertionError) as execute:
            for obj in examples:
                self.assertTrue(set(schema["required"]) <= obj.keys() <= properties.keys())
                self.assertIn(obj["material"], properties["material"]["enum"])
                _, _, p, task, brief, prior, expected = runtime.request("public_brief", obj)
                self.assertIsNone(expected)
                info = runtime.provider.preview(p, task, brief, prior)
                self.assertEqual(info["status"], "preview")
                self.assertEqual(info["model"], runtime.PUBLIC_MODELS[p])
            execute.assert_not_called()
