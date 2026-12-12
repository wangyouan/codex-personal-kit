"""Offline CLI checks using temporary script copies, with and without optional packages."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path


SKILLS = Path(__file__).resolve().parents[1] / "skills"


class AlignmentCompatibilityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        for source in (SKILLS / "check-review-alignment/scripts").glob("*.py"):
            shutil.copyfile(source, self.scripts / source.name)

    def run_script(self, name, *args, installed=False):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-W", "error::SyntaxWarning",
             "-E", "-s" if installed else "-S", str(self.scripts / name), *args],
            cwd=self.root, capture_output=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def prepare(self, keys, bib, *, installed=False):
        tex = "\\begin{document}\n\nEvidence \\cite{" + keys + "}.\n\n\\end{document}\n"
        (self.root / "sample_review.tex").write_text(tex, encoding="utf-8")
        (self.root / "sample.bib").write_text(bib, encoding="utf-8-sig")
        self.run_script("run_ai_alignment.py", "--work-dir", str(self.root), "--prepare", installed=installed)
        output = self.root / ".check-review-alignment/ai_alignment_input.json"
        return json.loads(output.read_text(encoding="utf-8"))

    def test_nested_groups_quotes_numbers_and_directives(self):
        result = self.prepare("k,k2", r'''
            @comment{new}
            @preamble{"Some setup"}
            @string{venue = "Journal"}
            @article{k, title={The {U.S.} Evidence}, year=2021, month=jan,
                       abstract={The {first} term, then \{another\}.}}
            @book(k2, title="A {Case}, (Part II)", journal={The 5" Display}, year="2023",)
        ''')
        paper = result["papers"]["k"]
        self.assertEqual(paper["title"], "The {U.S.} Evidence")
        self.assertEqual(paper["abstract"], r"The {first} term, then \{another\}.")
        self.assertEqual(paper["year"], "2021")
        self.assertEqual(result["papers"]["k2"]["title"], "A {Case}, (Part II)")
        self.assertEqual(result["papers"]["k2"]["journal"], 'The 5" Display')
        self.assertTrue(any("bibtexparser" in w for w in result["warnings"]))

    def test_unparsed_entries_are_not_missing_or_partial_evidence(self):
        result = self.prepare("broken,macro,concat,dup,valid,absent", """
            @article{broken,title={Unclosed}
            @article{macro,title=abbreviation}
            @article{concat,title="First" # "Second"}
            @article{dup,title={Original}}
            @article{dup,title={Other}}
            @article{valid,title={Intact}}
        """)
        for key in ("broken", "macro", "concat", "dup"):
            paper = result["papers"][key]
            self.assertTrue(paper["parse_error"])
            self.assertFalse(paper["missing_in_bib"])
            self.assertNotIn("title", paper)
            self.assertTrue(any(key in w for w in result["warnings"]))
        self.assertEqual(result["papers"]["valid"]["title"], "Intact")
        self.assertTrue(result["papers"]["absent"]["missing_in_bib"])
        self.assertEqual(result["stats"]["missing_in_bib_bibkeys"], 1)

    def test_evidence_cards_run_under_strict_syntax_warnings(self):
        script = SKILLS / "systematic-literature-review/scripts/build_evidence_cards.py"
        shutil.copyfile(script, self.scripts / script.name)
        (self.root / "input.jsonl").write_text('{"title":"Study","year":2024}\n', encoding="utf-8")
        self.run_script(script.name, "--input", "input.jsonl", "--output", "cards.jsonl")
        card = json.loads((self.root / "cards.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(card["bibkey"], "study2024")

    @unittest.skipUnless(find_spec("bibtexparser"), "optional bibtexparser unavailable")
    def test_v2_resolves_defined_macros_and_isolates_ambiguous_records(self):
        import bibtexparser

        if not hasattr(bibtexparser, "parse_string"):
            self.skipTest("requires bibtexparser 2.x")
        result = self.prepare("valid,dup,macro,concat,broken,fields", """
            @string{venue = "Journal of {Economics}"}
            @article{valid, TITLE = {The {U.S.} Evidence}, journal=venue, month=jan, year=2024}
            @article{dup,title={Original}}
            @article{dup,title={Other}}
            @article{macro,title=unknown}
            @article{concat,title="First" # "Second"}
            @article{fields,title={A},title={B}}
            @article{broken,title={Unclosed}
        """, installed=True)
        valid = result["papers"]["valid"]
        self.assertEqual(valid["title"], "The {U.S.} Evidence")
        self.assertEqual(valid["journal"], "Journal of {Economics}")
        self.assertEqual(result["stats"]["missing_in_bib_bibkeys"], 0)
        for key in ("dup", "macro", "concat", "broken", "fields"):
            self.assertTrue(result["papers"][key]["parse_error"])
            self.assertNotIn("title", result["papers"][key])

        ambiguous = self.prepare("k", """
            @string{Venue="Alpha"}
            @string{venue="Beta"}
            @article{k,title=venue}
        """, installed=True)
        self.assertTrue(ambiguous["papers"]["k"]["parse_error"])
        self.assertNotIn("title", ambiguous["papers"]["k"])

    def test_legacy_parser_and_reader_interfaces(self):
        (self.scripts / "bibtexparser.py").write_text("""
from types import SimpleNamespace
def loads(text):
    return SimpleNamespace(entries=[
        dict(ID="ok", TITLE="Legacy", file="legacy.pdf"),
        dict(ID="dup", title="First"), dict(ID="dup", title="Second"),
    ])
""", encoding="utf-8")
        (self.scripts / "PyPDF2.py").write_text("""
from types import SimpleNamespace
def PdfReader(path):
    return SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: "Legacy excerpt")])
""", encoding="utf-8")
        (self.root / "legacy.pdf").touch()
        result = self.prepare("ok,dup", "@comment{legacy test}")
        self.assertEqual(result["papers"]["ok"]["title"], "Legacy")
        self.assertEqual(result["papers"]["ok"]["pdf_excerpt"], "Legacy excerpt")
        self.assertTrue(result["papers"]["dup"]["parse_error"])

    @unittest.skipUnless(find_spec("pypdf") and find_spec("pdfplumber"), "optional PDF readers unavailable")
    def test_pdfplumber_and_pypdf_extract_a_real_synthetic_page(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        writer = PdfWriter()
        page = writer.add_blank_page(width=300, height=100)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        content = DecodedStreamObject()
        content.set_data(b"BT /F1 12 Tf 18 48 Td (Synthetic excerpt) Tj ET")
        page.replace_contents(content)
        writer.write(self.root / "sample.pdf")
        for reader in ("pdfplumber", "pypdf"):
            with self.subTest(reader=reader):
                if reader == "pypdf":
                    (self.scripts / "pdfplumber.py").write_text("raise ImportError('disabled')", encoding="utf-8")
                result = self.prepare("k", "@article{k,file={sample.pdf}}", installed=True)
                self.assertEqual(result["papers"]["k"]["pdf_excerpt"], "Synthetic excerpt")
                self.assertEqual(any("pdfplumber" in w for w in result["warnings"]), reader == "pypdf")
                self.assertFalse(any("PyPDF2" in w for w in result["warnings"]))


if __name__ == "__main__":
    unittest.main()
