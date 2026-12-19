"""Offline tests of the CSV worker. No model calls or credentials."""

import csv
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts/table_worker.py"
spec = importlib.util.spec_from_file_location("table_worker", SCRIPT)
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class TableTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "private-input.csv"

    def load(self, text):
        self.source.write_bytes(text.encode("utf-8-sig"))
        return worker.prepare(str(self.source))

    def run_plan(self, source, **plan):
        context, _ = self.load(source)
        output, stats = worker.render(context, json.dumps(plan))
        return list(csv.reader(io.StringIO(output, newline=""))), stats

    def test_only_header_in_prompt_and_source_not_reopened(self):
        context, prompt = self.load('编号,备注\n21,"私密文本, 私密附件\n第二行"\n')
        self.assertEqual(json.loads(prompt.splitlines()[-1]), ["编号", "备注"])
        for item in ("私密", "第二行", "21", str(self.source), self.source.name):
            self.assertNotIn(item, prompt)
        self.source.write_bytes(b"changed")
        output, _ = worker.render(context, '{"op":"select","columns":["备注"]}')
        self.assertEqual(output, '备注\r\n"私密文本, 私密附件\n第二行"\r\n')

    def test_projection_keeps_first_and_sort_is_stable(self):
        data = "key,name,group\n01,first,B\n02,second,A\n01,third,A\n03,fourth,A\n"
        actual, stats = self.run_plan(data, op="select", columns=["group", "name"],
                                      dedup_by=["key"], sort_by=["group"])
        self.assertEqual(actual, [["group", "name"], ["A", "second"], ["A", "fourth"], ["B", "first"]])
        self.assertEqual(stats, {"input_rows": 4, "output_rows": 3, "duplicates_removed": 1})

    def test_group_deduplicates_before_decimal_sums_and_counts_missing(self):
        data = ("id,team,amount,fee\n1,R,0.1,2\n2,R,0.2,-2\n2,R,9,8\n"
                "3,S, ,0\n4,S,,3\n5,T,0,3\n6,U,10,4\n")
        actual, stats = self.run_plan(data, op="group", by=["team"], sum=["amount", "fee"],
                                      count="rows", dedup_by=["team", "id"], sort_by=["amount"])
        self.assertEqual(actual, [["team", "amount", "fee", "rows"], ["T", "0", "3", "1"],
                                  ["R", "0.3", "0", "2"], ["U", "10", "4", "1"], ["S", "", "3", "2"]])
        self.assertEqual(stats, {"input_rows": 7, "output_rows": 4, "duplicates_removed": 1})

    def test_count_only_sum_only_and_header_only(self):
        data = "team,amount\nx,1e-3\nx,-2\n"
        counts, _ = self.run_plan(data, op="group", by=["team"], count="n")
        self.assertEqual(counts, [["team", "n"], ["x", "2"]])
        sums, _ = self.run_plan(data, op="group", by=["team"], sum=["amount"])
        self.assertEqual(sums, [["team", "amount"], ["x", "-1.999"]])
        empty, stats = self.run_plan("team,amount\n", op="select", columns=["team"])
        self.assertEqual(empty, [["team"]])
        self.assertEqual(stats["input_rows"], 0)

    def test_reject_unknown_keys_nontext_columns_and_duplicate_keys(self):
        context, _ = self.load("key,value\n1,1\n")
        for raw in ('[]', '{}', '{"op":"run"}', '{"op":"select","columns":["key"],"path":"/tmp"}',
                    '{"op":"select","columns":["key"],"columns":["value"]}',
                    '{"op":"select","columns":["key"],"sort_by":["value"]}',
                    '{"op":"select","columns":["missing"]}', '{"op":"select","columns":[]}',
                    '{"op":"select","columns":[[]]}', '{"op":"select","columns":["key","key"]}',
                    '{"op":"group","by":["key"]}', '{"op":"group","by":["key"],"count":"value"}',
                    '{"op":"group","by":["key"],"sum":["key"]}',
                    '{"op":"group","by":["key"],"count":"=bad"}',
                    '{"op":"group","by":["key"],"count":null}',
                    '{"op":"select","columns":["key"],"dedup_by":["unknown"]}',
                    'import os', 'x' * 16385, '[' * 2000):
            with self.subTest(raw=raw[:128]), self.assertRaises(ValueError):
                worker.render(context, raw)

    def test_invalid_numbers_and_formula_injection(self):
        for raw in ("NaN", "Infinity", "1e999999", "0x01", "1" * 65, "9+3"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.run_plan(f"id,value\nx,{raw}\n", op="group", by=["id"], sum=["value"])
        for raw in ("=99+1", " +cmd", "@SUM(A1)", "  -1+3"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.run_plan(f"id,value\nx,{raw}\n", op="select", columns=["value"])
        values, _ = self.run_plan("id,n\n1,-0.5\n2,+2\n", op="select", columns=["n"])
        self.assertEqual(values, [["n"], ["-0.5"], ["+2"]])

    def test_invalid_csv_rejected_before_planning(self):
        for bad in ("", "a,a\n", "a,\n", "a,b\n1\n", "a\nx,y\n", 'a\n"unclosed\n',
                    "a\0\n", "=unsafe,ok\n", ",".join(f"c{x}" for x in range(129)),
                    ",".join(f"c{x}" + "a" * 50 for x in range(100))):
            with self.subTest(bad=bad[:128]), self.assertRaises(ValueError):
                self.load(bad)
        for attr in ("MAX_BYTES", "MAX_ROWS", "MAX_CELLS"):
            with self.subTest(attr=attr), patch.object(worker, attr, 1), self.assertRaises(ValueError):
                self.load("a,b\n1,2\n2,3\n")


if __name__ == "__main__":
    unittest.main()
