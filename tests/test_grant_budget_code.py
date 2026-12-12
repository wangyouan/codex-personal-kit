"""Offline checks for the grant budget and application code commands."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


MODULES = Path(__file__).resolve().parents[1] / "skills/econ-fin-grants/modules"


class GrantTools(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)

    def invoke(self, script, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", MODULES / script, *args],
            cwd=self.work, capture_output=True, encoding="utf-8",
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        return result.stderr

    def test_budget_reconciles_before_writing(self):
        run = self.invoke("budget/scripts/init_budget_run.py", "--workdir", self.work,
                          "--total-budget-wan", "10")
        path = Path(run["spec_path"])
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec["meta"].update(budget_scope="total", direct_costs_total_wan=8, indirect_costs_wan=2)
        for key, section in spec["sections"].items():
            amount = 8 if key == "business" else 0
            section["amount_wan"] = spec["budget"][key + "_wan"] = amount
        spec["sections"]["business"]["paragraphs"] = ["样本数据两批，每批四万元。"]
        spec["evidence"]["line_items"] = [
            dict(section="business", task="调研", source="报价单", quantity=2, unit_price_wan=3)
        ]
        command = ("budget/scripts/render_budget_project.py", "--spec", path, "--skip-compile")
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.assertIn("分项测算", self.invoke(*command, success=False))
        self.assertFalse((self.work / "budget_output").exists())
        spec["evidence"]["line_items"][0]["unit_price_wan"] = 4
        path.write_text(json.dumps(spec), encoding="utf-8")
        result = self.invoke(*command)
        self.assertFalse(result["pdf_generated"])
        output = Path(result["output_dir"])
        self.assertTrue((output / "budget.tex").is_file())
        self.assertIn("样本数据两批", (output / "extraTex/1.2.业务费.tex").read_text(encoding="utf-8"))

    def test_ranking_distinguishes_requested_year_from_catalog(self):
        proposal = self.work / "申请书.tex"
        text = "公司金融研究，考察企业融资约束如何影响资本结构、财务管理和投资决策，讨论信贷供给与银行关系。"
        proposal.write_text(text, encoding="utf-8")
        result = self.invoke("code/scripts/nsfc_code_rank.py", "--input", proposal,
                             "--prefix", "G", "--year", "2027", "--format", "json")
        self.assertEqual(result["application_year"], 2027)
        self.assertEqual(result["catalog_reference_year"], 2026)
        self.assertEqual(result["official_verification"], "pending")
        self.assertEqual(result["candidates"][0]["hierarchy"], ["G", "G02", "G0210"])
        self.assertEqual(proposal.read_text(encoding="utf-8"), text)

    def test_annual_catalog_is_isolated_and_traceable(self):
        proposal = self.work / "选题.md"
        proposal.write_text("公司金融与融资约束", encoding="utf-8")
        csv = self.work / "示例.csv"
        csv.write_text("year,hierarchy,name,source,scope\n"
                       "2027,G.G99.G9901,公司金融,测试资料第3页,融资约束\n"
                       "2027,G.G99.G9902,无关样例,测试资料第4页,\n", encoding="utf-8-sig")
        args = ("code/scripts/nsfc_code_rank.py", "--input", proposal,
                "--format", "json", "--catalog-csv", csv, "--year")
        report = self.invoke(*args, "2027")
        self.assertEqual(report["official_verification"], "pending")
        self.assertEqual(len(report["candidates"]), 1)
        candidate = report["candidates"][0]
        self.assertEqual(candidate["leaf"], "G9901")
        self.assertEqual(candidate["catalog_entry"]["source"], "测试资料第3页")
        self.assertIn("different year", self.invoke(*args, "2026", success=False))


if __name__ == "__main__":
    unittest.main()
