"""Render one project specification using the bundled on-device renderer."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import sys

from evaluate_schematic import evaluate_schematic
from render_schematic import render_artifacts
from schematic_writer import write_schematic_drawio
from spec_parser import load_schematic_spec
from utils import load_yaml, skill_root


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
    cfg = load_yaml(config)
    spec = load_schematic_spec(load_yaml(args.spec_file), cfg)
    cfg["renderer"]["canvas"].update(width_px=spec.canvas_width, height_px=spec.canvas_height)
    drawio = write_schematic_drawio(spec, cfg, out / "schematic.drawio")
    exports = render_artifacts(spec, cfg, drawio, out)
    png, svg = exports["png"], exports["svg"]
    diagnostic = evaluate_schematic(spec, cfg, png_path=png)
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
