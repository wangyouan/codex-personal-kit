"""Render one project specification using the bundled on-device renderer."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import sys

from evaluate_roadmap import evaluate
from render_roadmap import render
from utils import skill_root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec-file", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=1, choices=[1],
                        help="Render one revision. Edit the YAML for the next revision.")
    args = parser.parse_args()
    out = args.output_dir
    config = skill_root() / "config.yaml"
    if not args.spec_file.is_file():
        parser.error("Provide a readable diagram specification.")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        parser.error("Choose a new or empty directory for this revision.")
    out.mkdir(parents=True, exist_ok=True)
    diagnostics = out / ".diagnostics"
    diagnostics.mkdir()
    shutil.copyfile(args.spec_file, diagnostics / "spec.yaml")
    png, svg, drawio = render(args.spec_file, config, out)
    diagnostic = evaluate(args.spec_file, config, png_path=png, drawio_path=drawio)
    for path in (drawio, png, svg, drawio.with_suffix(".pdf")):
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"Missing diagram export: {path}")
        print(path)
    for path in out.glob("*_debug.json"):
        shutil.move(str(path), str(diagnostics / path.name))
    (diagnostics / "evaluation.json").write_text(
        json.dumps(diagnostic, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    checker = Path(__file__).resolve().parents[3] / "scripts" / "check_figure.py"
    report = diagnostics / "figure-check.json"
    print(report)
    with report.open("xb") as stream:
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(checker), str(drawio)],
                       stdout=stream, check=True)


if __name__ == "__main__":
    main()
