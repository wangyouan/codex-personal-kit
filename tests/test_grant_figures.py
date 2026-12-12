"""Exercise the installed-style diagram check on synthetic, non-project data."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/econ-fin-grants"


@unittest.skipUnless(importlib.util.find_spec("PIL"), "PNG checks need Pillow")
class FigureTests(unittest.TestCase):
    def test_offline_exports(self):
        from PIL import Image, PngImagePlugin
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "测试"
            drawio = base.with_suffix(".drawio")
            svg = base.with_suffix(".svg")
            png = base.with_suffix(".png")
            graph = """<mxfile><diagram><mxGraphModel><root>
            <mxCell id="0"/><mxCell id="1" parent="0"/>
            <mxCell id="a" parent="1" value="利率" vertex="1">
              <mxGeometry x="25" y="5" width="60" height="40" as="geometry"/></mxCell>
            <mxCell id="b" parent="1" value="投资" vertex="1">
              <mxGeometry x="25" y="85" width="60" height="40" as="geometry"/></mxCell>
            <mxCell id="e" parent="1" source="a" target="b" edge="1"/>
            </root></mxGraphModel></diagram></mxfile>"""
            drawio.write_text(graph, encoding="utf-8")
            svg.write_text("<svg><text>利率</text><text>投资</text></svg>", encoding="utf-8")
            image = Image.new("RGB", (100, 130))
            image.save(png)
            command = [sys.executable, "-B", "-X", "utf8", str(SKILL / "scripts/check_figure.py"), str(drawio)]
            clean = subprocess.run(command, check=True, capture_output=True)
            self.assertEqual(json.loads(clean.stdout)["findings"], [])
            drawio.write_text(graph.replace('target="b"', 'target="missing"'), encoding="utf-8")
            svg.write_text('<svg content="&lt;mxfile&gt;"><text>投资</text></svg>', encoding="utf-8")
            metadata = PngImagePlugin.PngInfo()
            metadata.add_text("mxGraphModel", "source", zip=True)
            image.save(png, pnginfo=metadata)
            bad = subprocess.run(command, capture_output=True)
            self.assertEqual(bad.returncode, 1)
            codes = {item["code"] for item in json.loads(bad.stdout)["findings"]}
            self.assertTrue({"E-DANGLING-END", "CHECK-PNG-SOURCE", "CHECK-SVG-SOURCE",
                             "CHECK-SVG-LABEL"}.issubset(codes), codes)


if __name__ == "__main__":
    unittest.main()
